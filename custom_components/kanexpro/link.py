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
from .core import Box, BoxItself, E00_RE, PROMPT_RE, STANDBY_SAID, untelnet
from .health import Health

SLOW_LINE, SLOW_CAP = 1.0, 12.0
WALL_EVERY = 600.0
NAMES_EVERY = 300.0
WALL_FIRST = 4.0
SETTLE, BUSY_RETRY = 0.5, 0.5
BUSY_RE = re.compile(r"^\s*E00\s*$")
BUSY_TRIES = 4
AGAIN_TRIES, AGAIN_EVERY = 2, (1.0, 1.5)
E00_WAIT = 0.5
OWN_WAIT = 0.4
SLOW_EVERY = 60.0
READ_AGAIN, AGAIN_AFTER = 5.0, 0.25
CODEC_AGAIN = 8.0
SILENT_AFTER = "The box has not answered since this change was sent, so its new setting could not be read back yet. It is read again by itself."
LEVEL_REST = 3.0
STANDBY = "the box is in standby: turn it on first"
SLOW_ANSWER = 2.0
NEVER = 4
SELF_INDEXED = ("inout", "iv")
NAMES_ITS_VALUE = ("toggle", "combo", "knob", "text")


class LinkError(Exception):
    """The box could not be reached, or closed the link."""


class LinkClosed(LinkError):
    """The box closed the connection as a line was sent, and answered nothing. The message is what a person reads; when is
    for the box's record in the diagnostics: how long the link had been open, and how long quiet."""

    def __init__(self, when: str = ""):
        super().__init__("the box closed the link")
        self.when = when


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
        self.opened_at = self.last_at = 0.0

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
        self.opened_at = self.last_at = time.monotonic()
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
                self.last_at = time.monotonic()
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
        self.level_now: Optional[tuple] = None
        self.well = False
        self.powered = 0
        self.never: Dict[str, int] = {}
        self.known: set = set()
        self.worded: set = set()
        self.read_at: Dict[str, float] = {}
        self.whole = True
        self.due_at = self.owed = 0.0
        self.soon: set = set()
        self.no_at = 0.0
        self.on_taken: Optional[Callable[[], None]] = None
        self.changes = 0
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
    def peer(self) -> str:
        """The address the open connection is on (the host may be a name); "" when there is none."""
        if not self.connected:
            return ""
        at = self.conn.writer.get_extra_info("peername")
        return str(at[0]) if at else ""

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

    async def _send(self, cmd: str, ask: Optional[Dict[str, Any]] = None, first: Optional[float] = None,
                    own: Optional[Callable[[List[str]], bool]] = None, listen: Optional[float] = None, e00_wait: float = E00_WAIT) -> str:
        """send with the link already held; what came back (or did not) is kept in self.health. own, listen: see _window."""
        try:
            raw = await self._send_raw(cmd, ask, first, own, listen, e00_wait)
        except NotProven as err:
            self.health.silent("(nothing sent)", str(err))
            raise
        except LinkError as err:
            self.health.silent(cmd, str(err) + getattr(err, "when", ""))
            raise
        if raw.strip():
            self.health.reply(cmd, raw)
        elif ask is not None:
            self.health.silent(cmd, "no answer", offline=False)
        return raw

    async def _window(self, c: Conn, cmd: str, ask: Optional[Dict[str, Any]], own: Optional[Callable[[List[str]], bool]],
                      listen: Optional[float], t0: float, e00_wait: float) -> None:
        """The reply window on a box that sends every answer to every open line. Others may talk without a pause, so it does not wait
        for one: it closes when our own answer is in (a read: OWN_WAIT after that), however much others say; e00_wait after an E00 that others'
        lines stand beside; and `timeout` after the line went out when nothing of ours came. A longer answer of ours that has begun
        gets SLOW_LINE for each further part, up to SLOW_CAP. Where the box's prompt ends an answer (Box.own_part), it closes there. A line that does go quiet closes it as on any box.
        own: these lines hold our answer (a read: Box.complete). listen: a change whose yes is known by its words is listened for
        through a pause too, after an E00 until this many seconds after it was sent (0: only as above)."""
        box, quiet = self.box, self.wire.get("quiet", 0.25)
        end, last, had, mine, self.no_at = t0 + self.wire.get("timeout", 1.5), None, 0, False, 0.0
        while True:
            gap = quiet if ask is not None else max(quiet, 0.25)
            if last is not None and not mine:
                got = box.clean_reply(c.buf, cmd)
                e00 = [x for x in got if E00_RE.match(x)]
                if ask is not None and (not got or len(e00) < len(got)):
                    gap = max(quiet, SLOW_LINE)
                elif listen is not None and not (e00 and not listen and len(e00) == len(got)) \
                        and not any(x not in e00 and box.refuse.first([x]) is not None for x in got):
                    gap = SLOW_CAP
            left = (end if last is None else min(end, last + gap)) - time.monotonic()
            if left <= 0:
                return
            try:
                await asyncio.wait_for(c.got.wait(), left)
            except asyncio.TimeoutError:
                return
            c.got.clear()
            if not c.connected:
                return
            now = last = time.monotonic()
            part = box.own_part(c.buf, cmd)
            if part:
                c.buf = part
                if any(E00_RE.match(x) for x in box.clean_reply(part, cmd)):
                    self.no_at = now
                return
            whole = c.buf[:c.buf.rfind("\n") + 1]
            if mine or not whole:
                continue
            got = box.clean_reply(whole, cmd)
            words = [x for x in got if not E00_RE.match(x)]
            if words and (box.complete(ask, whole) if ask is not None else own is not None and own(words)) \
                    or (words and ask is None and box.said_back(whole, cmd)):
                if ask is None:
                    return
                mine, end = True, now + OWN_WAIT
                continue
            n = box.parts(ask, whole) if ask is not None and words else 0
            if len(got) > len(words) and not self.no_at:
                self.no_at = now
                end = max(now + e00_wait, t0 + (listen or 0.0))
            elif n > had:
                end = min(now + SLOW_LINE, t0 + SLOW_CAP)
            had = max(had, n)

    async def _send_raw(self, cmd: str, ask: Optional[Dict[str, Any]] = None, first: Optional[float] = None,
                        own: Optional[Callable[[List[str]], bool]] = None, listen: Optional[float] = None, e00_wait: float = E00_WAIT) -> str:
        streamer = self.guarded or proof.STMR.match(cmd) is not None
        if streamer:
            await self.prove()
        await self.connect()
        c = self._c()
        if c.writer is None or (streamer and not c.proven):
            raise LinkClosed(" before the line went out")
        c.buf, c.asker = "", self
        c.got.clear()
        t0 = time.monotonic()
        try:
            c.writer.write((cmd + self.wire["end"]).encode("utf-8"))
            await c.writer.drain()
            wait = max(self.wire.get("timeout", 1.5), first or 0)
            begun_by = t0 + wait
            if self.box.shared:
                await self._window(c, cmd, ask, own, listen, t0, e00_wait)
            while not self.box.shared:
                try:
                    await asyncio.wait_for(c.got.wait(), wait)
                except asyncio.TimeoutError:
                    break
                c.got.clear()
                if not c.connected:
                    break
                if self._prompt_after_echo(cmd):
                    break
                if self.wire.get("echo") and not self.box.clean_reply(c.buf, cmd):
                    wait = max(0.0, begun_by - time.monotonic())
                    continue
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
            raise LinkClosed(" (open %.0f s, quiet %.1f s before the line)" % (t0 - c.opened_at, max(0.0, t0 - c.last_at)))
        return buf

    async def once_more(self, go: Callable[[], Any]) -> Any:
        """go, with the link already held, and once more on a new connection if a streaming encoder closed this one instead
        of answering. Only for a line that names its value outright: sent twice, it leaves the
        box as sent once. No other model, and no press of a button, is sent twice."""
        try:
            return await go()
        except LinkClosed as err:
            if not self.guarded:
                raise
            await asyncio.sleep(AGAIN_AFTER)
            try:
                return await go()
            except NotProven as again:
                if again.why == proof.NO:
                    raise
                raise err from again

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

    def _asks_of(self, ctl: Dict[str, Any], key: str) -> List[Dict[str, Any]]:
        """The reads that report this control. On a box that answers every open line, of those that ask one output or input each, only
        its own: sixteen questions for one level held the line for seconds."""
        asks, idx = self._asks_for([key]), ctl.get("idx")
        if not self.box.shared or idx is None:
            return asks
        mine = [a for a in asks if any(self.box.qs[x["q"] - 1].get("key") == key and str(x.get("n") or idx) == str(idx) for x in a["qs"])]
        return mine or asks

    async def poll_due(self) -> None:
        """The round the clock asks for: every read, or, for a box whose profile names its fast readings, those and as many of
        the others as it takes to ask each about once in SLOW_EVERY, the longest unasked first."""
        fast = self.box.p.get("fast")
        if not fast or self.listens:
            return await self.poll()
        fast = [*fast, *self.soon]
        self.soon.clear()
        now, whole, asks = time.monotonic(), self.whole, self.box.asks()
        slow = sorted((a for a in asks if not any(k in a["keys"] for k in fast)), key=lambda a: self.read_at.get(a["cmd"], 0.0))
        self.owed = 0.0 if whole else min(float(len(slow)), self.owed + len(slow) * (now - self.due_at) / SLOW_EVERY)
        n = len(slow) if whole else int(self.owed + 1e-6)
        self.owed -= 0 if whole else n
        self.due_at, self.whole = now, False
        due = {a["cmd"] for a in slow[:n]}
        try:
            await self.poll(None, [a for a in asks if any(k in a["keys"] for k in fast) or a["cmd"] in due])
        except LinkError:
            self.whole = True
            raise

    async def poll(self, keys: Optional[List[str]] = None, only: Optional[List[Dict[str, Any]]] = None) -> None:
        """Ask every read (or only those that report one of keys, or only these) and keep the readings. A box with nothing to
        read is kept connected instead, so its events reach on_event and its link says whether it is there."""
        if self.listens:
            async with self.lock:
                try:
                    await self.connect()
                except LinkError as err:
                    self.health.silent("connect", str(err))
                    raise
            return
        asks = self._asks_for(keys) if only is None else only
        silent = 0
        well, powered = bool(asks), self.powered
        for k, ask in enumerate(asks):
            if k and self.box.p.get("prompt"):
                await asyncio.sleep(self.wire.get("quiet", 0.25))
            async with self.lock:
                t0 = time.monotonic()
                raw = await self._send(ask["cmd"], ask)
                if ask["cmd"] not in self.read_at or not self.busy(raw, ask["cmd"], ask):
                    self.read_at[ask["cmd"]] = t0
                if self._is_well(ask["cmd"], raw, time.monotonic() - t0):
                    self.never.pop(ask["cmd"], None)
                elif not self._never_answered(ask["cmd"], raw):
                    self.well = well = False
            if not self.box.clean_reply(raw, ask["cmd"]):
                silent += 1
                continue
            self.box.read(ask, raw)
        if asks and silent == len(asks) and any(self.box.qs[x["q"] - 1].get("kind") == "ctl" for a in asks for x in a["qs"]):
            raise LinkError("no answer to %s" % ", ".join(a["cmd"] for a in asks))
        if keys is None:
            self.well = well and powered == self.powered and any(self.never.get(a["cmd"], 0) <= NEVER for a in asks) \
                and self.box.state.get("power") is not False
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

    def busy(self, raw: str, cmd: str, ask: Optional[Dict[str, Any]] = None) -> bool:
        """The box answered E00: busy with the last set, not a refusal of this read. Beside other lines, on a box that answers
        every open line, only when this read's own answer is not among them."""
        lines = self.box.clean_reply(raw, cmd)
        if self.box.shared and ask is not None:
            return any(E00_RE.match(x) for x in lines) and not self.box.hear(ask, raw)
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

    def _is_well(self, cmd: str, raw: str, took: float) -> bool:
        """This answer is one of a box that is on and not busy: it came, at once, with no E00 and no standby line in it."""
        lines = self.box.clean_reply(raw, cmd)
        return bool(raw.strip()) and took <= SLOW_ANSWER and not any(E00_RE.match(x) or STANDBY_SAID.match(x) for x in lines)

    def _never_answered(self, cmd: str, raw: str) -> bool:
        """A read this box's firmware does not know gets E00, or nothing, every time: after NEVER rounds in a row that is no
        sign of a busy box. A standby line or a slow answer never counts so."""
        lines = self.box.clean_reply(raw, cmd)
        if lines and not all(E00_RE.match(x) for x in lines):
            self.never.pop(cmd, None)
            return False
        self.never[cmd] = self.never.get(cmd, 0) + 1
        return self.never[cmd] > NEVER

    async def quiet_level(self, ctl: Dict[str, Any], within: float) -> Optional[float]:
        """One output's level for showing, asked once: None, and nothing sent, unless the box was well at its last regular
        reads and no change holds the line within this many seconds. An answer that is not well stops these questions
        until the regular reads find the box well again."""
        until = time.monotonic() + within
        while True:
            if not self.well or not self.connected or self.box.state.get("power") is False:
                return None
            left = until - time.monotonic()
            if left <= 0:
                return None
            if self.changes:
                await asyncio.sleep(0.05)
                continue
            lock = self.lock
            try:
                await asyncio.wait_for(lock.acquire(), left)
            except asyncio.TimeoutError:
                return None
            try:
                if self.changes or not self.well:
                    continue
                cmd, t0 = self.box.level_ask(ctl), time.monotonic()
                raw = await self._send(cmd, own=lambda got: self.box.level_in(ctl, got) is not None)
                if not self._is_well(cmd, raw, time.monotonic() - t0):
                    self.well = False
                return self.box.level_in(ctl, self.box.clean_reply(raw, cmd))
            finally:
                lock.release()

    async def level(self, ctl: Dict[str, Any]) -> float:
        """_level, before any question asked only for showing."""
        self.changes += 1
        try:
            return await self._level(ctl)
        finally:
            self.changes -= 1

    async def _level(self, ctl: Dict[str, Any]) -> float:
        """The level a step up or down of this control counts from: as just set here (LEVEL_REST), else asked of the box now,
        that one question only. LinkError when the box does not say it, so nothing is sent: never the level last sent."""
        async with self.lock:
            was = self.level_now
            if was is not None and was[0] == ctl["name"] and time.monotonic() - was[2] <= LEVEL_REST:
                return was[1]
            self.level_now = None
            if self.box.state.get("power") is False:
                for ask in self._asks_for(["power"]):
                    self.box.read(ask, await self._send(ask["cmd"], ask))
                if self.box.state.get("power") is False:
                    raise LinkError(STANDBY)
            cmd = self.box.level_ask(ctl)
            asks = [{"cmd": cmd, "qs": None}] if cmd else self._asks_of(ctl, ctl["key"]) if ctl.get("key") else []
            if not asks:
                raise LinkError("the box does not report this level, so it cannot be stepped up or down: set a level instead")
            said = ""
            for ask in asks:
                for k in (1, 2):
                    raw = await self._send(ask["cmd"], ask if ask["qs"] else None, own=lambda got: self.box.level_in(ctl, got) is not None)
                    lines = self.box.clean_reply(raw, ask["cmd"])
                    v = self.box.level_in(ctl, lines) if cmd else self._level_read(ctl, ask, raw)
                    if v is not None or k == 2 or not (any(E00_RE.match(x) for x in lines) or self._not_ours(raw, lines)):
                        break
                    await asyncio.sleep(BUSY_RETRY)
                if self.box.state.get("power") is False or any(STANDBY_SAID.match(x) for x in lines):
                    raise LinkError(STANDBY)
                if v is not None:
                    self.known.add(self._form(self.box.command(ctl, v)))
                    return v
                said = said or (lines[0] if lines else "")
            raise LinkError("the box did not say its level%s, so nothing was sent: try again, or set a level instead"
                            % (" (it said: %s)" % said[:80] if said else ""))

    def _level_read(self, ctl: Dict[str, Any], ask: Dict[str, Any], raw: str) -> Any:
        """A level a regular read reports, from this reply alone: None when this reply does not hold it (the last reading
        then stays for what is shown)."""
        raw = "\n".join(x for x in raw.replace("\r", "").split("\n") if not E00_RE.match(PROMPT_RE.sub("", x.strip())))
        key, had = ctl["key"], self.box.state.pop(ctl["key"], None)
        self.box.read(ask, raw)
        v = self.box.reading(ctl)
        if had is not None:
            new = self.box.state.get(key)
            self.box.state[key] = {**had, **new} if isinstance(had, dict) and isinstance(new, dict) else had if new is None else new
        return v

    async def set(self, ctl: Dict[str, Any], value: Any = None) -> Optional[float]:
        """_set, and a level set here is kept for the steps that follow at once (level), and returned. Any other change, or
        one that failed, leaves none: the next step asks the box."""
        self.level_now = None
        if ctl.get("op") == "power":
            self.well = False
            self.powered += 1
        self.changes += 1
        try:
            now = await self._set(ctl, value)
        finally:
            self.changes -= 1
        self.level_now = None if now is None else (ctl["name"], now, time.monotonic())
        return now

    async def _set(self, ctl: Dict[str, Any], value: Any = None) -> Optional[float]:
        """Send a control's command, take its own reply into the readings, then (after the box's busy window) read back
        what it changed. For a level: where the box says it is now, or the value it took if it does not say."""
        cmd = self.box.command(ctl, value)
        knob = ctl.get("kind") == "knob"
        async with self.lock:
            if self.box.shared:
                return await self._set_shared(cmd, ctl, value)

            def go():
                return self._send_lines(self.box, cmd, echo=self._echoes(ctl.get("key")), ctl=ctl)
            lines = await (self.once_more(go) if ctl.get("kind") in NAMES_ITS_VALUE else go())
            key = ctl.get("key")
            if not key:
                now = self.box.level_in(ctl, lines) if knob else None
                return now if now is not None or not knob else float(int(round(float(value))))
            if lines:
                self.take_reply(key, lines)
            await asyncio.sleep(SETTLE)
            if self.guarded:
                if not await self._read_keys([key], time.monotonic() + READ_AGAIN):
                    raise LinkError(SILENT_AFTER)
                return None
            now = None
            for ask in self._asks_for([key]):
                raw = await self._send(ask["cmd"], ask)
                if self.busy(raw, ask["cmd"]):
                    await asyncio.sleep(BUSY_RETRY)
                    raw = await self._send(ask["cmd"], ask)
                if raw.strip():
                    if knob:
                        now = self._level_read(ctl, ask, raw)
                    else:
                        self.box.read(ask, raw)
            return now

    @staticmethod
    def _form(line: str) -> str:
        return re.sub(r"\d+", "#", line)

    def _not_ours(self, raw: str, lines: List[str]) -> bool:
        """Something came, and our own answer is not known to be in it (a box that answers every open line)."""
        return self.box.shared and bool(raw.strip()) and not any(STANDBY_SAID.match(x) for x in lines)

    async def _read_back(self, ctl: Dict[str, Any], value: Any, times: int = 2, since: float = 0.0) -> Optional[bool]:
        """What a change left, read once the box has settled (since: from then on): it is there (True), it is not (False), or the
        box does not say (None). A read that got an E00, or only somebody else's answer, is asked again, `times` in all."""
        box, key, said = self.box, self.box.read_key(ctl), None
        cmd = box.level_ask(ctl) if not key and ctl.get("kind") == "knob" else None
        asks = [{"cmd": cmd, "qs": []}] if cmd else self._asks_of(ctl, key) if key else []
        if asks:
            await asyncio.sleep(min(SETTLE, max(0.0, since + SETTLE - time.monotonic())) if since else SETTLE)
        for ask in asks:
            for k in range(1, times + 1):
                raw = await self._send(ask["cmd"], None if cmd else ask, own=lambda got: box.level_in(ctl, got) is not None,
                                       e00_wait=E00_WAIT if times > 1 else self.wire.get("quiet", 0.25))
                if cmd:
                    v = box.level_in(ctl, box.clean_reply(raw, cmd))
                    got = None if v is None else v == float(int(round(float(value))))
                    new = v is not None
                else:
                    heard = box.hear(ask, raw)
                    got, new = box.checked(ctl, value, heard), key in heard
                if new or not raw.strip():
                    break
                if k < times:
                    await asyncio.sleep(BUSY_RETRY)
            said = got if got is not None else said
        return said

    async def _set_shared(self, cmd: str, ctl: Dict[str, Any], value: Any) -> Optional[float]:
        """_set for a box that sends every answer to every open line: another client's answer can come before ours, beside it
        or in its place, so a change counts as taken when the box names it, or when it is there on reading back."""
        box, step = self.box, self.box.step(ctl)
        key, there = ctl.get("key"), None
        level = float(int(round(float(value)))) if ctl.get("kind") == "knob" else None
        for line in [x for x in re.split(r"\r?\n", cmd) if x.strip()]:
            form, silent_again = self._form(line), self._echoes(key)
            sure = "routes" in (box.p.get("fast") or ()) or form in self.worded
            k, n, others = 0, 0, False
            while True:
                t0, gap, n = time.monotonic(), AGAIN_EVERY[min(n, 1)], n + 1
                seen = form in self.known or (box.read_key(ctl) or "") in box.state
                more = seen and not step and k < AGAIN_TRIES
                raw = await self._send(line, own=lambda got: bool(box.took(ctl, value, got)), listen=(gap if more else 0.0) if sure else None)
                there, got = None, box.clean_reply(raw, line)
                own = box.took(ctl, value, got)
                if own:
                    self.worded.add(form)
                    if key:
                        box.take(key, own)
                        if self.on_taken:
                            self.on_taken()
                    await asyncio.sleep(self.wire.get("quiet", 0.25))
                    break
                no_at, e00 = self.no_at, [x for x in got if E00_RE.match(x)]
                others = others or len(got) != 1
                why = [x for x in got if not E00_RE.match(x) and box.refuse.first([x]) is not None]
                no = bool(e00 or why)
                if box.went_to_standby(ctl, got):
                    break
                if not raw.strip():
                    if not silent_again:
                        break
                    silent_again = False
                elif got and box.wire.get("says_back") and (not no or (box.refuse.a0 and box.refuse.first(got) is None)):
                    break
                else:
                    refused = bool(e00) and not why and sure
                    if not (refused and more) and (not e00 or len(e00) < len(got) or (others and not more)):
                        there = await self._read_back(ctl, value, 1 if more else 2, no_at or t0)
                    maybe = there is None and not refused and no and box.refuse.a0 and not E00_RE.match(got[0]) and box.refuse.first(got) is None
                    if there or (there is None and not no) or (maybe and not box.read_key(ctl)):
                        break
                    k += 1
                    if not no and not sure and (step or not seen or k > AGAIN_TRIES):
                        break
                    if not more or why:
                        self.health.refusal(line, raw)
                        if not no:
                            raise LinkError("the box did not take %s" % line)
                        if maybe:
                            raise LinkError("busy: the box did not say whether it took %s" % line)
                        if not why and seen and not step and any(BUSY_RE.match(x) for x in got):
                            raise LinkError("busy: the box did not take %s" % line)
                        raise LinkError(box.refusal(line, why or e00))
                await asyncio.sleep(max(0.0, gap - (time.monotonic() - t0)))
            if raw.strip():
                self.known.add(form)
        if not box.read_key(ctl):
            moved = (box.p.get("after") or {}).get(ctl.get("op"))
            if moved is None:
                self.whole = True
            else:
                self.soon.update(moved)
        if key and there is None:
            there = await self._read_back(ctl, value)
            if there is None:
                self.soon.add(key)
            if level is not None and not there:
                return None if there is None else box.reading(ctl)
        return level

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

    async def poll_due(self) -> None:
        await self.poll()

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
