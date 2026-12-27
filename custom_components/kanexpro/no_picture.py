"""No picture: the box's own gray "Video over IP" card is never shown.

An encoder with no picture to give answers its snapshot with that card, so "it answered a JPEG" proves nothing. The card is
known by what it LOOKS like (flat gray all round, its words in the middle), never by its size or bytes; KanexPro's own still
is known too, for a box that has it in that card's place.

The camera then gives KanexPro's still (www/waiting.jpg), which any dashboard can show, and says why in its "no_picture"
attribute; the KanexPro page draws the full card from that:
  none  the box says no signal: nothing is plugged in, or it sleeps
  held  the box says a signal is there and gives its own card: the picture is held back
  wait  the box gives its card and has not said yet whether a signal is there
Its own "splash screen is on" answer is not used: it says no while the card shows.
"""
from __future__ import annotations

import io
import os
import re
import time
from typing import Any, Dict, Optional, Tuple

NONE, HELD, WAIT = "none", "held", "wait"
HOLD_S = 2.0
STALE_S = 6.0
SAY_S = 60.0

_COLS, _ROWS = 32, 8
_CARD_BOX = (.28, .72, .44, .64)
_CARD_PTS = [(a, b, 161, 161, 161) for a in (.05, .3, .5, .7, .95) for b in (.08, .3, .75, .92)]
_CARD_REF = (
    161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161,
    161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 171, 166, 162, 166, 164, 171, 176, 161, 174, 163, 167, 171, 161,
    161, 166, 173, 164, 161, 164, 166, 173, 163, 170, 169, 161, 165, 177, 165, 167, 171, 161, 161, 161, 181, 171, 157,
    184, 151, 175, 176, 155, 170, 168, 160, 171, 161, 168, 156, 180, 175, 165, 174, 159, 179, 158, 157, 161, 166, 181,
    162, 164, 159, 161, 161, 161, 169, 157, 161, 166, 166, 165, 166, 163, 159, 169, 163, 156, 161, 168, 162, 157, 172,
    155, 169, 162, 164, 157, 161, 161, 163, 166, 156, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161,
    161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161, 161,
    161, 154, 156, 155, 149, 157, 158, 159, 155, 161, 158, 157, 161, 161, 153, 161, 161, 154, 153, 157, 158, 161, 160,
    154, 161, 159, 156, 161, 161, 161, 161, 161, 150, 130, 126, 144, 139, 130, 128, 125, 126, 135, 125, 132, 131, 146,
    126, 128, 146, 128, 128, 135, 127, 128, 128, 128, 133, 121, 129, 129, 134, 139, 161, 161, 157, 158, 157, 156, 153,
    152, 152, 155, 152, 151, 153, 153, 156, 158, 154, 155, 157, 157, 156, 157, 145, 145, 152, 154, 152, 152, 154, 153,
    156, 154, 161,
)
_OWN_BOX = (0.07, 0.52, 0.4, 0.62)
_OWN_PTS = [
    (0.1, 0.15, 0, 74, 103), (0.3, 0.15, 0, 69, 95), (0.55, 0.15, 0, 62, 85), (0.95, 0.08, 0, 53, 73),
    (0.3, 0.75, 0, 59, 82), (0.5, 0.75, 0, 54, 75), (0.58, 0.5, 0, 56, 78), (0.85, 0.5, 0, 49, 69),
    (0.95, 0.94, 0, 41, 58), (0.55, 0.92, 0, 51, 71),
]
_OWN_REF = (
    105, 190, 156, 69, 136, 166, 177, 155, 223, 163, 179, 96, 188, 178, 150, 173, 134, 166, 113, 87, 88, 119, 129, 105,
    104, 84, 105, 102, 82, 48, 44, 44, 105, 177, 164, 86, 168, 100, 124, 155, 168, 50, 138, 153, 212, 189, 171, 117, 212,
    103, 108, 61, 60, 49, 108, 46, 46, 70, 52, 46, 76, 44, 44, 44, 72, 74, 57, 116, 74, 114, 107, 86, 93, 50, 82, 62, 106,
    120, 68, 106, 48, 107, 72, 47, 46, 46, 68, 46, 45, 47, 96, 99, 53, 44, 44, 43, 52, 52, 51, 51, 51, 51, 50, 50, 50, 49,
    49, 49, 48, 48, 48, 48, 47, 47, 47, 46, 46, 46, 45, 45, 45, 45, 44, 44, 44, 44, 43, 43, 52, 51, 51, 51, 51, 50, 50,
    50, 49, 49, 49, 48, 48, 48, 48, 47, 47, 47, 46, 46, 46, 45, 45, 45, 45, 44, 44, 44, 44, 43, 43, 43, 64, 53, 51, 51,
    50, 50, 50, 50, 49, 49, 48, 48, 48, 48, 47, 47, 47, 46, 46, 46, 45, 45, 45, 45, 44, 44, 44, 44, 43, 43, 43, 43, 72,
    54, 119, 156, 142, 113, 173, 123, 133, 109, 99, 149, 119, 115, 66, 119, 85, 111, 133, 105, 141, 101, 110, 121, 60, 44,
    44, 43, 43, 43, 42, 42, 71, 53, 88, 120, 133, 134, 137, 112, 117, 153, 136, 95, 130, 119, 70, 150, 118, 119, 131, 97,
    120, 143, 96, 141, 62, 43, 43, 43, 43, 42, 42, 42,
)


def _like(im: Any, gray: Any, pts: Any, off: int, box: Tuple, ref: Tuple) -> bool:
    from PIL import ImageStat
    w, h = im.size
    for a, b, *rgb in pts:
        if any(abs(p - q) > off for p, q in zip(im.getpixel((int(w * a), int(h * b))), rgb)):
            return False

    def at(n: int, k: int, lo: float, hi: float, z: int) -> int:
        return int(z * (lo + (hi - lo) * k / n))
    v = []
    for r in range(_ROWS):
        y0, y1 = at(_ROWS, r, box[2], box[3], h), at(_ROWS, r + 1, box[2], box[3], h)
        for c in range(_COLS):
            x0, x1 = at(_COLS, c, box[0], box[1], w), at(_COLS, c + 1, box[0], box[1], w)
            v.append(ImageStat.Stat(gray.crop((x0, y0, max(x1, x0 + 1), max(y1, y0 + 1)))).mean[0])
    mv, mr = sum(v) / len(v), sum(ref) / len(ref)
    a = sum((p - mv) * (q - mr) for p, q in zip(v, ref))
    b, c = sum((p - mv) ** 2 for p in v), sum((q - mr) ** 2 for q in ref)
    return b > 0 and a / (b * c) ** .5 > .8


def is_card(jpg: Optional[bytes]) -> bool:
    """Is this the box's gray card (or KanexPro's own still)? Decodes the picture: run it in the executor. Bytes that are no
    picture are not the card."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(jpg or b""))
        w, h = im.size
        if w < 160 or h < 90 or w * h > 4096 * 2304:
            return False
        im = im.convert("RGB")
        gray = im.convert("L")
        return _like(im, gray, _CARD_PTS, 9, _CARD_BOX, _CARD_REF) or _like(im, gray, _OWN_PTS, 16, _OWN_BOX, _OWN_REF)
    except Exception:
        return False


_STILL: Dict[str, bytes] = {}


def still() -> bytes:
    """KanexPro's still: the mark and "Waiting for a picture" (read once; in the executor)."""
    if "jpg" not in _STILL:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "www", "waiting.jpg"), "rb") as f:
            _STILL["jpg"] = f.read()
    return _STILL["jpg"]


def look(jpg: bytes) -> bool:
    """is_card, with the still read beside it: one executor job a frame."""
    still()
    return is_card(jpg)


def signal(state: Dict[str, Any]) -> Optional[bool]:
    """What the box says of its input: True a signal, False none, None not read. A box that says nothing of the signal but
    names a format has one."""
    s, d = str(state.get("signal") or "").strip().lower(), str(state.get("input") or "").strip().lower()
    if s in ("no", "none", "0", "false", "off") or "no signal" in d or d == "nosignal":
        return False
    return True if s or d not in ("", "none") else None


def short_format(state: Dict[str, Any]) -> str:
    """"1920 x 1080, P60, 2 CH Stereo" -> "1080p60"; "" when it says something else."""
    m = re.search(r"\d{3,4}\s*x\s*(\d{3,4})\s*,\s*P?(\d+)", str(state.get("input") or ""), re.I)
    return "%sp%s" % m.groups() if m else ""


class NoPicture:
    """One camera's frames: what to show for each, held for 2 s so nothing blinks."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.card: Optional[bool] = None
        self.good: Optional[bytes] = None
        self.at = 0.0
        self.since: Optional[float] = None

    def frame(self, jpg: bytes, card: bool) -> bytes:
        """The bytes to hand out for this frame."""
        now = self.clock()
        if self.card is None or now - self.at > STALE_S:
            self.card, self.since = card, None
        elif card == self.card:
            self.since = None
        else:
            self.since = now if self.since is None else self.since
            if now - self.since >= HOLD_S:
                self.card, self.since = card, None
        self.at = now
        if not card:
            self.good = jpg
        elif self.card:
            self.good = None
        return still() if self.card or self.good is None else self.good

    def lost(self) -> None:
        """No answer. One missed frame changes nothing; after 6 s without any, nothing is known of the picture."""
        if self.clock() - self.at > STALE_S:
            self.card = self.good = None

    def why(self, state: Dict[str, Any]) -> Dict[str, str]:
        """The attributes that say why there is no picture; empty while there is one, or nobody looks."""
        if not self.card or self.clock() - self.at > SAY_S:
            return {}
        sig = signal(state)
        if sig is False:
            return {"no_picture": NONE}
        if sig is None:
            return {"no_picture": WAIT}
        f = short_format(state)
        return dict({"no_picture": HELD}, **({"no_picture_format": f} if f else {}))


class NoPictureCamera:
    """What a camera adds to itself (camera.py, stream_entity.py): each frame looked at before it is handed out, and the state
    written when the reason changes, so a page drawing the card hears of it."""

    def _np_start(self) -> None:
        self._np = NoPicture()
        self._np_state: Dict[str, Any] = {}
        self._np_said: Dict[str, str] = {}

    async def _np_show(self, jpg: Optional[bytes], card: Optional[bool], state: Dict[str, Any]) -> Optional[bytes]:
        """jpg as it may be shown. card: already known to be (or not to be) a no-picture answer; None: look at it."""
        self._np_state = state
        if card is None and jpg is not None:
            card = await self.hass.async_add_executor_job(look, jpg)
        elif card:
            await self.hass.async_add_executor_job(still)
        out = None
        if card or jpg is not None:
            out = self._np.frame(jpg or b"", bool(card))
        else:
            self._np.lost()
        if self._np.why(state) != self._np_said:
            self.async_write_ha_state()
        return out

    def _np_attrs(self) -> Dict[str, str]:
        self._np_said = self._np.why(self._np_state)
        return self._np_said
