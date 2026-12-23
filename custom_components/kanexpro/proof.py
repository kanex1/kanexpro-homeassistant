"""Is the box at this address really the streaming encoder? Asked before the first line goes to it.

A streaming encoder's lines start with STMR. One such line, a read too, stops another KanexPro box, a 16x16 matrix, until its
power is turned off and on. An address typed by hand can be that matrix's, and a router can give it a streamer's old address
later. So no STMR line, read or set, and no preview request goes to an address until the box there has shown what it is by
itself: its web page is the streamer's (a plain GET /, no login), its maker prefix is ours where this computer knows it, and
its video port takes a connection (nothing is sent there). One connection at a time.

link.py asks this before each new connection to the box and after any line the box left unanswered. A connection that stays
open leads to the box it was opened to, so a streamer that keeps answering is checked once.

Plain Python with no Home Assistant import.
"""
from __future__ import annotations

import asyncio
import re

from . import discovery as disc

WEB_PORT, VIDEO_PORT = 80, 554
SLOW = 3.0
STMR = re.compile(r"^\s*STMR\b", re.I)

YES, NO, STARTING, SILENT = "yes", "no", "starting", "silent"
WORDS = {
    NO: "The box at %s is not the streaming encoder this entry was set up for, so nothing was sent to it. Check its IP address and model.",
    STARTING: "The streaming encoder at %s is still starting, or its RTSP is turned off, so nothing was sent to it yet.",
    SILENT: "The streaming encoder at %s is not answering, so nothing was sent to it.",
}


def is_page(head: str, body: str) -> bool:
    """The streamer's own front page: its web server, an empty title, its app's mark."""
    if not re.match(r"HTTP/1\.[01] 200\b", head) or not re.search(r"(?im)^server:\s*nginx", head):
        return False
    title = re.search(r"(?is)<title>([^<]*)</title>", body)
    return bool(title) and not title.group(1).strip() and 'id="app"' in body and "user-scalable=no" not in body


async def _page(host: str) -> str:
    """YES, NO (it answered as something else, or took the connection and said nothing), or SILENT (no connection)."""
    async with disc._turn(host) as turn:
        try:
            r, w = await disc._conn(host, WEB_PORT, SLOW)
        except (OSError, asyncio.TimeoutError):
            return SILENT
        turn.took = True
        try:
            w.write(("GET / HTTP/1.0\r\nHost: %s\r\nUser-Agent: KanexPro-HomeAssistant\r\n\r\n" % host).encode())
            await w.drain()
            raw = await disc._read(r, SLOW, 0.8)
        except OSError:
            return SILENT
        finally:
            await disc._close(w)
    head, _, body = raw.partition(b"\r\n\r\n")
    return YES if is_page(head.decode("latin-1"), body.decode("utf-8", "replace")) else NO


async def check(host: str) -> str:
    """YES only for the streaming encoder; anything else is a reason to send nothing (WORDS)."""
    got = await _page(host)
    if got == SILENT:
        return got
    if got == YES:
        mac = (await disc.neighbours()).get(host, "")
        if mac and disc.oui(mac) != "6cdffb":
            got = NO
        elif await disc._try(host, VIDEO_PORT, SLOW) != "open":
            got = STARTING
    await asyncio.sleep(disc.GAP)
    return got
