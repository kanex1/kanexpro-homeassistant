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

from .core import Box, BoxItself, PROMPT_RE, untelnet
from .health import Health

SLOW_LINE, SLOW_CAP = 1.0, 12.0
WALL_EVERY = 600.0
WALL_FIRST = 4.0
SETTLE, BUSY_RETRY = 0.5, 0.5
BUSY_RE = re.compile(r"^\s*E00\s*$")
SELF_INDEXED = ("inout", "iv")


class LinkError(Exception):
    """The box could not be reached, or closed the link."""


class Link:
    def __init__(self, box: Box, host: str, port: int, on_event: Optional[Callable[[Dict[str, Any]], None]] = None):
        self.box = box
        self.host = host
        self.port = port
        self.on_event = on_event
        self.wire = box.wire
        self.lock = asyncio.Lock()
        self.reader: Optional[asyncio.StreamReader] = None
        self.writer: Optional[asyncio.StreamWriter] = None
        self.task: Optional[asyncio.Task] = None
        self.buf = ""
        self.got = asyncio.Event()
        self.pending = False
        self.health = Health()
        self.listens = not box.asks() and not box.wall_asks()

    @property
    def connected(self) -> bool:
        return self.writer is not None and not self.writer.is_closing()

    async def connect(self) -> None:
        if self.connected:
            return
        try:
            self.reader, self.writer = await asyncio.wait_for(asyncio.open_connection(self.host, self.port), 5)
        except (OSError, asyncio.TimeoutError) as err:
            raise LinkError("cannot reach %s:%s (%s)" % (self.host, self.port, err)) from err
        if self.listens:
            self.health.link_up()
        self.task = asyncio.get_running_loop().create_task(self._read_loop())
        await asyncio.sleep(self.wire.get("quiet", 0.25))
        self.buf = ""

    async def close(self) -> None:
        if self.task:
            self.task.cancel()
            self.task = None
        if self.writer:
            self.writer.close()
            self.writer = None
        self.reader = None

    async def _read_loop(self) -> None:
        assert self.reader is not None
        try:
            while True:
                data = await self.reader.read(4096)
                if not data:
                    break
                if self.wire.get("telnet"):
                    data = untelnet(data)
                chunk = data.decode("utf-8", "replace")
                if not self.pending and chunk:
                    self.health.heard(chunk)
                for ev in self.box.event_data(chunk):
                    if self.on_event:
                        self.on_event(ev)
                if self.pending:
                    self.buf += chunk
                    self.got.set()
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            if self.listens:
                self.health.link_down("the link closed")
            if self.writer:
                self.writer.close()
            self.writer = None
            self.got.set()

    def _prompt_after_echo(self, cmd: str) -> bool:
        """An echoing console: the answer is in once its prompt comes back after the echoed command."""
        if not (self.wire.get("echo") and self.wire.get("prompts")):
            return False
        clean = self.buf.replace("\r", "")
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
        except LinkError as err:
            self.health.silent(cmd, str(err))
            raise
        if raw.strip():
            self.health.reply(cmd, raw)
        elif ask is not None:
            self.health.silent(cmd, "no answer", offline=False)
        return raw

    async def _send_raw(self, cmd: str, ask: Optional[Dict[str, Any]] = None, first: Optional[float] = None) -> str:
        await self.connect()
        assert self.writer is not None
        self.buf, self.pending = "", True
        self.got.clear()
        t0 = time.monotonic()
        try:
            self.writer.write((cmd + self.wire["end"]).encode("utf-8"))
            await self.writer.drain()
            wait = max(self.wire.get("timeout", 1.5), first or 0)
            while True:
                try:
                    await asyncio.wait_for(self.got.wait(), wait)
                except asyncio.TimeoutError:
                    break
                self.got.clear()
                if not self.connected:
                    break
                if self._prompt_after_echo(cmd):
                    break
                quiet = self.wire.get("quiet", 0.25)
                slow = ask is not None and SLOW_LINE > quiet and time.monotonic() - t0 < SLOW_CAP and not self.box.complete(ask, self.buf)
                wait = SLOW_LINE if slow else quiet
        except OSError as err:
            await self.close()
            raise LinkError(str(err)) from err
        finally:
            self.pending = False
        if not self.connected and not self.buf:
            await self.close()
            raise LinkError("the box closed the link")
        return self.buf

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
        for ask in self._asks_for(keys):
            raw = await self.send(ask["cmd"], ask)
            self.box.read(ask, raw)
        if keys is None:
            await self.read_walls()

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
            raw = await self._send(cmd)
            lines = self.box.clean_reply(raw, cmd)
            if lines and self.box.refuse.first(lines) is not None:
                self.health.refusal(cmd, raw)
                raise LinkError("refused: %s" % cmd)
            key = ctl.get("key")
            if not key:
                return
            if lines:
                self.take_reply(key, lines)
            await asyncio.sleep(SETTLE)
            for ask in self._asks_for([key]):
                raw = await self._send(ask["cmd"], ask)
                if self.busy(raw, ask["cmd"]):
                    await asyncio.sleep(BUSY_RETRY)
                    raw = await self._send(ask["cmd"], ask)
                self.box.read(ask, raw)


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
