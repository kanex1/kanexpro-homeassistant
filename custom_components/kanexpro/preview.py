"""A live picture of an AV-over-IP source, asked of the encoder the way the KanexPro app asks it.

An encoder gives its picture on its own address:
  - :8080/?action=snapshot   its second stream: a new frame on every request, in under 0.1 s;
  - :80/cap.bmp              its own capture (a JPEG), a new frame every few seconds, when the second stream is off.
Only an encoder Home Assistant reaches on its own address ("Connect to: The box itself") can be asked: one set up through
its controller sits on the controller's own video network, which Home Assistant cannot reach, so the page says so in
words. Only these two requests are ever sent; nothing is set on the box.
"""
from __future__ import annotations

import asyncio
import time
from typing import Any, Dict, Optional

PREVIEW = "preview"
SNAP = (8080, "/?action=snapshot", 2.5)
CAP = (80, "/cap.bmp", 4.0)
LIMIT = 2_000_000
SKIP_SNAP_S = 300

NO_PIC_CONTROLLER = "No picture: behind its controller"
NO_PIC_BOX = "No picture from this box"


def has_preview(itself: bool, role: Optional[str]) -> bool:
    """An encoder reached on its own address. Every model with "Connect to: The box itself" is a JPEG2000 or 265HD
    endpoint whose web port may be used."""
    return bool(itself) and role == "enc"


class RefusedError(Exception):
    """The port refused the connection: that box has no second stream (a slow answer is not this)."""


def jpeg_in(buf: bytes) -> Optional[bytes]:
    """The first whole JPEG (FFD8 ... FFD9) in what was read so far: a snapshot, a frame of a stream, or a /cap.bmp."""
    a = buf.find(b"\xff\xd8")
    if a < 0:
        return None
    z = buf.find(b"\xff\xd9", a + 2)
    return buf[a:z + 2] if z >= 0 else None


async def first_jpeg(host: str, port: int, path: str, timeout: float, limit: int = LIMIT) -> Optional[bytes]:
    """GET path from host:port and return the first whole JPEG in the answer, then hang up; None if none came in time."""
    writer = None

    async def go() -> Optional[bytes]:
        nonlocal writer
        reader, writer = await asyncio.open_connection(host, port)
        writer.write(("GET %s HTTP/1.0\r\nHost: %s\r\nConnection: close\r\n\r\n" % (path, host)).encode("latin-1"))
        await writer.drain()
        buf = b""
        while len(buf) < limit:
            chunk = await reader.read(16384)
            if not chunk:
                break
            buf += chunk
            if b"\r\n" in buf and not buf.split(b"\r\n", 1)[0].startswith((b"HTTP/1.0 200", b"HTTP/1.1 200")):
                return None
            got = jpeg_in(buf)
            if got:
                return got
        return None
    try:
        return await asyncio.wait_for(go(), timeout)
    except asyncio.TimeoutError:
        return None
    except (OSError, ValueError):
        raise RefusedError from None
    finally:
        if writer is not None:
            writer.close()


class Preview:
    """One encoder's picture: :8080 first, /cap.bmp when the second stream is off (remembered for 5 minutes)."""

    def __init__(self, host: str, fetch=None):
        self.host = host.strip()
        self.fetch = fetch
        self.no_snap_until = 0.0
        self.last_ok: Optional[float] = None
        self.fails = 0

    async def picture(self) -> Optional[bytes]:
        fetch = self.fetch or first_jpeg
        jpg = None
        if time.time() >= self.no_snap_until:
            try:
                jpg = await fetch(self.host, SNAP[0], SNAP[1], SNAP[2])
            except RefusedError:
                self.no_snap_until = time.time() + SKIP_SNAP_S
        if jpg is None:
            try:
                jpg = await fetch(self.host, CAP[0], CAP[1], CAP[2])
            except RefusedError:
                jpg = None
        if jpg is None:
            self.fails += 1
        else:
            self.fails, self.last_ok = 0, time.time()
        return jpg

    def state(self) -> Dict[str, Any]:
        return {"stream": "second stream" if time.time() >= self.no_snap_until else "capture", "fails": self.fails}
