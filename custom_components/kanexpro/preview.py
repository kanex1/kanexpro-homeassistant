"""A live picture of an AV-over-IP source, asked of the encoder itself.

An encoder gives its picture on its own address:
  - :8080/?action=snapshot   its second stream: a new frame on every request, in under 0.1 s;
  - :80/cap.bmp              its own capture (a JPEG), a new frame every few seconds, when the second stream is off.
An encoder Home Assistant reaches on its own address ("Connect to: The box itself") is asked there. One behind its
controller sits on the controller's own video network (169.254.x.x), which Home Assistant cannot reach: its picture is
read from the controller's own web page (CtlCapture below), which needs no setting up on the controllers measured
(AVO-IPCTL-265HD 2.03.24, AVO-IPCTL-265 2.01.02, AVO-IPCTL-JP2K 2.00.13; AVO-IPCTL-SDV 3.00.21 since 1.4.26). Only reads;
nothing is set on a box.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

_LOGGER = logging.getLogger(__name__)

PREVIEW = "preview"
SNAP = (8080, "/?action=snapshot", 2.5)
CAP = (80, "/cap.bmp", 4.0)
LIMIT = 2_000_000
SKIP_SNAP_S = 300

NO_PIC_CONTROLLER = "No picture: behind its controller"
NO_PIC_BOX = "No picture from this box"
NO_PIC_LOGIN = "No picture: add the controller's web login in Configure"
NO_PIC_SIGNAL = "No picture: no signal"
NO_PIC_OFFLINE = "No picture: offline"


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


CONF_WEB_USER = "web_user"
CONF_WEB_PASSWORD = "web_password"
CAP_MODELS = ("AVO-IPCTL-JP2K", "AVO-IPCTL-265HD", "AVO-IPCTL-265", "AVO-IPCTL-SDV")
NO_MX_MODELS = ("AVO-IPCTL-SDV",)

PLACEHOLDERS: Dict[str, str] = {
    "feb16b9bd9bb66aa7e9adf66709984aa5a0d4b984c7d05df9a84508b440f52c4": "loading",
    "fc35cfb6e38061b2a9dba8fa0a40f1e5a5737972f59baa9c27251829b91cad1d": "nosignal",
    "5e403681d05728762dee2369bf5e3d7453e3084df7eeb1f09497cb7b81319b58": "nodisplay",
    "8cf1d77fcb7831ad32026f041d809bb004312a822413ebb1a2a32fd84ef127fd": "offline",
    "855c641be8d1a9d1e9298fb145e0c661948b945451955676d53311a75bca1f2b": "previewoff",
    "a36f210c1195de297b02b63778461d637fb8d0c16093f1a3cb63b5a445859b39": "rxoffline",
    "450c8ec97a4b054d39de6cffe90e5f0ad266412052b24aa7adc8bf510b8dc20b": "txoffline",
    "1bbe94f756b918fd39cf0601f63999b6cc1c0468189302a006ba9a04568d41f7": "nosignal",
}


NO_SIGNAL_KIND = "nosignal"


def placeholder(jpg: Optional[bytes]) -> str:
    """Which firmware placeholder these bytes are ("loading", "nosignal", ...); "" = none of them."""
    return PLACEHOLDERS.get(hashlib.sha256(jpg).hexdigest(), "") if jpg else ""
CAP_GAP = 0.7
CAP_TIMEOUT = 6.0
CAP_MAX = 256 * 1024
CAP_NO_LOGIN = 600
MX_EVERY = 30.0
CTL_PREVIEW = "preview_enc%d"
_URI_SAFE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789;,/?:@&=+$-_.!~*'()#"
_COMP_SAFE = "-_.!~*'()"


def can_capture(model: Optional[str]) -> bool:
    return str(model or "").upper() in CAP_MODELS


def web_login(opts: Any) -> Optional[Tuple[str, str]]:
    """The controller web login given in Configure, or None."""
    user, pw = str((opts or {}).get(CONF_WEB_USER) or "").strip(), str((opts or {}).get(CONF_WEB_PASSWORD) or "")
    return (user, pw) if user and pw else None


def quote(text: str, safe: str = "") -> str:
    """Percent-encode text's UTF-8 bytes, letters, digits and safe left as they are (encodeURI / encodeURIComponent)."""
    keep = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-~" + safe.encode())
    return "".join(chr(b) if b in keep else "%%%02X" % b for b in str(text).encode("utf-8"))


def login_body(user: str, pw: str) -> bytes:
    """The controller page's own sign-in: a form string (posted as text/json), the password encodeURI'd and base64'd."""
    b64 = base64.b64encode(quote(pw, safe=_URI_SAFE).encode()).decode()
    return ("action=login&user=%s&passwd=%s" % (quote(user, safe=_COMP_SAFE), quote(b64, safe=_COMP_SAFE))).encode()


def ip_plain(ip: Any) -> str:
    """'169.254.010.001' -> '169.254.10.1' (GET STATUS pads each part); "" for anything else."""
    t = str(ip or "").strip()
    if not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", t):
        return ""
    parts = [int(x) for x in t.split(".")]
    return ".".join(str(x) for x in parts) if all(x <= 255 for x in parts) else ""


def cap_id(m: Any) -> str:
    """An encoder's id as the controller's media server keys it ('6c-df-fb-02-3a-c4-00-01'), from that id or a MAC."""
    t = str(m or "").strip()
    if re.fullmatch(r"[0-9A-Fa-f]{2}(-[0-9A-Fa-f]{2}){7}", t):
        return t.lower()
    h = re.sub(r"[^0-9A-Fa-f]", "", t).lower()
    return "-".join(h[i:i + 2] for i in range(0, 12, 2)) + "-00-01" if len(h) == 12 and len(t) <= 17 else ""


def capture_path(enc: str, mid: str, w: int = 240) -> str:
    p = "/cgi-bin/capture.cgi?hostip=%s&capwidth=%d" % (quote(enc, safe=""), w)
    return p + ("&hostmacaddress=" + quote(mid, safe="") if mid else "")


def _no_pic13(b: bytes) -> bool:
    t = (b or b"")[:512].lower()
    return b"resource not exist" in t or re.search(rb'"result_val"\s*:\s*13\b', t) is not None


class CtlCapture:
    """One controller's pictures of its encoders: its web session, pacing and last picture of each. http(method, path, body,
    ctype) -> (status, bytes) is the controller's web page (_web_page, or any stand-in)."""

    def __init__(self, host: str, login: Optional[Tuple[str, str]], http, mx: bool = True):
        self.host, self.login, self.http = host.strip(), login, http
        self.use_mx = mx
        self.good: Dict[str, str] = {}
        self.lock = asyncio.Lock()
        self.signed_in = False
        self.last = 0.0
        self.refused_at = 0.0
        self.mx: Tuple[float, list] = (0.0, [])
        self.frames: Dict[str, Tuple[float, bytes]] = {}
        self.why: Dict[str, str] = {}
        self.kind: Dict[str, str] = {}

    async def _sign_in(self) -> bool:
        if self.login is None or (self.refused_at and time.monotonic() - self.refused_at < CAP_NO_LOGIN):
            return False
        try:
            code, body = await self.http("POST", "/cgi-bin/userauthen.cgi", login_body(*self.login), "text/json")
        except (OSError, asyncio.TimeoutError):
            return False
        if code == 200 and b"ok" in body[:4096]:
            self.signed_in, self.refused_at = True, 0.0
            return True
        if code < 500:
            self.refused_at = time.monotonic()
            _LOGGER.warning("%s: the controller did not accept the web login given in Configure", self.host)
        return False

    async def _mx_id(self, enc: str) -> str:
        if not self.use_mx:
            return ""
        at, ins = self.mx
        if time.monotonic() - at > MX_EVERY or not at:
            try:
                code, body = await self.http("GET", "/cgi-bin/getjson.cgi?json=mxsta", None, None)
                j = json.loads(body.decode("utf-8", "replace")) if code == 200 else {}
                ins = [x for x in (j.get("in") or []) if isinstance(x, dict)] if isinstance(j, dict) else []
            except (OSError, ValueError, asyncio.TimeoutError):
                ins = []
            self.mx = (time.monotonic(), ins)
        row = next((x for x in ins if ip_plain(x.get("ip")) == enc), {})
        return cap_id(row.get("macAddress"))

    async def _get(self, path: str) -> Tuple[int, bytes]:
        try:
            code, body = await self.http("GET", path, None, None)
        except (OSError, asyncio.TimeoutError):
            return -1, b""
        return code, body[:CAP_MAX + 1]

    async def picture(self, enc: str, alt: str = "") -> Optional[bytes]:
        """A picture of the encoder at enc (the controller's video network address), or None; alt: a second address the
        controller lists for it (its SNAPURL: the 4K H.265 one's, and the SDVoE one's, where the picture is), asked when the
        first gives none, and first once it had the picture. A firmware placeholder is never the picture (why "placeholder")."""
        enc = ip_plain(enc)
        if not enc:
            return None
        async with self.lock:
            f = self.frames.get(enc)
            if f and time.monotonic() - f[0] < CAP_GAP:
                return f[1]
            d = CAP_GAP - (time.monotonic() - self.last)
            if d > 0:
                await asyncio.sleep(d)
            self.last = time.monotonic()
            if self.login is not None and not self.signed_in and not await self._sign_in():
                self.why[enc] = "login"
                return None
            mid = await self._mx_id(enc)
            ids = [i for i in dict.fromkeys([mid, ""]) if i is not None]
            addrs = [enc] + ([ip_plain(alt)] if ip_plain(alt) and ip_plain(alt) != enc else [])
            if self.good.get(enc) in addrs[1:]:
                addrs.reverse()
            held = False
            self.kind.pop(enc, None)
            for addr in addrs:
                got = await self._at(enc, addr, ids)
                if got == "placeholder":
                    held = True
                    continue
                if isinstance(got, bytes):
                    self.frames[enc] = (time.monotonic(), got)
                    self.why.pop(enc, None)
                    self.kind.pop(enc, None)
                    self.good[enc] = addr
                    return got
                if got == "login":
                    return None
            if held:
                self.why[enc] = "placeholder"
            return None

    async def _at(self, enc: str, addr: str, ids: List[str]):
        """One address: the JPEG, or why none ("placeholder", "none", "login", "error"; also kept in self.why)."""
        for i in ids:
            for again in (False, True):
                code, body = await self._get(capture_path(addr, i))
                if code == 200 and body[:2] == b"\xff\xd8" and len(body) <= CAP_MAX:
                    if placeholder(body):
                        if self.kind.get(enc) != NO_SIGNAL_KIND:
                            self.kind[enc] = placeholder(body)
                        return "placeholder"
                    return body
                if code == 200 and _no_pic13(body):
                    self.why[enc] = "none"
                    break
                signed_out = code in (401, 403) or 300 <= code < 400 or (code == 200 and (not body.strip() or b"login" in body.lower()))
                if signed_out and not again:
                    self.signed_in = False
                    if await self._sign_in():
                        continue
                self.why[enc] = "login" if signed_out else "error"
                return self.why[enc]
        return self.why.get(enc, "none")

    def state(self, enc: str) -> Dict[str, Any]:
        f = self.frames.get(ip_plain(enc))
        return {"via": "controller", "last_picture_age": None if f is None else round(time.monotonic() - f[0], 1),
                "why": self.why.get(ip_plain(enc))}


def ctl_encoders(entry: Any) -> List[int]:
    """The encoders of a controller whose web page makes their pictures, as it lists them now (no login needed to try)."""
    coord = getattr(entry, "runtime_data", None)
    box = getattr(coord, "box", None)
    if box is None or not can_capture(box.p.get("model")):
        return []
    seen = getattr(box, "ctl_seen", None) or {}
    return sorted(int(n) for n in (seen.get("enc") or {}))


def camera_names(entry: Any) -> List[str]:
    """The name part ("<entry uid>-<name>") of every camera this entry makes (orphans.py, platforms_of)."""
    box = entry.runtime_data.box
    out = [PREVIEW] if has_preview(getattr(box, "itself", False), _role(entry)) else []
    from .stream import names_for
    out += names_for(box, "camera")
    return out + [CTL_PREVIEW % n for n in ctl_encoders(entry)]


_CAPS: Dict[Tuple[str, Optional[Tuple[str, str]]], CtlCapture] = {}


def link_local(ip: Any) -> bool:
    """An address on a controller's own video network (169.254.x.x): nothing off that network reaches it."""
    return ip_plain(ip).startswith("169.254.")


def capture_for(hass: Any, host: str, login: Optional[Tuple[str, str]], model: Optional[str] = None) -> CtlCapture:
    """The one CtlCapture of a controller (every camera of it shares its session and its 700 ms pacing)."""
    key = (host, login)
    c = _CAPS.get(key)
    if c is None:
        for k in [k for k in _CAPS if k[0] == host]:
            _CAPS.pop(k)
        mx = str(model or "").upper() not in NO_MX_MODELS
        c = _CAPS[key] = CtlCapture(host, login, _web_page(host, login), mx=mx)
    return c


def _web_page(host: str, login: Optional[Tuple[str, str]], port: int = 80):
    """The controller's web page over plain HTTP/1.0 (asyncio streams): its session cookie kept, the login sent as the page
    expects it, at most CAP_MAX bytes read, CAP_TIMEOUT for the whole request."""
    jar: Dict[str, str] = {}
    auth = "Basic " + base64.b64encode(("%s:%s" % login).encode()).decode() if login else None

    async def one(method: str, path: str, body: Optional[bytes], ctype: Optional[str]) -> Tuple[int, bytes]:
        reader, writer = await asyncio.open_connection(host, port)
        try:
            head = ["%s %s HTTP/1.0" % (method, path), "Host: %s" % host, "Connection: close"]
            if auth:
                head.append("Authorization: %s" % auth)
            if jar:
                head.append("Cookie: " + "; ".join("%s=%s" % kv for kv in jar.items()))
            if body is not None:
                head += ["Content-Type: %s" % (ctype or "application/octet-stream"), "Content-Length: %d" % len(body)]
            writer.write(("\r\n".join(head) + "\r\n\r\n").encode("latin-1") + (body or b""))
            await writer.drain()
            buf = b""
            while len(buf) <= CAP_MAX + 8192:
                chunk = await reader.read(16384)
                if not chunk:
                    break
                buf += chunk
        finally:
            writer.close()
        top, _, rest = buf.partition(b"\r\n\r\n")
        lines = top.decode("latin-1", "replace").split("\r\n")
        m = re.match(r"HTTP/\d\.\d\s+(\d{3})", lines[0] if lines else "")
        for ln in lines[1:]:
            k, _, v = ln.partition(":")
            if k.strip().lower() == "set-cookie":
                name, _, val = v.strip().split(";", 1)[0].partition("=")
                if name:
                    jar[name.strip()] = val.strip()
        return (int(m.group(1)) if m else -1), rest[:CAP_MAX + 1]

    async def http(method: str, path: str, body: Optional[bytes], ctype: Optional[str]) -> Tuple[int, bytes]:
        return await asyncio.wait_for(one(method, path, body, ctype), CAP_TIMEOUT)
    return http

def _role(entry: Any) -> Optional[str]:
    from .const import entry_role
    return entry_role(entry.data, entry.unique_id)
