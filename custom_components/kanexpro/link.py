"""The TCP link to one box: one command on the wire at a time, its reply read until the line goes quiet.

Plain asyncio with no Home Assistant import. A reply window opens for `timeout` seconds for the first byte, then closes
`quiet` seconds after the last one (longer, up to SLOW_CAP, while a read's lines are still coming). What the unit says
on its own (a touch panel's touches) is handed to on_event, line by line.
"""
from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Callable, Dict, List, Optional

from . import proof
from .core import Box, BoxItself, PROMPT_RE, untelnet
from .health import Health

SLOW_LINE, SLOW_CAP = 1.0, 12.0
WALL_EVERY = 600.0
NAMES_EVERY = 300.0
WALL_FIRST = 4.0
SETTLE, BUSY_RETRY = 0.5, 0.5
BUSY_RE = re.compile(r"^\s*E00\s*$")
BUSY_TRIES = 4
READ_AGAIN, AGAIN_AFTER = 5.0, 0.25
SILENT_AFTER = "The box has not answered since this change was sent, so its new setting could not be read back yet. It is read again by itself."
SELF_INDEXED = ("inout", "iv")


class LinkError(Exception):
    """The box could not be reached, or closed the link."""


class NotProven(LinkError):
    """The box has not shown that it is the streaming encoder (proof.py): nothing was sent. why: proof's word for it."""

    def __init__(self, why: str, host: str):
        super().__init__(proof.WORDS[why] % host)
        self.why = why


NOT_FOR = 5.0


class Conn:
    """One TCP connection to a host:port, shared by every entry that talks to it : a controller and
    each encoder and decoder set up through it are one client to the controller, not one each (the AVO-IPCTL-265HD
    takes four clients, and a fifth is accepted and never answered). Commands go one at a time (lock); whatever comes
    back while one is out is that command's reply, for the entry that sent it; what comes while nothing is out is the
    unit's own word, heard by every entry on it. A reconnect is shared too: the next command from any entry dials again."""

    def __init__(self, host: str, port: int, key: tuple):
        self.host, self.port, self.key = host, port, key
        self.lock = asyncio.Lock()
        self.links: List["Link"] = []
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.task: Optional[asyncio.Task] = None
        self.buf = ""
        self.got = asyncio.Event()
        self.asker: Optional["Link"] = None
        self.proven = False
        self.unproven: Optional[NotProven] = None
        self.unproven_at = 0.0

    async def prove(self) -> None:
        """NotProven unless the box here is the streaming encoder (the caller holds the lock). Nothing is dialled on the
        control port before that."""
        if self.connected and self.proven:
            return
        if self.unproven is not None and time.monotonic() - self.unproven_at < NOT_FOR:
            raise NotProven(self.unproven.why, self.host)
        self.proven = False
        if self.connected:
            await self.drop()
            await asyncio.sleep(proof.disc.GAP)
        why = await proof.check(self.host)
        if why != proof.YES:
            self.unproven, self.unproven_at = NotProven(why, self.host), time.monotonic()
            raise self.unproven
        self.unproven = None

    @property
    def connected(self) -> bool:
        return self.writer is not None and not self.writer.is_closing()

    @property
    def telnet(self) -> bool:
        return any(lk.wire.get("telnet") for lk in self.links)

    async def connect(self, quiet: float) -> None:
        """Dial if not up (the caller holds the lock)."""
        if self.connected:
            return
        self.proven = False
        try:
            self.reader, self.writer = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), 5)
        except (OSError, asyncio.TimeoutError) as err:
            raise LinkError("cannot reach %s:%s (%s)" % (self.host, self.port, err)) from err
        for lk in self.links:
            if lk.listens:
                lk.health.link_up()
        self.task = asyncio.get_running_loop().create_task(self._read_loop(self.reader))
        await asyncio.sleep(quiet)
        self.buf = ""
        if not self.connected:
            raise LinkError("%s:%s closed the connection as it opened" % (self.host, self.port))

    async def drop(self) -> None:
        """Close the socket (every entry on it dials again on its next command)."""
        if self.task:
            self.task.cancel()
            self.task = None
        if self.writer:
            self.writer.close()
            self.writer = None
        self.reader = None

    async def _read_loop(self, reader: asyncio.StreamReader) -> None:
        try:
            while True:
                data = await reader.read(4096)
                if not data:
                    break
                if self.telnet:
                    data = untelnet(data)
                chunk = data.decode("utf-8", "replace")
                asker = self.asker
                if asker is None and chunk:
                    for lk in list(self.links):
                        lk.health.heard(chunk)
                for lk in ([asker] if asker is not None else list(self.links)):
                    for ev in lk.box.event_data(chunk):
                        if lk.on_event:
                            lk.on_event(ev)
                if asker is not None:
                    self.buf += chunk
                    self.got.set()
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            if self.reader is reader or self.reader is None:
                for lk in list(self.links):
                    if lk.listens:
                        lk.health.link_down("the link closed")
                if self.writer:
                    self.writer.close()
                self.writer = None
            self.got.set()


_CONNS: Dict[tuple, Conn] = {}


def _conn_for(link: "Link") -> Conn:
    key = (id(asyncio.get_running_loop()), link.host, int(link.port))
    c = _CONNS.get(key)
    if c is None:
        c = _CONNS[key] = Conn(link.host, int(link.port), key)
    if link not in c.links:
        c.links.append(link)
    return c


class Link:
    def __init__(self, box: Box, host: str, port: int, on_event: Optional[Callable[[Dict[str, Any]], None]] = None):
        self.box = box
        self.host = host.strip() if isinstance(host, str) else host
        self.port = port
        self.on_event = on_event
        self.wire = box.wire
        self.conn: Optional[Conn] = None
        self.health = Health()
        self.guarded = bool(box.p.get("stream")) or any(proof.STMR.match(a["cmd"]) for a in box.asks())
        self.listens = not box.asks() and not box.wall_asks()

    def _c(self) -> Conn:
        if self.conn is None:
            self.conn = _conn_for(self)
        return self.conn

    @property
    def lock(self) -> asyncio.Lock:
        """The shared connection's lock: one command on the wire at a time, whichever entry sends it."""
        return self._c().lock

    @property
    def connected(self) -> bool:
        return self.conn is not None and self.conn.connected

    @property
    def proven(self) -> bool:
        return self.conn is not None and self.conn.connected and self.conn.proven

    def doubt(self) -> None:
        """The box did not answer something asked outside this link: the check is made again before the next line."""
        if self.conn is not None:
            self.conn.proven = False

    async def prove(self) -> None:
        """A streaming encoder's check (the caller holds the lock), then the connection it is tied to."""
        c = self._c()
        if c.connected and c.proven:
            return
        await c.prove()
        await c.connect(self.wire.get("quiet", 0.25))
        c.proven = True

    async def connect(self) -> None:
        c = self._c()
        if self.guarded:
            await self.prove()
        if c.connected:
            if self.listens and self.health.online is not True:
                self.health.link_up()
            return
        await c.connect(self.wire.get("quiet", 0.25))

    async def close(self) -> None:
        """This entry leaves the connection; the socket closes only when no entry is left on it."""
        c, self.conn = self.conn, None
        if c is None:
            return
        if self in c.links:
            c.links.remove(self)
        if not c.links:
            await c.drop()
            if _CONNS.get(c.key) is c:
                del _CONNS[c.key]

    def _prompt_after_echo(self, cmd: str) -> bool:
        """An echoing console: the answer is in once its prompt comes back after the echoed command."""
        if not (self.wire.get("echo") and self.wire.get("prompts")):
            return False
        clean = self._c().buf.replace("\r", "")
        i = clean.lower().find(cmd.lower())
        if i < 0:
            return False
        return re.search(r"\n\s*" + PROMPT_RE.pattern.lstrip("^") + r"\s*$", clean[i + len(cmd):]) is not None

    async def send(self, cmd: str, ask: Optional[Dict[str, Any]] = None, first: Optional[float] = None) -> str:
        """Send one command (the line ending is added) and return what came back for it. first: how long to wait for
        the reply to start, when longer than the box's own timeout."""
        async with self.lock:
            return await self._send(cmd, ask, first)

    async def _send(self, cmd: str, ask: Optional[Dict[str, Any]] = None, first: Optional[float] = None) -> str:
        """send with the link already held; what came back (or did not) is kept in self.health."""
        try:
            raw = await self._send_raw(cmd, ask, first)
        except NotProven as err:
            self.health.silent("(nothing sent)", str(err))
            raise
        except LinkError as err:
            self.health.silent(cmd, str(err))
            raise
        if raw.strip():
            self.health.reply(cmd, raw)
        elif ask is not None:
            self.health.silent(cmd, "no answer", offline=False)
        return raw

    async def _send_raw(self, cmd: str, ask: Optional[Dict[str, Any]] = None, first: Optional[float] = None) -> str:
        streamer = self.guarded or proof.STMR.match(cmd) is not None
        if streamer:
            await self.prove()
        await self.connect()
        c = self._c()
        if c.writer is None or (streamer and not c.proven):
            raise LinkError("the box closed the link")
        c.buf, c.asker = "", self
        c.got.clear()
        t0 = time.monotonic()
        try:
            c.writer.write((cmd + self.wire["end"]).encode("utf-8"))
            await c.writer.drain()
            wait = max(self.wire.get("timeout", 1.5), first or 0)
            while True:
                try:
                    await asyncio.wait_for(c.got.wait(), wait)
                except asyncio.TimeoutError:
                    break
                c.got.clear()
                if not c.connected:
                    break
                if self._prompt_after_echo(cmd):
                    break
                quiet = self.wire.get("quiet", 0.25)
                slow = ask is not None and SLOW_LINE > quiet and time.monotonic() - t0 < SLOW_CAP and not self.box.complete(ask, c.buf)
                wait = SLOW_LINE if slow else quiet
        except OSError as err:
            await c.drop()
            raise LinkError(str(err)) from err
        finally:
            c.asker = None
        buf = c.buf
        c.buf = ""
        if not buf.strip():
            c.proven = False
        if not c.connected and not buf:
            await c.drop()
            raise LinkError("the box closed the link")
        return buf

    async def _read_until(self, cmd: str, ask: Optional[Dict[str, Any]], until: float) -> str:
        """One read of a streaming encoder with the link already held, asked again while it says nothing, up to until
        (monotonic; at least one try). "" when it never answered. A box that is not the encoder ends it at once."""
        while True:
            raw = ""
            try:
                raw = await self._send(cmd, ask)
            except NotProven as err:
                if err.why == proof.NO:
                    raise
            except LinkError:
                pass
            if raw.strip() or time.monotonic() + AGAIN_AFTER >= until:
                return raw
            await asyncio.sleep(AGAIN_AFTER)
            c = self._c()
            if c.unproven is not None and c.unproven.why != proof.NO:
                c.unproven = None

    async def read_until(self, cmd: str, until: float, ask: Optional[Dict[str, Any]] = None) -> str:
        """_read_until for a caller that does not hold the link."""
        async with self.lock:
            return await self._read_until(cmd, ask, until)

    async def _read_keys(self, keys: List[str], until: float) -> bool:
        """Every read that reports one of keys, by _read_until (the link is held). False: one was never answered, and its
        last reading stays."""
        answered = True
        for ask in self._asks_for(keys):
            raw = await self._read_until(ask["cmd"], ask, until)
            if raw.strip():
                self.box.read(ask, raw)
            else:
                answered = False
        return answered

    async def read_keys(self, keys: List[str], until: Optional[float] = None) -> bool:
        """_read_keys for a caller that does not hold the link."""
        async with self.lock:
            return await self._read_keys(keys, time.monotonic() + READ_AGAIN if until is None else until)

    def _asks_for(self, keys: Optional[List[str]]) -> List[Dict[str, Any]]:
        return [a for a in self.box.asks() if keys is None or any(k in a["keys"] for k in keys)]

    async def poll(self, keys: Optional[List[str]] = None) -> None:
        """Ask every read (or only those that report one of keys) and keep the readings. A box with nothing to read is
        kept connected instead, so its events reach on_event and its link says whether it is there."""
        if self.listens:
            async with self.lock:
                try:
                    await self.connect()
                except LinkError as err:
                    self.health.silent("connect", str(err))
                    raise
            return
        asks = self._asks_for(keys)
        silent = 0
        for ask in asks:
            raw = await self.send(ask["cmd"], ask)
            if not raw.strip():
                silent += 1
                continue
            self.box.read(ask, raw)
        if asks and silent == len(asks) and any(self.box.qs[x["q"] - 1].get("kind") == "ctl" for a in asks for x in a["qs"]):
            raise LinkError("no answer to %s" % ", ".join(a["cmd"] for a in asks))
        if keys is None:
            await self.read_walls()
            await self.read_names()

    async def read_names(self, force: bool = False) -> None:
        """(a): the names an H.265 controller keeps for the encoders and decoders it lists (GET ENC|DEC n
        STATUS, its Name column), every NAMES_EVERY; a box that answers none keeps the names last read."""
        box = self.box
        seen = getattr(box, "ctl_seen", None)
        if not box.names_spec() or not seen or box.boxn is not None:
            return
        at = box.names_at
        if not force and at is not None and time.monotonic() - at < NAMES_EVERY:
            return
        box.names_at = time.monotonic()
        got: Dict[str, Dict[int, str]] = {"enc": {}, "dec": {}}
        answered = 0
        for role in ("enc", "dec"):
            for n in sorted(seen.get(role) or {}):
                try:
                    nm = await self.read_name(role, int(n))
                except (LinkError, ValueError):
                    continue
                if nm is None:
                    continue
                answered += 1
                given = box.given_name(role, int(n), nm)
                if given:
                    got[role][int(n)] = given
        if answered:
            box.box_names = {r: v for r, v in got.items() if v}

    async def read_walls(self, force: bool = False) -> None:
        """The controller's own word on each video wall (Box.wall_read); a wall it cannot tell about is not shown."""
        asks = self.box.wall_asks()
        at = self.box.walls_at
        if not asks or (not force and at is not None and time.monotonic() - at < WALL_EVERY):
            return
        got: Dict[int, bool] = {}
        for x, cmd in asks:
            raw = await self.send(cmd, first=WALL_FIRST)
            if not self.box.clean_reply(raw, cmd):
                break
            v = self.box.wall_read(x, cmd, raw)
            if v is not None:
                got[x] = v
        self.box.walls = got
        self.box.walls_at = time.monotonic()

    def busy(self, raw: str, cmd: str) -> bool:
        """The box answered E00: busy with the last set, not a refusal of this read."""
        lines = self.box.clean_reply(raw, cmd)
        return len(lines) == 1 and BUSY_RE.match(lines[0]) is not None

    def _echoes(self, key: Optional[str]) -> bool:
        """The box answers a set of key with its own line, read by a read that names its own index (a route)."""
        if not key:
            return False
        return any(self.box.qs[qn["q"] - 1]["kind"] in SELF_INDEXED and self.box.qs[qn["q"] - 1].get("key") == key
                   for ask in self._asks_for([key]) for qn in ask["qs"])

    def take_reply(self, key: str, lines: List[str]) -> None:
        """A set's own reply ('input 2 -> output 3') read into the readings at once, by the reads of key that name
        their own index in the line."""
        for ask in self._asks_for([key]):
            for qn in ask["qs"]:
                q = self.box.qs[qn["q"] - 1]
                if q["kind"] in SELF_INDEXED and q.get("key") == key:
                    self.box.parse(q, qn.get("n"), lines)

    async def set(self, ctl: Dict[str, Any], value: Any = None) -> None:
        """Send a control's command, take its own reply into the readings, then (after the box's busy window) read back
        what it changed."""
        cmd = self.box.command(ctl, value)
        async with self.lock:
            lines = await self._send_lines(self.box, cmd, echo=self._echoes(ctl.get("key")), ctl=ctl)
            key = ctl.get("key")
            if not key:
                return
            if lines:
                self.take_reply(key, lines)
            await asyncio.sleep(SETTLE)
            if self.guarded:
                if not await self._read_keys([key], time.monotonic() + READ_AGAIN):
                    raise LinkError(SILENT_AFTER)
                return
            for ask in self._asks_for([key]):
                raw = await self._send(ask["cmd"], ask)
                if self.busy(raw, ask["cmd"]):
                    await asyncio.sleep(BUSY_RETRY)
                    raw = await self._send(ask["cmd"], ask)
                if raw.strip():
                    self.box.read(ask, raw)


    async def read_name(self, role: str, n: Optional[int]) -> Optional[str]:
        """An encoder's or decoder's own name as the box reads it now (Box.name_cmds), or None."""
        _, get = self.box.name_cmds(role, n, "x")
        raw = await self.send(get, first=WALL_FIRST)
        return self.box.name_of(get, raw)

    async def rename(self, role: str, n: Optional[int], name: str) -> Optional[str]:
        """Write an encoder's or decoder's own name into the box and read it back (what the box now says, or None).
        Refused as the box refuses."""
        put, get = self.box.name_cmds(role, n, name)
        async with self.lock:
            raw = await self._send(put)
            lines = self.box.clean_reply(raw, put)
            if lines and self.box.refuse.first(lines) is not None:
                self.health.refusal(put, raw)
                raise LinkError(self.box.refusal(put, lines))
            await asyncio.sleep(SETTLE)
            raw = await self._send(get, first=WALL_FIRST)
            if self.busy(raw, get):
                await asyncio.sleep(BUSY_RETRY)
                raw = await self._send(get, first=WALL_FIRST)
        return self.box.name_of(get, raw)

    async def set_via(self, box: Box, ctl: Dict[str, Any], value: Any = None) -> None:
        """Send a control of ANOTHER profile on this link: a box reached through its controller takes the controller's
        own part-routes (picture only, sound, USB ...) for its decoder number, on the connection it already shares with
        it. Refused as the controller refuses; nothing is read back (the controller's readings are its own entry's)."""
        cmd = box.command(ctl, value)
        async with self.lock:
            await self._send_lines(box, cmd)

    async def _send_lines(self, box: Box, cmd: str, echo: bool = False, ctl: Optional[Dict[str, Any]] = None) -> List[str]:
        """A set's command with the link already held, one line in flight: a command of several lines (a route that is
        SWITCH e ALL, then SWITCH 0 VIDEO) goes a line at a time, each answered before the next. Each line's answer is
        read as that line's own (Box.own_lines: after its echo, up to the next prompt), so another client's '[ERROR]'
        printed on a shared console is never read as ours; sent in one write, the reply holds no single echo of the
        whole command and every line in the window would count. A line answered E00 (busy) is sent again (BUSY_TRIES);
        with echo (the box answers this set with its own line), a line with no answer at all is sent once more. The
        lines of all the answers; LinkError on the first line the box itself refuses, or is still busy for."""
        out: List[str] = []
        for line in [x for x in re.split(r"\r?\n", cmd) if x.strip()]:
            silent_again = echo
            for k in range(1, BUSY_TRIES + 1):
                raw = await self._send(line)
                got = box.clean_reply(raw, line)
                busy = len(got) == 1 and BUSY_RE.match(got[0]) is not None
                if not busy and not (silent_again and not got):
                    break
                if not busy:
                    silent_again = False
                elif k == BUSY_TRIES:
                    self.health.refusal(line, raw)
                    raise LinkError("busy: the box did not take %s" % line)
                await asyncio.sleep(BUSY_RETRY * k)
            if got and box.refuse.first(got) is not None and not (ctl and box.went_to_standby(ctl, got)):
                self.health.refusal(line, raw)
                raise LinkError(box.refusal(line, got))
            out += got
        return out


class BoxLink:
    """A box on its own address (Connect to = The box itself): one request per TCP connection to its port 80, one in
    flight at a time; a set goes before any read still to come, and its read is asked again after it."""

    def __init__(self, box: BoxItself, host: str, port: Optional[int] = None, on_event: Optional[Callable[[Dict[str, Any]], None]] = None):
        self.box = box
        self.host = host.strip()
        self.port = box.wire["port"]
        self.timeout = box.wire.get("timeout", 5)
        self.lock = asyncio.Lock()
        self.connected = False
        self.health = Health()

    async def connect(self) -> None:
        """Nothing is held open: each request is its own connection."""

    async def close(self) -> None:
        self.connected = False

    async def request(self, path: str, body: str, ctype: str):
        """One request, its whole reply (the box closes the connection): (HTTP code, body); code 0 = no answer."""
        raw = self.box.request(path, body, ctype)
        async with self.lock:
            writer = None
            try:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), self.timeout)
                writer.write(raw)
                await writer.drain()
                got = b""
                end = time.monotonic() + self.timeout
                while True:
                    left = end - time.monotonic()
                    if left <= 0:
                        break
                    data = await asyncio.wait_for(reader.read(4096), left)
                    if not data:
                        break
                    got += data
                    if _http_whole(got):
                        break
            except (OSError, asyncio.TimeoutError) as err:
                self.connected = False
                self.box.online = False
                self.health.silent(path, "no answer (%s)" % (err or type(err).__name__))
                raise LinkError("no answer from %s:%s (%s)" % (self.host, self.port, err or type(err).__name__)) from err
            finally:
                if writer is not None:
                    writer.close()
        code, text = _http_reply(got)
        if code == 0:
            self.connected = False
            self.box.online = False
            self.health.silent(path, "no answer")
            raise LinkError("no answer from %s:%s" % (self.host, self.port))
        self.health.reply(path, "HTTP %d %s" % (code, text))
        return code, text

    async def poll(self, keys: Optional[List[str]] = None) -> None:
        """Ask every fixed read (or those named) and keep the readings."""
        for r in self.box.b["reads"]:
            if keys is not None and r not in keys:
                continue
            code, text = await self.request(*self.box.read_of(r))
            if self.box.take_read(r, code, text):
                self.box.online = self.connected = True
            elif code != 200:
                self.box.online = self.connected = False
                self.health.refusal(r, "HTTP %d" % code)
                self.health.online = False
                raise LinkError("no answer from the box (HTTP %d)" % code)

    async def set(self, ctl: Dict[str, Any], value: Any = None) -> None:
        """Send a control's set (only its fixed request), then read back what it changed."""
        path, body, ctype, op = self.box.set_of(ctl, value)
        code, text = await self.request(path, body, ctype)
        done = self.box.take_set(op, code, text)
        if done is None:
            raise LinkError("the box did not answer: %s" % ctl["label"])
        self.box.online = self.connected = True
        if not done:
            self.health.refusal(path, "HTTP %d %s" % (code, text))
            raise LinkError("refused: %s" % ctl["label"])
        await self.poll(self.box.reads_after(op))


def _head_end(b: bytes) -> int:
    i = b.find(b"\r\n\r\n")
    return -1 if i < 0 else i + 4


def _http_whole(b: bytes) -> bool:
    """The reply is in once its Content-Length of body has come (else when the box closes the connection)."""
    i = _head_end(b)
    if i < 0:
        return False
    mt = re.search(rb"(?im)^content-length:\s*(\d+)\s*$", b[:i])
    return bool(mt) and len(b) - i >= int(mt.group(1))


def _http_reply(b: bytes):
    """(code, body): the status line's code and the body (a chunked body joined); (0, '') if it is not an HTTP reply."""
    mt = re.match(rb"HTTP/1\.[01] (\d{3})", b)
    i = _head_end(b)
    if not mt or i < 0:
        return 0, ""
    head, body = b[:i], b[i:]
    if re.search(rb"(?im)^transfer-encoding:\s*chunked\s*$", head):
        out, j = b"", 0
        while True:
            e = body.find(b"\r\n", j)
            try:
                n = int(body[j:e].split(b";")[0], 16) if e >= 0 else 0
            except ValueError:
                n = 0
            if n <= 0:
                break
            out += body[e + 2:e + 2 + n]
            j = e + 2 + n + 2
        body = out
    else:
        cl = re.search(rb"(?im)^content-length:\s*(\d+)\s*$", head)
        if cl:
            body = body[:int(cl.group(1))]
    return int(mt.group(1)), body.decode("latin-1")


def link_for(box: Any, host: str, port: int, on_event: Optional[Callable[[Dict[str, Any]], None]] = None):
    """The link a box needs: its own address (BoxLink) or its control port / controller (Link)."""
    if isinstance(box, BoxItself):
        return BoxLink(box, host, port, on_event)
    return Link(box, host, port, on_event)
