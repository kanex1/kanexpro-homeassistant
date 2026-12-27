"""A streaming encoder's Stream page in Home Assistant : AVO-IP265-STREAM, prosumer first.

What the profile's "stream" section (from the driver's own ops) is made into:

  - Go live (switch): the platform's push address + the stream key, the main stream Start, the push On. End = the push Off.
    The push is always H.264 (YouTube, Facebook and Twitch over plain RTMP expect it): a main
    stream on H.265 (Best 4K) is switched to H.264 for the push and put back to H.265 at End. The unit has one main encoder,
    so its RTSP / HLS / multicast are H.264 while it is live too; outside a push they keep the user's codec.
    The platform and the key are set in Configure. The key is write-only: never shown back, never in a state, an attribute,
    a log line, the box's health record or a diagnostics download; it goes to the box only inside Go live.
  - Quality (select): three plain presets (Best 4K, Smooth 1080p, Low data); anything set by hand reads Custom.
  - Live status, Live for, Input (sensors).
  - Preview (camera): the unit's own web preview, a 1280x720 JPEG (WebPreview below).
Nothing here imports Home Assistant except through the callers, so the logic stands on its own.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

from . import link as wire
from .link import LinkError

_LOGGER = logging.getLogger(__name__)

CONF_PLATFORM = "stream_platform"
CONF_CUSTOM_URL = "stream_custom_url"
CONF_STREAM_KEY = "stream_key"
CONF_KEY_CLEAR = "stream_key_clear"
CONF_WEB_USER = "stream_web_user"
CONF_WEB_PASSWORD = "stream_web_password"
SECRET_OPTIONS = frozenset((CONF_STREAM_KEY, CONF_WEB_USER, CONF_WEB_PASSWORD))

GO_LIVE, QUALITY, LIVE_STATUS, LIVE_FOR, INPUT_NOW, STREAM_PREVIEW, PUSH_SENDS = (
    "go_live", "quality", "live_status", "live_for", "input_signal", "stream_preview", "push_sends")
NAMES = {"switch": [GO_LIVE], "select": [QUALITY], "sensor": [LIVE_STATUS, LIVE_FOR, INPUT_NOW, PUSH_SENDS], "camera": [STREAM_PREVIEW]}

H265, H264 = 1, 2
_RES_WORDS = {1: "Same as input", 2: "4K", 3: "1080p", 4: "720p"}

CUSTOM = "Custom"
NOT_LIVE, STARTING, LIVE, FAILED = "Not live", "Starting", "Live", "Push failed"
LIVE_STATES = [NOT_LIVE, STARTING, LIVE, FAILED]
NO_SIGNAL = "No signal"

_PUSHING = re.compile(r"push|connected|^on$|success|living|^live", re.I)
_FAILED = re.compile(r"fail|error|disconnect|refus|timeout|^no$", re.I)
PICK_EVERY = 4
PUSH_KEYS, INPUT_KEYS = ["rtmp", "rtmp_status"], ["signal", "input"]
SELDOM_KEYS = frozenset(("firmware", "serial_no", "mac", "ip_method", "ip_addr", "subnet", "gateway", "dns1", "dns2", "ntp", "ntp_port", "https",
                         "dot1x", "close_mode", "hls_url", "hls2_url", "local_rtmp", "local_rtmp2"))
SELDOM_EVERY = 600.0
QUICK_EVERY, QUICK_FOR = 3.0, 60.0
SETTLE = 0.5


def web_login(options: Dict[str, Any]) -> Optional[tuple]:
    user, pw = str(options.get(CONF_WEB_USER) or "").strip(), str(options.get(CONF_WEB_PASSWORD) or "")
    return (user, pw) if user and pw else None


def keep_secrets(old: Dict[str, Any], new: Dict[str, Any]) -> Dict[str, Any]:
    """Configure's answer to keep: an empty stream key keeps the one saved before, unless "Forget the stream key" is
    ticked; an empty web password keeps the one before (same user), an empty user clears both."""
    out = dict(new)
    clear = out.pop(CONF_KEY_CLEAR, False)
    if clear:
        out.pop(CONF_STREAM_KEY, None)
    elif not str(out.get(CONF_STREAM_KEY) or "").strip():
        if (old or {}).get(CONF_STREAM_KEY):
            out[CONF_STREAM_KEY] = old[CONF_STREAM_KEY]
        else:
            out.pop(CONF_STREAM_KEY, None)
    else:
        out[CONF_STREAM_KEY] = str(out[CONF_STREAM_KEY]).strip()
    user = str(out.get(CONF_WEB_USER) or "").strip()
    if not user:
        out.pop(CONF_WEB_USER, None)
        out.pop(CONF_WEB_PASSWORD, None)
    else:
        out[CONF_WEB_USER] = user
        if not out.get(CONF_WEB_PASSWORD):
            if (old or {}).get(CONF_WEB_PASSWORD) and (old or {}).get(CONF_WEB_USER) == user:
                out[CONF_WEB_PASSWORD] = old[CONF_WEB_PASSWORD]
            else:
                out.pop(CONF_WEB_PASSWORD, None)
    if out.get(CONF_PLATFORM) != CUSTOM:
        out.pop(CONF_CUSTOM_URL, None)
    return out


def stream_of(box: Any) -> Optional[Dict[str, Any]]:
    return (getattr(box, "p", None) or {}).get("stream")


def names_for(box: Any, platform: str) -> List[str]:
    return list(NAMES.get(platform, [])) if stream_of(box) else []


class StreamError(ValueError):
    """Something Go live / Quality cannot do, in words for the user (nothing was sent)."""


def fmt(spec: Dict[str, Any], op: str, args: Dict[str, Any]) -> str:
    """The command of one of the stream ops, as the driver table writes it (core.Box.fmt's rules, plus the bracket rule:
    a value sits inside [ ], so it may hold no ']' or '!', and no space or line break for an address or a key)."""
    o = spec["ops"][op]
    cmd = o["Cmd"]
    for a in o["Args"]:
        v = args.get(a["Name"])
        if a.get("Text"):
            t = "" if v is None else str(v)
            if re.search(r"[\]!\s]", t):
                raise StreamError("%s: no spaces, ']' or '!'" % a["Name"])
            if len(t) > (a.get("Max") or 20):
                raise StreamError("%s: at most %d characters" % (a["Name"], a.get("Max") or 20))
        elif a.get("Bool"):
            t = a["On"] if v else a["Off"]
        else:
            n = int(v)
            if n < a["Lo"] or n > a["Hi"]:
                raise StreamError("%s: %s out of range" % (op, a["Name"]))
            t = a["Words"][n - a["Lo"]] if a.get("Words") else "%d" % n
        cmd = cmd.replace("{" + a["Name"] + "}", t)
    if "{" in cmd or re.search(spec["never"], cmd):
        raise StreamError("%s: not something this integration sends" % op)
    return cmd


def push_target(spec: Dict[str, Any], options: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """{url, key} from Configure, or None when Go live is not set up (no platform address or no key)."""
    plat = options.get(CONF_PLATFORM)
    key = str(options.get(CONF_STREAM_KEY) or "").strip()
    url = next((p["url"] for p in spec["platforms"] if p["name"] == plat), None)
    if plat == CUSTOM:
        url = str(options.get(CONF_CUSTOM_URL) or "").strip()
    if not url or not key:
        return None
    url = url.rstrip("/")
    if not re.match(r"^rtmps?://", url, re.I):
        raise StreamError("The push address starts rtmp:// or rtmps://")
    if len(url) + 1 + len(key) > spec.get("target_max", 128):
        raise StreamError("The push address and stream key together are at most %d characters" % spec.get("target_max", 128))
    return {"url": url, "key": key}


def check_target(spec: Dict[str, Any], options: Dict[str, Any]) -> Optional[str]:
    """Configure's check: None if fine, else the error key (strings.json options.error)."""
    if options.get(CONF_PLATFORM) == CUSTOM and options.get(CONF_CUSTOM_URL) and not re.match(r"^rtmps?://\S+$", str(options[CONF_CUSTOM_URL]).strip(), re.I):
        return "bad_push_url"
    try:
        t = push_target(spec, options)
        if t is not None:
            fmt(spec, "rtmp_target", t)
    except StreamError as e:
        return "push_too_long" if "characters" in str(e) else "bad_push_url"
    return None


def pick_of(read: Dict[str, Any], raw: str) -> Optional[int]:
    """A pick read's value (1-based, as its control sends it) from a reply, or None."""
    m = re.search(read["re"], raw, re.I)
    if not m:
        return None
    v = m.group(1).strip()
    if read.get("int"):
        return int(v)
    for i, r in enumerate(read["pick"]):
        if re.search(r, v, re.I):
            return i + read.get("base", 1)
    return None


def live_state(state: Dict[str, Any]) -> Optional[str]:
    """Not live / Starting / Live / Push failed, from the push on/off, its status and the main stream state."""
    on = state.get("rtmp")
    if on is None:
        return None
    if not on:
        return NOT_LIVE
    st = str(state.get("rtmp_status") or "").strip()
    if _FAILED.search(st):
        return FAILED
    if _PUSHING.search(st) and state.get("stream_main_stream") in (None, 1):
        return LIVE
    return STARTING


def input_text(state: Dict[str, Any]) -> Optional[str]:
    """'1080p60 HDMI'-style input words, or No signal."""
    sig, data = state.get("signal"), state.get("input")
    if sig is None and data is None:
        return None
    s = str(sig or "").strip().lower()
    d = str(data or "").strip()
    if s in ("no", "none", "0", "false", "off") or not d or d.lower() in ("no signal", "nosignal", "none"):
        return NO_SIGNAL
    return d


def push_sends(state: Dict[str, Any], options: Dict[str, Any]) -> Optional[str]:
    """What Go live sends, in words for the card: '4K in H.264 for YouTube'. None until a platform is chosen."""
    plat = options.get(CONF_PLATFORM)
    if not plat:
        return None
    res = _RES_WORDS.get(state.get("stream_resolution"))
    return "%sH.264 for %s" % (res + " in " if res else "", "your server" if plat == CUSTOM else plat)


def quality_of(spec: Dict[str, Any], state: Dict[str, Any], codec_back: Optional[int] = None) -> Optional[str]:
    """The preset whose every value the box reads now, else Custom; None before anything is read. While Go live has the
    main stream on H.264 in place of the user's H.265 (codec_back), the preset is read with the user's codec."""
    have = {"codec": codec_back or state.get("stream_codec"), "resolution": state.get("stream_resolution"),
            "rate_control": state.get("stream_rate_control"), "bitrate": state.get("bitrate"), "fps": state.get("fps"), "gop": state.get("gop")}
    if all(v is None for v in have.values()):
        return None
    for p in spec["presets"]:
        if all(have[k] is None or int(have[k]) == int(v) for k, v in p["set"].items() if k in have):
            return p["name"]
    return CUSTOM


class Stream:
    """The Stream half of one streaming encoder: its extra reads, Go live, End and Quality, on the box's own link."""

    def __init__(self, box: Any):
        self.box = box
        self.spec = stream_of(box)
        self.polls = 0
        self.seldom_at: Optional[float] = None
        self.starting_since: Optional[float] = None
        self.live_since: Optional[float] = None
        self.last_error: Optional[str] = None
        self.codec_back: Optional[int] = None

    async def poll(self, link: Any, shown: Any = None) -> None:
        """One poll of the box, its own reads and the stream's. First the live state and the input, given to the entities at
        once (shown); then the rest; the push again at the end. Codec, resolution and bitrate kind every PICK_EVERY polls, what
        hardly ever changes every SELDOM_EVERY seconds. While a push is starting, only the push."""
        quick = self.hurry()
        await self._push(link)
        if quick:
            return
        await link.poll(INPUT_KEYS)
        if shown is not None:
            shown()
        seldom = self.seldom_at is None or time.monotonic() - self.seldom_at >= SELDOM_EVERY
        first = set(PUSH_KEYS + INPUT_KEYS) | (set() if seldom else SELDOM_KEYS)
        await link.poll([k for a in self.box.asks() for k in a["keys"] if k not in first])
        every = self.polls % PICK_EVERY == 0
        self.polls += 1
        for r in self.spec["reads"]:
            if r["key"] != "main_stream" and (seldom if r.get("seldom") else every):
                await self._read(link, r)
        if seldom:
            self.seldom_at = time.monotonic()
        await self._push(link)

    async def _push(self, link: Any) -> None:
        """Is it live: the push on or off, its status, and the main stream's state."""
        await link.poll(PUSH_KEYS)
        await self._read(link, next(r for r in self.spec["reads"] if r["key"] == "main_stream"))
        self.track()

    def hurry(self) -> bool:
        """A push was turned on and is not live yet: read it soon again (coordinator.py)."""
        return self.starting_since is not None and time.monotonic() - self.starting_since < QUICK_FOR

    def missed(self) -> None:
        """The box did not answer a poll: it may come back changed, so the next one reads everything."""
        self.seldom_at, self.polls = None, 0

    async def read_back(self, link: Any, key: Optional[str]) -> None:
        """After a control was set whose reading is one of the stream's own: what the box says now."""
        for r in self.spec["reads"]:
            if key == "stream_" + r["key"] and not await self._read(link, r, time.monotonic() + wire.READ_AGAIN):
                raise LinkError(wire.SILENT_AFTER)

    async def _read(self, link: Any, r: Dict[str, Any], until: Optional[float] = None) -> bool:
        """One read into the readings; with until, asked again while the box says nothing. False: no answer."""
        raw = await (link.send(r["cmd"]) if until is None else link.read_until(r["cmd"], until))
        v = pick_of(r, raw)
        if v is not None:
            self.box.state["stream_" + r["key"]] = v
        return bool(raw.strip())

    def track(self) -> None:
        """Live for: Home Assistant's own clock from the first Live read (the unit keeps no time for a push). And since when
        the push has been starting."""
        now = live_state(self.box.state)
        if now != STARTING:
            self.starting_since = None
        elif self.starting_since is None:
            self.starting_since = time.monotonic()
        if now == LIVE:
            if self.live_since is None:
                self.live_since = time.time()
        else:
            self.live_since = None

    def live_for(self) -> Optional[int]:
        """Whole minutes since the push went live, or None when not live."""
        if self.live_since is None:
            return None
        return int((time.time() - self.live_since) // 60)

    async def _set(self, link: Any, cmd: str, secret: bool = False) -> None:
        """One set on the box's link. A secret one (the push address with its key) is kept out of the box's health
        record and every log: what is recorded is only that the push address was set."""
        async with link.lock:
            if secret:
                raw = await link.once_more(lambda: link._send_raw(cmd))
                shown = "STMR SETMAINRTMPURL_[<push address and stream key>]"
                lines = self.box.clean_reply(raw, cmd)
                if not lines or self.box.refuse.first(lines) is not None:
                    link.health.refusal(shown, "")
                    raise StreamError("The box did not take the push address")
                link.health.reply(shown, "taken")
                return
            raw = await link.once_more(lambda: link._send(cmd))
            lines = self.box.clean_reply(raw, cmd)
            if lines and self.box.refuse.first(lines) is not None:
                link.health.refusal(cmd, raw)
                raise StreamError("The box refused: %s" % cmd)

    def _codec_read(self) -> Dict[str, Any]:
        return next(r for r in self.spec["reads"] if r["key"] == "codec")

    async def go_live(self, link: Any, options: Dict[str, Any]) -> None:
        """Push address + key, H.264 on the main stream if it is not (H.265 is put back at End), the main stream Start,
        the push On, then read the push back. The codec is read fresh first: the poll reads it only every few polls."""
        target = push_target(self.spec, options)
        if target is None:
            raise StreamError("Choose the platform and enter the stream key in Configure first")
        cmds = [(fmt(self.spec, "rtmp_target", target), True)]
        await self._read(link, self._codec_read(), time.monotonic() + wire.READ_AGAIN)
        was = self.box.state.get("stream_codec")
        if was != H264:
            cmds.append((fmt(self.spec, "codec", {"x": H264}), False))
        cmds += [(fmt(self.spec, "main_stream", {"x": 1}), False), (fmt(self.spec, "rtmp", {"on": True}), False)]
        for cmd, secret in cmds:
            await self._set(link, cmd, secret)
            if cmd.startswith("STMR SETMAINENCODERTYPE") and was == H265 and self.codec_back is None:
                self.codec_back = H265
            await asyncio.sleep(SETTLE)
        self._push_unread()
        await self.reread(link, codec=True)

    def _push_unread(self) -> None:
        """The push was just turned on or off: what it read before is no longer so. Unknown until the box says."""
        self.box.state.pop("rtmp", None)
        self.box.state.pop("rtmp_status", None)

    async def end(self, link: Any) -> None:
        """End: the push Off (the stream itself keeps running on the network), then the
        user's H.265 back if Go live had switched it to H.264."""
        await self._set(link, fmt(self.spec, "rtmp", {"on": False}))
        self._push_unread()
        await asyncio.sleep(SETTLE)
        if self.codec_back is not None:
            await link.read_keys(["rtmp", "rtmp_status"])
            await self._set(link, fmt(self.spec, "codec", {"x": self.codec_back}))
            self.codec_back = None
            await asyncio.sleep(SETTLE)
        await self.reread(link, codec=True)

    async def set_quality(self, link: Any, name: str) -> None:
        """A preset's six sets. While the push is on, an H.265 preset goes out as H.264 (the push stays H.264) and its
        H.265 is put back at End."""
        p = next((p for p in self.spec["presets"] if p["name"] == name), None)
        if p is None:
            raise StreamError("%s is set by hand on the device page (Configuration), not here" % name)
        want = dict(p["set"])
        if self.box.state.get("rtmp") is None:
            await link.read_keys(["rtmp"])
        pushing = bool(self.box.state.get("rtmp"))
        back = None
        if pushing and want.get("codec") == H265:
            want["codec"], back = H264, H265
        cmds = [fmt(self.spec, op, {"x": x}) for op, x in want.items()]
        if pushing:
            self.codec_back = back
        for cmd in cmds:
            await self._set(link, cmd)
            await asyncio.sleep(SETTLE)
        self.polls = 0
        await self.reread(link, everything=True)

    async def reread(self, link: Any, everything: bool = False, codec: bool = False) -> None:
        """What a change has moved, read back: asked again while the box restarts its encoder (link.READ_AGAIN for all of
        it, link.CODEC_AGAIN after Go live and End). A box that stays silent is said so, and what was last read is not taken for its answer."""
        until = time.monotonic() + (wire.CODEC_AGAIN if codec else wire.READ_AGAIN)
        answered = await link.read_keys(["rtmp", "rtmp_status"] + (["bitrate", "fps", "gop"] if everything else []), until)
        for r in self.spec["reads"]:
            if (everything and not r.get("seldom")) or r["key"] == "main_stream" or (codec and r["key"] == "codec"):
                answered = await self._read(link, r, until) and answered
        self.track()
        if not answered:
            raise StreamError(wire.SILENT_AFTER)


class WebPreview:
    """The unit's own web preview: POST {"cmdhead": "get image freeze status"} to
    /api/app-bin.cgi?command; its answer's "url" is the picture, a plain GET. The url is kept a while and asked again
    only when a GET fails. A web login, when Configure has one, is sent only if the read answers no url without it.
    Only reads: the freeze is never set."""

    URL_KEEP = 30.0
    TIMEOUT = 4.0

    def __init__(self, session: Any, host: str, spec: Dict[str, Any], login: Optional[tuple] = None, link: Any = None):
        self.link = link
        self.session, self.host, self.pv, self.login = session, host, spec["preview"], login
        self.url: Optional[str] = None
        self.url_at = 0.0
        self.why: Optional[str] = None

    def _base(self) -> str:
        port = self.pv.get("port", 80)
        return "http://%s%s" % (self.host, "" if port == 80 else ":%d" % port)

    async def _ask(self, body: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        async with self.session.post(self._base() + self.pv["path"], data=json.dumps(body),
                                     headers={"Content-Type": "application/json"}, timeout=self.TIMEOUT) as r:
            if r.status != 200:
                return None
            try:
                return json.loads(await r.text())
            except ValueError:
                return None

    async def _find_url(self) -> Optional[str]:
        j = await self._ask(dict(self.pv["ask"]))
        u = (j or {}).get(self.pv["url"])
        if not u and self.login:
            await self._ask(dict(self.pv["login"], user=self.login[0], password=self.login[1]))
            j = await self._ask(dict(self.pv["ask"]))
            u = (j or {}).get(self.pv["url"])
        if not u:
            self.why = "No picture: the box gave no preview address" + ("" if self.login else " (its web login may be needed in Configure)")
            return None
        u = str(u)
        return u if re.match(r"^https?://", u) else self._base() + ("" if u.startswith("/") else "/") + u

    async def picture(self) -> Optional[bytes]:
        try:
            if self.link is not None and not self.link.proven:
                try:
                    async with self.link.lock:
                        await self.link.prove()
                except LinkError as err:
                    self.url = None
                    self.why = "No picture: %s" % err
                    return None
            if self.url is None or time.monotonic() - self.url_at > self.URL_KEEP:
                self.url, self.url_at = await self._find_url(), time.monotonic()
            if self.url is None:
                return None
            async with self.session.get(self.url, params={"t": str(int(time.time() * 1000))}, timeout=self.TIMEOUT) as r:
                data = await r.read() if r.status == 200 else b""
            if data[:2] != b"\xff\xd8":
                self.url = None
                self.why = "No picture: the preview address gave no picture"
                return None
            self.why = None
            return data
        except (asyncio.TimeoutError, OSError, Exception) as err:
            self.url = None
            if self.link is not None:
                self.link.doubt()
            self.why = "No picture: offline" if isinstance(err, (asyncio.TimeoutError, OSError)) else "No picture"
            _LOGGER.debug("%s: preview: %s", self.host, type(err).__name__)
            return None
