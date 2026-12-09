"""How the link to one box is doing: online, the time of its last reply, errors since start, and the last lines sent and
received. Plain Python with no Home Assistant import; the link keeps one per box. Nothing here asks the box
anything: firmware, temperature, fan and uptime are shown only where the model's own reads already fill them.
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, List, Optional

KEEP = 40
CUT = 400
HEALTH_KEY_RE = re.compile(r"(firmware|version|temp|fan|uptime)", re.I)


def _stamp(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


class Health:
    def __init__(self) -> None:
        self.started = time.time()
        self.online: Optional[bool] = None
        self.last_reply: Optional[float] = None
        self.refused = 0
        self.no_answer = 0
        self.lines: List[Dict[str, Any]] = []

    @property
    def errors(self) -> int:
        """Errors since start: commands the box refused plus commands it did not answer."""
        return self.refused + self.no_answer

    def _keep(self, cmd: str, what: str, text: str) -> None:
        self.lines.append({"at": time.time(), "sent": cmd, what: text[:CUT]})
        del self.lines[:-KEEP]

    def reply(self, cmd: str, text: str) -> None:
        self.online = True
        self.last_reply = time.time()
        self._keep(cmd, "reply", text)

    def refusal(self, cmd: str, text: str = "") -> None:
        """The box answered, and the answer was a refusal."""
        self.online = True
        self.last_reply = time.time()
        self.refused += 1
        self._keep(cmd, "refused", text)

    def silent(self, cmd: str, why: str, offline: bool = True) -> None:
        """No answer: the box could not be reached, closed the link, or said nothing in time."""
        if offline:
            self.online = False
        self.no_answer += 1
        self._keep(cmd, "error", why)

    def link_up(self) -> None:
        """The box took the connection: online, and that moment is its last reply until it says something."""
        self.online = True
        self.last_reply = time.time()
        self.lines.append({"at": self.last_reply, "link": "up"})
        del self.lines[:-KEEP]

    def heard(self, text: str) -> None:
        """The box sent something nobody asked for (an event, a keepalive, a banner): online, and it is the last reply."""
        self.online = True
        self.last_reply = time.time()
        self.lines.append({"at": self.last_reply, "event": (text.strip() or "(a blank line)")[:CUT]})
        del self.lines[:-KEEP]

    def link_down(self, why: str) -> None:
        """The link went down (the box closed it, or it was closed here): offline until it is back."""
        self.online = False
        self.lines.append({"at": time.time(), "link": "down", "why": why[:CUT]})
        del self.lines[:-KEEP]

    def age(self, now: Optional[float] = None) -> Optional[float]:
        """Seconds since the last reply (None before the first)."""
        if self.last_reply is None:
            return None
        return max(0.0, (now or time.time()) - self.last_reply)

    def summary(self) -> Dict[str, Any]:
        return {
            "online": self.online,
            "last_reply": _stamp(self.last_reply) if self.last_reply else None,
            "seconds_since_last_reply": None if self.last_reply is None else round(self.age(), 1),
            "errors_since_start": self.errors,
            "refused": self.refused,
            "no_answer": self.no_answer,
            "since": _stamp(self.started),
        }

    def recent(self) -> List[Dict[str, Any]]:
        return [dict(x, at=_stamp(x["at"])) for x in self.lines]


def health_readings(state: Dict[str, Any]) -> Dict[str, Any]:
    """The readings a box's own reads already fill that say how it is: version / firmware, temperature, fan, uptime."""
    return {k: v for k, v in state.items() if isinstance(k, str) and HEALTH_KEY_RE.search(k)}


def dump(model: str, version: str, health: Health, state: Dict[str, Any], hide: List[str]) -> Dict[str, Any]:
    """The "Send diagnostics" text: the box's health, its health readings, every reading and the last lines sent and
    received. Each string in hide (the box's address) is replaced wherever it appears."""
    out = {"model": model, "profile_version": version, "health": health.summary(), "health_readings": health_readings(state),
           "readings": {k: v for k, v in state.items()}, "recent": health.recent()}
    return _hide(out, hide)


def hide(x: Any, addresses: List[str]) -> Any:
    """x with each of the addresses replaced wherever it appears (in strings, keys, lists)."""
    return _hide(x, addresses)


def _hide(x: Any, hide: List[str]) -> Any:
    hide = [h for h in hide if h]
    if isinstance(x, str):
        for h in hide:
            x = x.replace(h, "**REDACTED**")
        return x
    if isinstance(x, dict):
        return {_hide(k, hide) if isinstance(k, str) else k: _hide(v, hide) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_hide(v, hide) for v in x]
    return x


_FW_NUM = re.compile(r"(?<![\w.])v?(\d+(?:\.\d+)+[a-z]?)(?![\w.])", re.I)
_FW_PARTS = (("firmware", ""), ("version", ""), ("rx_version", "RX "), ("web_firmware", "Web "))


def firmware_text(state: Dict[str, Any]) -> str:
    parts = []
    for key, tag in _FW_PARTS:
        v = state.get(key) if isinstance(state, dict) else None
        if v is None or isinstance(v, (bool, dict, list)) or not str(v).strip():
            continue
        nums = []
        for n in _FW_NUM.findall(str(v)):
            if n not in nums:
                nums.append(n)
        if nums:
            parts.append((tag, " ".join(nums)))
    if any(t == "RX " for t, _ in parts):
        parts = [("TX " if t == "" else t, v) for t, v in parts]
    return ", ".join(t + v for t, v in parts)[:60]
