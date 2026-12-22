"""How a box looks in Home Assistant: the dealer's words and groups (Sources, Displays, Walls, Presets, Settings).

No Home Assistant import: the entities (entity.py) and the card's layout (websocket) both read it.

A controller (one that reads its encoders and decoders with GET STATUS) only shows the boxes it lists: a decoder's
controls, its zone and its screen reading are made for the decoders in its list, each encoder in it is a Source with its
state (Live / No signal / Offline), and one that drops out of the list reads unavailable, never On.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Tuple

BREAKAWAY_OPS = frozenset(("route_signal", "route_av", "route_rs232", "route_usb"))
PRESET_OPS = ("preset", "matrix_preset")
SOURCE_LIVE, SOURCE_NO_SIGNAL, SOURCE_OFFLINE = "Live", "No signal", "Offline"
SOURCE_STATES = [SOURCE_LIVE, SOURCE_NO_SIGNAL, SOURCE_OFFLINE]


def is_controller(profile: Dict[str, Any]) -> bool:
    """A controller of encoders and decoders: its GET STATUS lists them (not a box reached through one)."""
    return not profile["wire"].get("box") and any(q.get("kind") == "ctl" and q.get("ctl") == "routes" for q in profile["qs"])


def endpoint_of(profile: Dict[str, Any], ctl: Dict[str, Any]) -> Optional[Tuple[str, int]]:
    """('dec', n) for a controller's control of decoder n, ('enc', n) for its Source n; None for the box's own."""
    if ctl.get("ctlrow"):
        return ctl["ctlrow"][0], ctl["ctlrow"][1]
    if not is_controller(profile):
        return None
    out = (ctl.get("fixed") or {}).get("out")
    if isinstance(out, int) and out >= 1:
        return "dec", out
    return None


def listed(box: Any) -> Optional[Set[Tuple[str, int]]]:
    """The encoders and decoders the controller lists now; None before its first read (or for any other box)."""
    seen = getattr(box, "ctl_seen", None)
    if not is_controller(box.p) or seen is None:
        return None
    return {("enc", int(n)) for n in seen.get("enc") or {}} | {("dec", int(n)) for n in seen.get("dec") or {}}


def through_listed(box: Any) -> Optional[bool]:
    """A box reached through its controller (its own entry, a decoder or encoder number): is that number in the
    controller's list now? None before the first read, or for any other box. One that is not reads unavailable, as the
    controller's own entities for it do (its Online / Screen connected readings stay, reading off)."""
    seen = getattr(box, "ctl_seen", None)
    boxn = getattr(box, "boxn", None)
    if seen is None or not box.p["wire"].get("box") or not boxn or not str(boxn).isdigit() or int(boxn) < 1:
        return None
    side = next((q["ctl"].split(".")[0] for q in box.p["qs"] if q.get("kind") == "ctl" and "." in str(q.get("ctl"))), None)
    if side not in ("enc", "dec"):
        return None
    return int(boxn) in (seen.get(side) or {})


def listed_encoders(box: Any) -> Optional[Set[int]]:
    """The encoder numbers the controller lists now, for a controller or a box reached through one (both read the
    controller's GET STATUS); None before the first read, or for any other box."""
    seen = getattr(box, "ctl_seen", None)
    if seen is None or not (is_controller(box.p) or box.p["wire"].get("box")):
        return None
    return {int(n) for n in seen.get("enc") or {}}


def decoder_number(box: Any, ctl: Dict[str, Any]) -> Optional[int]:
    """The decoder a "Picture from" control routes: the controller's decoder n, or the number a decoder's own entry is
    reached by. None for every decoder at once, or for any other control."""
    end = endpoint_of(box.p, ctl)
    if end is not None:
        return end[1] if end[0] == "dec" else None
    boxn = getattr(box, "boxn", None)
    if is_controller(box.p) or not box.p["wire"].get("box") or not str(boxn or "").isdigit():
        return None
    return int(boxn)


def other_generation(box: Any, enc: int, dec: Optional[int]) -> Optional[Tuple[int, int]]:
    """(encoder's, decoder's) hardware generation when they differ: JPEG 2000 boxes come as Gen 1 and Gen 2 and their
    controller refuses to show one on the other ("hardware do not match"). None when they match or it is not said."""
    if dec is None or controller_of(box.p["model"]) != "AVO-IPCTL-JP2K":
        return None
    seen = getattr(box, "ctl_seen", None) or {}
    e = ((seen.get("enc") or {}).get(int(enc)) or {}).get("gen")
    d = ((seen.get("dec") or {}).get(int(dec)) or {}).get("gen")
    return (e, d) if e and d and e != d else None


def encoders_for(box: Any, ctl: Dict[str, Any]) -> Optional[Set[int]]:
    """The listed encoders this control's decoder can show (listed_encoders, less those of the other generation)."""
    now = listed_encoders(box)
    if now is None:
        return None
    dec = decoder_number(box, ctl)
    return {n for n in now if other_generation(box, n, dec) is None}


CONTROLLER_FORMAT = {"AVO-IPCTL-265HD": "H.265 1080p", "AVO-IPCTL-265": "H.265 4K", "AVO-IPCTL-JP2K": "JPEG 2000", "AVO-IPCTL-SDV": "SDVoE"}
FORMAT_ORDER = ["H.265 1080p", "H.265 4K", "JPEG 2000", "SDVoE"]
_FAMILY = [(re.compile(r"^AVO-IP(CTL-)?265HDK?(-|$)"), "AVO-IPCTL-265HD"),
           (re.compile(r"^AVO-IP(CTL-265$|265(-4K|MR-4K|WP-ENC)$)"), "AVO-IPCTL-265"),
           (re.compile(r"^AVO-IP(CTL-)?JP2K"), "AVO-IPCTL-JP2K"),
           (re.compile(r"^AVO-(IP(CTL-)?SDV|SDVLITE-)"), "AVO-IPCTL-SDV")]


def controller_of(model: str) -> Optional[str]:
    """The controller model an AV-over-IP box is on (a controller: itself); None for any other box."""
    m = str(model or "").upper()
    return next((c for rx, c in _FAMILY if rx.match(m)), None)


def video_format(model: str) -> Optional[str]:
    """'H.265 1080p' / 'H.265 4K' / 'JPEG 2000' / 'SDVoE' for an AV-over-IP box, by its model; None for any other box."""
    c = controller_of(model)
    return CONTROLLER_FORMAT.get(c) if c else None


def shown(box: Any, ctl: Dict[str, Any], now: Optional[Set[Tuple[str, int]]] = None) -> bool:
    """Is this control of an endpoint the controller lists? (Always, for a box's own controls.)"""
    end = endpoint_of(box.p, ctl)
    if end is None:
        return True
    now = listed(box) if now is None else now
    return now is not None and end in now


def label(profile: Dict[str, Any], ctl: Dict[str, Any]) -> str:
    """The entity's name. A controller's decoder picks its picture with ONE select, 'Decoder N Picture from'; the
    picture-only switch (a breakaway) says so; the write-only every-decoder select says what it does."""
    lab = ctl["label"]
    if not is_controller(profile):
        return lab
    op, out = ctl.get("op"), (ctl.get("fixed") or {}).get("out")
    if op == "route" and out == 0:
        return "All decoders: picture from"
    if op == "route":
        return re.sub(r"\s+Encoder$", " Picture from", lab)
    if op in BREAKAWAY_OPS and lab.endswith(" Picture from"):
        return lab[: -len(" Picture from")] + " Picture only from"
    return lab


def write_only_all(ctl: Dict[str, Any]) -> bool:
    """'All outputs' / 'All decoders': sends to every output at once and reads nothing back."""
    return ctl.get("op") == "route" and (ctl.get("fixed") or {}).get("out") == 0 and not ctl.get("key")


def extra_ctls(box: Any) -> List[Dict[str, Any]]:
    """A controller's readings per listed box, from its GET STATUS rows: each encoder's state (a Source), each
    decoder's screen (connected or not). They are made only for the boxes it lists."""
    now = listed(box)
    if now is None:
        return []
    out: List[Dict[str, Any]] = []
    for role, n in sorted(now):
        if role == "enc":
            out.append({"name": "source_in%d" % n, "label": "Encoder %d" % n, "kind": "text", "ctlrow": ["enc", n, "state"]})
        else:
            out.append({"name": "screen_out%d" % n, "label": "Decoder %d Screen connected" % n, "kind": "led", "ctlrow": ["dec", n, "hdmi"]})
    return out


PAGE_PARTS = (("audio", "_audio_out%d"), ("usb", "_usb_out%d"))


def parts_of(box: Any, src: Dict[str, Any]) -> List[str]:
    """The signals a controller's decoder can take from another encoder on their own (kanexpro.route signals): its
    Sound from and USB from part-routes, where the controller has them. Only a controller's own decoder (the box's own
    breakaway); they read nothing back, so the page says what it last sent, not what the box plays."""
    end = endpoint_of(box.p, src)
    if not end or end[0] != "dec":
        return []
    n = int(end[1])
    names = {c["name"] for c in box.ctls() if c.get("op") in BREAKAWAY_OPS}
    return [sig for sig, tail in PAGE_PARTS if any(x.endswith(tail % n) for x in names)]


def row_value(box: Any, ctl: Dict[str, Any]) -> Any:
    role, n, f = ctl["ctlrow"]
    row = ((getattr(box, "ctl_seen", None) or {}).get(role) or {}).get(n)
    if row is None:
        return None
    if f == "state":
        if not row.get("online"):
            return SOURCE_OFFLINE
        return SOURCE_LIVE if row.get("signal") else SOURCE_NO_SIGNAL
    return row.get(f)


def box_count(box: Any) -> Optional[int]:
    seen = getattr(box, "ctl_seen", None)
    if not seen:
        return None
    return len(seen.get("enc") or {}) + len(seen.get("dec") or {})


def _num(s: str) -> int:
    m = re.search(r"(\d+)\D*$", s or "")
    return int(m.group(1)) if m else 0


GROUP_OF = {"controller": "video", "avoip": "video", "matrix": "switchers", "switcher": "switchers", "audio": "audio",
            "panel": "control", "box": "control"}


def kind_of(profile: Dict[str, Any]) -> str:
    m = profile["model"].upper()
    if is_controller(profile):
        return "controller"
    if m.startswith(("AUD", "DSP", "AMP")):
        return "audio"
    if m.startswith(("MMX", "HDMX", "MX")):
        return "matrix"
    if m.startswith(("SW", "COL")):
        return "switcher"
    if m.startswith("AVO"):
        return "avoip"
    if m.startswith("CR"):
        return "panel"
    return "box"


def layout(box: Any, zones: List[Tuple[Dict[str, Any], Dict[str, Any]]]) -> Dict[str, Any]:
    """What the card shows for one box, by control name. zones = media_player.zones_for (already only listed ones)."""
    p = box.p
    by = {c["name"]: c for c in box.ctls()}
    now = listed(box)
    ok = lambda c: c is not None and shown(box, c, now)
    out: Dict[str, Any] = {"kind": kind_of(p), "group": GROUP_OF[kind_of(p)], "model": p["model"], "displays": [], "sources": [], "presets": [], "walls": [], "box": {}}
    names = lambda ref: ref if isinstance(ref, str) else None

    for z, parts in zones:
        d: Dict[str, Any] = {"name": z.get("label") or p["model"], "zone": z["name"]}
        src = parts.get("source")
        if src:
            d["source"] = src["name"]
        for k in ("volume", "mute"):
            if parts.get(k) and "pair" not in parts[k]:
                d[k] = parts[k]["name"]
        pw = names(z.get("power"))
        if pw and pw in by and by[pw]["kind"] == "toggle":
            d["power"] = pw
        tv = parts.get("tv")
        if tv and "pair" in tv:
            d["tv_on"], d["tv_off"] = tv["pair"][0]["name"], tv["pair"][1]["name"]
        elif tv and tv.get("kind") == "toggle":
            d["tv"] = tv["name"]
        if src:
            pa = parts_of(box, src)
            if pa:
                d["parts"] = pa
            scr = "screen_out%d" % ((src.get("fixed") or {}).get("out") or 0)
            if now is not None and ("dec", _num(scr)) in now:
                d["screen"] = scr
                d["n"] = _num(scr)
        out["displays"].append(d)

    if now is not None:
        out["sources"] = [{"name": "Encoder %d" % n, "state": "source_in%d" % n} for r, n in sorted(now) if r == "enc"]
    else:
        sig = [c for c in box.ctls() if c["kind"] == "led" and c["name"].startswith("signal_in")]
        if sig:
            out["sources"] = [{"name": re.sub(r"\s+Signal$", "", c["label"]), "state": c["name"]} for c in sig]
        elif out["displays"] and out["displays"][0].get("source"):
            ch = by[out["displays"][0]["source"]].get("choices") or []
            out["sources"] = [{"name": c} for c in ch if str(c).strip().lower() not in ("nothing", "off", "none")]

    for c in box.ctls():
        if not ok(c):
            continue
        op = c.get("op")
        if op in PRESET_OPS and c["kind"] == "trigger":
            out["presets"].append({"name": "Preset %d" % _num(c["name"]), "button": c["name"]})
        elif op == "wall_preset":
            if (getattr(box, "walls", None) or {}).get(int((c.get("fixed") or {}).get("x") or 0)) is not True:
                continue
            out["walls"].append({"name": re.sub(r"\s+Wall preset$", "", c["label"]), "control": c["name"], "kind": c["kind"]})
        elif op == "route" and write_only_all(c):
            out["box"]["all"] = c["name"]
        elif op == "power" and c["kind"] == "trigger":
            out["box"]["on" if (c.get("fixed") or {}).get("on") else "standby"] = c["name"]
        elif op in ("volume", "mute") and not (c.get("fixed") or {}) and c["kind"] in ("knob", "toggle"):
            out["box"][op] = c["name"]
        elif op in ("layout", "multiview") and c["kind"] == "combo":
            out["box"].setdefault("layouts", []).append(c["name"])
    if any(c["name"] == "boxes" for c in box.ctls()):
        out["box"]["count"] = "boxes"
    return out
