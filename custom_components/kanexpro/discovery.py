"""Which KanexPro model a box on the network is, read-only, before Home Assistant shows a card for it.

The maker prefix a DHCP request carries (6C:DF:FB) is on other brands' boxes too, so a prefix or an announced name only
starts the look; the card shows only when the box answers as one of our models. The look is the same one the KanexPro
app makes when a box is plugged in: which ports open, what the box says by itself when a port opens, its web page's
title (no login), its announced name, and its answer to the read-only identity questions ("r ..." / "get ..." reads,
"cr status", "ID?"). It never logs in, never sends to 21, 22, 24 or 25, and never sends a setting.

fingerprints.dat holds the fingerprints, the ports and questions, and which models a controller drives.

Plain Python with no Home Assistant import, so it runs anywhere.
"""
from __future__ import annotations

import asyncio
import base64
import ipaddress
import json
import os
import re
import time
from typing import Any, Dict, List, Optional


HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "fingerprints.dat")
_DATA: Optional[Dict[str, Any]] = None


def data() -> Dict[str, Any]:
    """The fingerprints, the ports and questions of the look, and each controller's models (read once)."""
    global _DATA
    if _DATA is None:
        with open(DATA_FILE, encoding="ascii") as fh:
            _DATA = json.loads(base64.b64decode(fh.read().strip()).decode("utf-8"))
    return _DATA


def oui(mac: str) -> str:
    """The maker prefix: 6 hex digits. KanexPro's own block 8C:1F:64:3B:F reads as 6cdffb (the same line's boxes)."""
    h = re.sub(r"[^0-9a-f]", "", (mac or "").lower())
    return "6cdffb" if h.startswith("8c1f643bf") else h[:6]


def mac_of(text: str) -> str:
    """A whole MAC in an announced name (a decoder's name ends in it), as aa:bb:cc:dd:ee:ff; '' when there is none."""
    t = (text or "").lower()
    m = re.search(r"(6cdffb[0-9a-f]{6})(?![0-9a-f])", t) or re.search(r"(?<![0-9a-f])(6c:df:fb(?::[0-9a-f]{2}){3})(?![0-9a-f:])", t)
    if not m:
        return ""
    h = m.group(1).replace(":", "")
    return ":".join(h[i:i + 2] for i in range(0, 12, 2))


def norm_mac(mac: str) -> str:
    h = re.sub(r"[^0-9a-f]", "", (mac or "").lower())
    return ":".join(h[i:i + 2] for i in range(0, 12, 2)) if len(h) == 12 else ""


GAP = 0.25
_TURNS: Dict[Any, Dict[str, Any]] = {}


class _turn:
    def __init__(self, host: str) -> None:
        self.key = (id(asyncio.get_running_loop()), host)
        self.t = _TURNS.setdefault(self.key, {"lock": asyncio.Lock(), "users": 0, "closed": 0.0})
        self.took = False

    async def __aenter__(self) -> "_turn":
        self.t["users"] += 1
        try:
            await self.t["lock"].acquire()
        except BaseException:
            self.t["users"] -= 1
            raise
        try:
            rest = self.t["closed"] + GAP - time.monotonic()
            if rest > 0:
                await asyncio.sleep(rest)
        except BaseException:
            await self.__aexit__()
            raise
        return self

    async def __aexit__(self, *a: Any) -> None:
        if self.took:
            self.t["closed"] = time.monotonic()
        self.t["users"] -= 1
        self.t["lock"].release()
        if not self.t["users"]:
            for k in [k for k, t in _TURNS.items() if not t["users"] and time.monotonic() - t["closed"] > GAP]:
                _TURNS.pop(k, None)


async def _conn(host: str, port: int, timeout: float):
    return await asyncio.wait_for(asyncio.open_connection(host, port), timeout)


async def _close(w) -> None:
    try:
        w.close()
        await asyncio.wait_for(w.wait_closed(), 1)
    except Exception:
        pass


async def _try(host: str, port: int, timeout: float = 0.8) -> str:
    """'open', 'timeout' (nothing answered) or 'refused' (an answer: worth one more try)."""
    async with _turn(host) as turn:
        try:
            _, w = await _conn(host, port, timeout)
        except asyncio.TimeoutError:
            return "timeout"
        except OSError:
            return "refused"
        turn.took = True
        await _close(w)
        return "open"


def _clean(b: bytes) -> str:
    """Text from raw bytes: telnet negotiation removed, control characters squeezed."""
    out, i = bytearray(), 0
    while i < len(b):
        if b[i] == 255 and i + 1 < len(b):
            i += 3 if b[i + 1] in (251, 252, 253, 254) else 2
            continue
        out.append(b[i])
        i += 1
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]+", " ", out.decode("latin-1")).strip()


async def _read(r: asyncio.StreamReader, total: float, quiet: float = 0.5) -> bytes:
    buf, end, last = b"", time.monotonic() + total, time.monotonic()
    while time.monotonic() < end:
        try:
            c = await asyncio.wait_for(r.read(4096), 0.15)
        except asyncio.TimeoutError:
            if buf and time.monotonic() - last > quiet:
                break
            continue
        if not c:
            break
        buf, last = buf + c, time.monotonic()
    return buf


GREET_WAIT = 3.0


async def greeting(host: str, port: int) -> str:
    """What the box says on its own when a connection opens; nothing is sent."""
    async with _turn(host) as turn:
        return await _greeting(host, port, turn)


async def _greeting(host: str, port: int, turn: _turn) -> str:
    try:
        r, w = await _conn(host, port, 1.5)
    except (OSError, asyncio.TimeoutError) as e:
        return "<%s>" % type(e).__name__
    turn.took = True
    try:
        return _clean(await _read(r, GREET_WAIT))[:160]
    finally:
        await _close(w)


def may_ask(cmd: str, port: int, quiet: List[int], reads: Any = ()) -> bool:
    """Only a read is ever sent: "r ..." / "get ...", "cr status", "ID?" and the identity questions in fingerprints.dat
    (reads: each a read the KanexPro app asks a box it does not know yet); never on a quiet port."""
    return bool(re.match(r"(?i)^(r|get)\s", cmd) or cmd in ("cr status", "ID?") or cmd in (reads or ())) and port not in quiet


async def ask(host: str, port: int, cmd: str, end: str, quiet: List[int], greets: bool = False, reads: Any = (),
              cap: int = 200) -> str:
    """One read-only identity question; the reply's text. greets: this port greeted the look (wait for that first).
    cap: how much of the reply is kept (a standby status list is read whole: STANDBY_CAP)."""
    if not may_ask(cmd, port, quiet, reads):
        return ""
    out = await _ask1(host, port, cmd, end, greets=greets, cap=cap)
    if out in ("<ConnectionResetError>", "<ConnectionRefusedError>", "<BrokenPipeError>"):
        await asyncio.sleep(0.6)
        out = await _ask1(host, port, cmd, end, greets=greets, cap=cap)
    if end.startswith("!") and re.fullmatch(r"E\d{2}", out.strip()):
        await asyncio.sleep(0.3)
        out = await _ask1(host, port, cmd, end, flush=True, greets=greets, cap=cap)
    return out


def _reply(raw: bytes, cmd: str, cap: int = 200) -> str:
    """The reply's text from where the box echoes the question: a greeting that came late is not the answer (it pushed
    a controller's status past the cut and the controller was not found, 12-03)."""
    text = _clean(raw)
    i = text.find(cmd)
    return (text[i:] if i > 0 else text)[:cap]


async def _ask1(host: str, port: int, cmd: str, end: str, flush: bool = False, greets: bool = False, cap: int = 200) -> str:
    async with _turn(host) as turn:
        return await _ask0(host, port, cmd, end, flush, greets, cap, turn)


async def _ask0(host: str, port: int, cmd: str, end: str, flush: bool, greets: bool, cap: int, turn: _turn) -> str:
    try:
        r, w = await _conn(host, port, 1.5)
    except (OSError, asyncio.TimeoutError) as e:
        return "<%s>" % type(e).__name__
    turn.took = True
    try:
        await _read(r, GREET_WAIT if greets else 1.0, 0.4)
        if flush:
            w.write(b"!")
            await w.drain()
            await _read(r, 2.0, 0.6)
        w.write((cmd + end).encode())
        await w.drain()
        out = _reply(await _read(r, 4.0, 1.2), cmd, cap)
        if "\r" not in end and "\n" not in end:
            w.write(b"\r\n")
            await w.drain()
            await _read(r, 1.5, 0.4)
        return out
    except OSError as e:
        return "<%s>" % type(e).__name__
    finally:
        await _close(w)


async def web(host: str) -> Dict[str, str]:
    """The web page's title and server header (GET /, no login)."""
    async with _turn(host) as turn:
        return await _web(host, turn)


async def _web(host: str, turn: _turn) -> Dict[str, str]:
    out: Dict[str, str] = {}
    try:
        r, w = await _conn(host, 80, 3)
    except (OSError, asyncio.TimeoutError):
        return out
    turn.took = True
    try:
        w.write(("GET / HTTP/1.0\r\nHost: %s\r\nUser-Agent: KanexPro-HomeAssistant\r\n\r\n" % host).encode())
        await w.drain()
        raw = await _read(r, 3.0, 0.8)
    except OSError:
        return out
    finally:
        await _close(w)
    head, _, body = raw.partition(b"\r\n\r\n")
    text = body[:20000].decode("utf-8", "replace")
    m = re.search(r"(?is)<title>(.*?)</title>", text)
    out["title"] = re.sub(r"\s+", " ", m.group(1)).strip()[:80] if m else ""
    sm = re.search(rb"(?im)^server:\s*(.*)$", head)
    out["server"] = sm.group(1).decode("latin-1").strip()[:60] if sm else ""
    return out


POWER_OFF = re.compile(r"(?i)power (is )?off")
_OFF_LINE = re.compile(r"(?i)^power (?:is )?off$")
_NO_ANSWER = re.compile(r"^(?:E\d{2})?$")
STANDBY_CAP = 4000


def _lines(reply: str) -> List[str]:
    return [x.strip() for x in str(reply or "").split("\n") if x.strip()]


def asleep(reply: str) -> bool:
    """The reply is the box's power state and nothing else ("Power is Off", "power off" once or more): a box in standby
    answers every question so, which says it is off, not that it is another model ."""
    ls = _lines(reply)
    return bool(ls) and all(_OFF_LINE.match(x) for x in ls)


def standby_said(reply: str, rx: str) -> bool:
    """A standby question's reply (lines trimmed, blank lines dropped) fits the model's standby answer ."""
    if not reply or reply.startswith("<"):
        return False
    try:
        return bool(re.search(rx, "\n".join(_lines(reply))))
    except re.error:
        return False


def ident_key(i: Dict[str, Any]) -> str:
    return "%s|%s|%s" % (i["port"], i["cmd"], json.dumps(i.get("end") or "")[1:-1])


FIRST = [23, 8000, 80, 8005, 6971, 5002]
SHORT = 0.3


async def _knock(host: str, ports: List[int], wait: float) -> Dict[int, str]:
    """Each port's outcome, one connect at a time. A box that drops knocks costs a wait a port, so after two silent ports each further
    one gets a short wait, and one with nothing open on FIRST is not tried further."""
    got: Dict[int, str] = {}
    silent = 0
    first = [p for p in FIRST if p in ports]
    for p in first + [p for p in ports if p not in first]:
        if p not in first and silent >= 2 and "open" not in got.values():
            break
        got[p] = await _try(host, p, SHORT if silent >= 2 and wait < 1 else wait)
        silent += got[p] == "timeout"
    return got


def _is_power(i: Dict[str, Any]) -> bool:
    return bool(re.match(r"(?i)^(r|get)\s+power\b", str(i.get("cmd") or "")))


def _rank(i: Dict[str, Any], obs: Dict[str, Any], fps: List[Dict[str, Any]]) -> int:
    """When this question goes: the power read, then the questions of models that greet as this box did, then those nothing seen says
    anything about, then the rest. None is dropped (the KanexPro app has the same rule)."""
    if _is_power(i):
        return 0
    k, best = ident_key(i), 3
    for f in fps:
        if not any(q and ident_key(q) == k for q in (f.get("ident"), f.get("rid"))):
            continue
        if obs.get("oui") and f.get("oui") and f["oui"] != obs["oui"]:
            continue
        g = f.get("greet")
        said = re.sub(r"\s+", " ", (obs.get("greet") or {}).get(str(g["port"]), "")) if g else ""
        if not said or said.startswith("<"):
            best = min(best, 2)
        elif re.search(g["re"], said):
            best = 1
    return 1 if i.get("needs") else best


STMR_NEEDS = {"ports": [554], "server": "nginx"}


def _needs_met(i: Dict[str, Any], obs: Dict[str, Any]) -> bool:
    """A question of one model only (the fingerprint's needs) goes to a box whose open ports and web page are that model's."""
    n = i.get("needs") or (STMR_NEEDS if str(i.get("cmd") or "").strip().upper().startswith("STMR") else None)
    return not n or (set(n.get("ports") or []) <= set(obs["ports"])
                     and str((obs.get("web") or {}).get("server") or "").lower().startswith(n.get("server") or ""))


def _named(obs: Dict[str, Any], key: str, fps: List[Dict[str, Any]]) -> bool:
    """This answer is one model's own and the look is sure of it: nothing more to ask."""
    m = match(obs, fps)
    if not m["sure"]:
        return False
    f = next(x for x in fps if x["sku"] == m["sku"])
    said = obs["ident"].get(key) or ""
    rid, idf = f.get("rid"), f.get("ident")
    return bool(said and ((rid and ident_key(rid) == key and hit(said, rid.get("want") or [])) or (idf and ident_key(idf) == key and idf["want"] in said)))


async def _back(host: str, port: int) -> bool:
    """It took no connection: is it there a moment later? (a COL-HUD-21 let two connects time out and then came back)"""
    for wait in (1.0, 3.0):
        await asyncio.sleep(wait)
        if await _try(host, port) == "open":
            return True
    return False


async def probe(host: str, mac: str = "", name: str = "", d: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Everything a look needs of this box, read-only. What it shows without being asked comes first; once an answer names it for sure
    nothing more is asked, and one that stops answering is left alone ."""
    d = d or data()
    ports_all: List[int] = d["ports"]
    first = await _knock(host, ports_all, 0.8)
    if all(v == "timeout" for v in first.values()):
        await asyncio.sleep(1)
        first = await _knock(host, ports_all, 1.5)
    got = {p for p in first if first[p] == "open"}
    worth = {p for f in d["fps"] if got & set(f.get("ports") or []) for p in f["ports"]}
    for p in [p for p in first if first[p] == "timeout" and p in worth]:
        first[p] = await _try(host, p, 1.5)
    ports = [p for p in first if first[p] == "open"]
    refused = [p for p in first if first[p] == "refused"]
    if refused:
        await asyncio.sleep(0.25)
    for p in refused:
        if await _try(host, p) == "open":
            ports.append(p)
    ports.sort()
    obs: Dict[str, Any] = {"ip": host, "oui": oui(mac), "ports": ports, "name": name or "", "greet": {}, "ident": {}}
    for p in d["greet"]:
        if p in ports:
            obs["greet"][str(p)] = await greeting(host, p)
    if 80 in ports:
        obs["web"] = await web(host)
    asked: Dict[str, str] = obs["ident"]
    standby = set()
    heard, mute = set(), {}
    idents = sorted(d["idents"], key=lambda i: _rank(i, obs, d["fps"]))
    for i in idents:
        if i.get("port") in ports and i.get("cmd") and i["port"] not in standby and _needs_met(i, obs):
            key = ident_key(i)
            if key not in asked:
                said = obs["greet"].get(str(i["port"])) or ""
                asked[key] = await ask(host, int(i["port"]), i["cmd"], i.get("end") or "\r\n", d["quiet"],
                                       greets=bool(said) and not said.startswith("<"), reads=d.get("reads") or ())
                if POWER_OFF.search(asked[key]):
                    standby.add(i["port"])
                if _named(obs, key, d["fps"]):
                    return obs
                if asked[key].startswith("<") and not await _back(host, int(i["port"])):
                    obs["stopped"] = True
                    return obs
                kind = (i["port"], i.get("end") or "")
                if not _NO_ANSWER.match(asked[key].strip()):
                    heard.add(kind)
                mute[kind] = 0 if asked[key].strip() else mute.get(kind, 0) + 1
                if kind in heard and mute[kind] >= 2:
                    obs["stopped"] = True
                    return obs
    by_port: Dict[int, List[str]] = {}
    for i in idents:
        if ident_key(i) in asked:
            by_port.setdefault(int(i["port"]), []).append(asked[ident_key(i)])
    silent = {p for p, rs in by_port.items() if all(_NO_ANSWER.match(r.strip()) for r in rs)}
    sb: Dict[str, str] = {}
    for f in d["fps"]:
        for q in f.get("sb") or []:
            key = ident_key(q)
            if (q["port"] in standby or q["port"] in silent) and key not in sb:
                sb[key] = await ask(host, int(q["port"]), q["cmd"], q.get("end") or "\r\n", d["quiet"],
                                    reads=d.get("reads") or (), cap=STANDBY_CAP)
    if sb:
        obs["sb"] = sb
    return obs


_PROMPT_NAME = re.compile(r"(?:^|\n)[ \t]*([A-Z][A-Z0-9_-]{3,})>[ \t]*(?=\n|$)")
GENERIC_PROMPTS = {"CONTROLLER"}


def _norm(x: Any) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(x or "").upper())


def prompt_names(obs: Dict[str, Any]) -> List[str]:
    """Every name the box's own prompt gave, on any line of any reply. A console that repeats its answers to every
    client puts other clients' answers after ours, so the prompt is seldom the reply's last line."""
    out: List[str] = []
    for v in (obs.get("ident") or {}).values():
        for m in _PROMPT_NAME.finditer(str(v or "")):
            if m.group(1) not in GENERIC_PROMPTS and m.group(1) not in out:
                out.append(m.group(1))
    return out


def prompt_name(obs: Dict[str, Any]) -> str:
    return (prompt_names(obs) or [""])[0]


def ruled_out(obs: Dict[str, Any], fp: Dict[str, Any]) -> bool:
    w = _norm((fp.get("ident") or {}).get("want"))
    ts = [_norm(t) for t in prompt_names(obs)]
    return bool(ts and w and not any(t in w or w in t for t in ts))


def announced_as(obs: Dict[str, Any], fp: Dict[str, Any]) -> bool:
    """The name the box announces itself by starts with this model's own identity answer."""
    w = _norm((fp.get("ident") or {}).get("want"))
    return bool(len(w) >= 4 and _norm(str(obs.get("inst") or "").split(".")[0]).startswith(w))


def score(obs: Dict[str, Any], fp: Dict[str, Any]) -> Dict[str, Any]:
    """How well a box's look fits one fingerprint. Another maker prefix, or a prompt naming another model, rules it out."""
    s = 0
    if ruled_out(obs, fp):
        return {"sku": fp["sku"], "score": -1}
    if fp.get("oui"):
        if obs.get("oui") and obs["oui"] != fp["oui"]:
            return {"sku": fp["sku"], "score": -1}
        if obs.get("oui") == fp["oui"]:
            s += 1
    ports, want = set(obs.get("ports") or []), set(fp.get("ports") or [])
    if want and ports == want:
        s += 2
    elif want and want <= ports:
        s += 1
    elif want and len(want & ports) < max(1, len(want) // 2):
        s -= 2
    idf, said_it = fp.get("ident"), False
    rid = fp.get("rid")
    if rid:
        reply = (obs.get("ident") or {}).get(ident_key(rid), "")
        if reply and hit(reply, rid.get("want") or []):
            s, said_it = s + (IDENT_HIT if idf else RID_HIT), True
    if idf and not said_it:
        reply = (obs.get("ident") or {}).get(ident_key(idf), "")
        if reply and idf["want"] in reply:
            s, said_it = s + IDENT_HIT, True
        elif reply and not reply.startswith("<") and not asleep(reply):
            s -= 3
    g = fp.get("greet")
    if g:
        said = re.sub(r"\s+", " ", (obs.get("greet") or {}).get(str(g["port"]), ""))
        if said and re.search(g["re"], said):
            s += 3
        elif said and not said.startswith("<"):
            s -= 3
    if fp.get("title") and (obs.get("web") or {}).get("title") == fp["title"]:
        if fp["title"] == fp["sku"]:
            s, said_it = s + 6, True
        else:
            s += 2
    if fp.get("name_re") and re.search(fp["name_re"], (obs.get("name") or "").split(".")[0]):
        s += 3
    if announced_as(obs, fp):
        s += 3
    if standby_cue(obs, fp):
        s += STANDBY_HIT
    return {"sku": fp["sku"], "score": s, "need": bool(fp.get("module") and idf and not said_it)}


RID_HIT = 8
IDENT_HIT = 6
STANDBY_HIT = 4


def standby_cue(obs: Dict[str, Any], fp: Dict[str, Any]) -> bool:
    """The box said it is off, and every standby question of this model got this model's standby answer; counted only when
    what shows without asking is exactly this model's (its ports, and its page title where it has one)."""
    qs = fp.get("sb") or []
    if not qs or set(obs.get("ports") or []) != set(fp.get("ports") or []):
        return False
    if fp.get("title") and (obs.get("web") or {}).get("title") != fp["title"]:
        return False
    got = obs.get("sb") or {}
    return all(standby_said(got.get(ident_key(q), ""), q["re"]) for q in qs)


def _want_hit(c: str, w: str) -> bool:
    """One answer: "re:" a pattern, "~" contains, a trailing "*" starts with, else the whole line; any case."""
    if not w:
        return False
    c = re.sub(r"!$", "", c)
    if w.startswith("re:"):
        try:
            return bool(re.search(w[3:], c))
        except re.error:
            return False
    if w.startswith("~"):
        return len(w) > 1 and w[1:].lower() in c.lower()
    if w.endswith("*"):
        return len(w) > 1 and c.lower().startswith(w[:-1].lower())
    return c.lower() == w.lower()


def hit(reply: str, wants: List[str]) -> bool:
    """A line of the reply (or what follows its first ':' / '=') is one of the answers."""
    for line in str(reply or "").split("\n"):
        line = line.strip()
        cands = [line]
        m = re.search(r"[:=]", line)
        if m:
            cands.append(line[m.start() + 1:].strip())
        if any(_want_hit(c, w) for c in cands for w in wants):
            return True
    return False


def match(obs: Dict[str, Any], fps: List[Dict[str, Any]]) -> Dict[str, Any]:
    """{sku, sure, also}: sure when the best fit is strong (>= 6) and clear of the next by 3; nothing when nothing fits."""
    ranked = sorted((score(obs, f) for f in fps), key=lambda r: -r["score"])
    ranked = [r for r in ranked if r["score"] >= 3]
    if not ranked:
        return {"sku": "", "sure": False, "also": []}
    top = ranked[0]
    nxt = ranked[1]["score"] if len(ranked) > 1 else 0
    sure = top["score"] >= 6 and top["score"] - nxt >= 3 and not top.get("need")
    return {"sku": top["sku"], "sure": sure, "score": top["score"],
            "also": [r["sku"] for r in ranked[1:4] if r["score"] >= top["score"] - 2]}


STRONG = 6


def candidates(m: Dict[str, Any], fps: List[Dict[str, Any]], have: List[str], reachable) -> List[str]:
    """The models this box may be, of those this copy carries and can set up at the box's own address (reachable(model)).
    A fingerprint shared by a family (every JPEG 2000 encoder looks the same from outside) lists the family."""
    if not m.get("sku") or m.get("score", 0) < STRONG:
        return []
    by = {f["sku"]: f for f in fps}
    out: List[str] = []
    for s in [m["sku"]] + list(m.get("also") or []):
        for x in [s] + list((by.get(s) or {}).get("family") or []):
            if x in have and x not in out and reachable(x):
                out.append(x)
    return out


async def identify(host: str, mac: str = "", name: str = "", d: Optional[Dict[str, Any]] = None, inst: str = "") -> Dict[str, Any]:
    """The look and its match: {sku, sure, also, obs}. inst: the name the box announced itself by (zeroconf), beside
    its host name."""
    d = d or data()
    obs = await probe(host, mac, name, d)
    obs["inst"] = inst or ""
    return dict(match(obs, d["fps"]), obs=obs)


CAP = 22
SWEEP_LIMIT = 32
SWEEP_TIMEOUT = 0.5


def hosts_of(nets: List[Any], own: Any = (), cap: int = CAP) -> List[str]:
    """The addresses to look at: each (address, prefix) network of Home Assistant's, a /cap at most around the address;
    never a public, loopback or link-local one; never an address in own."""
    out: List[str] = []
    seen = set(own or ())
    for addr, prefix in nets:
        try:
            ip = ipaddress.IPv4Address(addr)
        except ValueError:
            continue
        if not ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_unspecified:
            continue
        net = ipaddress.IPv4Network("%s/%d" % (addr, max(int(prefix), cap)), strict=False)
        for h in net.hosts():
            t = str(h)
            if t not in seen:
                seen.add(t)
                out.append(t)
    return out


async def sweep(hosts: List[str], ports: List[int], limit: int = SWEEP_LIMIT, timeout: float = SWEEP_TIMEOUT,
                every_port: bool = False) -> Dict[str, List[int]]:
    """Which of these addresses answer on which of these ports: a connect check only, at most `limit` at a time. An
    address whose first port gets no answer at all is empty: its other ports are not tried (most boxes refuse a closed
    port at once). A live search of a /22 took 91 s knocking on every port of every address, 12-05. every_port: try
    every port even when the first gets no answer -- for an address the neighbour table says is there (a CR keypad,
    host or CR-EXPAND1 drops a knock on a closed port with no answer at all: search_quiet_hosts)."""
    sem = asyncio.Semaphore(limit)
    found: Dict[str, set] = {}

    async def one(host: str) -> None:
        async with sem:
            for i, port in enumerate(ports):
                r = await _try(host, port, timeout)
                if r == "open":
                    found.setdefault(host, set()).add(port)
                elif r == "timeout" and i == 0 and not every_port:
                    return
    await asyncio.gather(*(one(h) for h in dict.fromkeys(hosts)))
    return {h: sorted(found[h]) for h in dict.fromkeys(hosts) if h in found}


def quiet_hosts(hosts: List[str], answered: Dict[str, List[int]], macs: Dict[str, str]) -> List[str]:
    """The addresses the sweep left as empty that are there all the same: the neighbour table holds their MAC (the
    knock was answered at the network level, a box sits there). Each gets every port tried once more (sweep every_port).
    The Office new-user walk, 12-14..12-20: CR-KEY8U, CR-KEY10R, CR-HOST8R and CR-HOST6S answer 6971 only and drop a
    knock on 23 with no answer at all, so the search never looked at them in 7 nights; CR-EXPAND1 (8000) the same."""
    return [h for h in hosts if h not in answered and h in macs]


_NEIGH_LINUX = re.compile(r"^(\d+\.\d+\.\d+\.\d+)\s+\S+\s+\S+\s+([0-9a-f:]{17})\s", re.I | re.M)
_NEIGH_ARP = re.compile(r"\((\d+\.\d+\.\d+\.\d+)\) at ([0-9a-f]{1,2}(?::[0-9a-f]{1,2}){5})\b", re.I)


def parse_neighbours(text: str) -> Dict[str, str]:
    """address -> MAC from /proc/net/arp or `arp -an` (incomplete and all-zero entries left out)."""
    out: Dict[str, str] = {}
    for rx in (_NEIGH_LINUX, _NEIGH_ARP):
        for ip, mac in rx.findall(text or ""):
            m = norm_mac("".join(x.zfill(2) for x in mac.split(":")))
            if m and m != "00:00:00:00:00:00":
                out[ip] = m
    return out


def _read_arp() -> Optional[str]:
    """Linux's neighbour table, or None where there is none (macOS, a container without /proc). A file read, so it
    runs in the executor, never on the event loop."""
    try:
        with open("/proc/net/arp", encoding="ascii") as fh:
            return fh.read()
    except OSError:
        return None


async def neighbours(hass: Any = None) -> Dict[str, str]:
    """The OS's own address -> MAC table, read only (filled by the sweep's own connects). The file is read in Home
    Assistant's executor (hass given) or the loop's default one; `arp -an` is an asyncio subprocess."""
    if hass is not None:
        text = await hass.async_add_executor_job(_read_arp)
    else:
        text = await asyncio.get_running_loop().run_in_executor(None, _read_arp)
    if text is not None:
        return parse_neighbours(text)
    try:
        p = await asyncio.create_subprocess_exec("arp", "-an", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(p.communicate(), 10)
        return parse_neighbours(out.decode("latin-1"))
    except (OSError, asyncio.TimeoutError):
        return {}


def serial_match(replies: Dict[str, str], d: Optional[Dict[str, Any]] = None) -> List[str]:
    """The serial-only models whose identity answer is in these replies (keyed as ident_key)."""
    d = d or data()
    out: List[str] = []
    for s in d.get("sids") or []:
        r = replies.get(ident_key(s)) or ""
        if r and not r.startswith("<") and hit(r, s.get("want") or []) and s["sku"] not in out:
            out.append(s["sku"])
    return out


async def serial_look(host: str, port: int, d: Optional[Dict[str, Any]] = None) -> List[str]:
    """Ask what is on an expander's serial port (its TCP port), one read-only identity question at a time, until one
    model answers as itself."""
    d = d or data()
    replies: Dict[str, str] = {}
    for s in d.get("sids") or []:
        key = ident_key(s)
        if key in replies:
            continue
        replies[key] = await ask(host, port, s["cmd"], s.get("end") or "\r\n", [], reads=d.get("reads") or ())
        if replies[key].startswith("<Connection") or replies[key] in ("<TimeoutError>", "<OSError>"):
            break
        got = serial_match(replies, d)
        if got:
            return got
        await asyncio.sleep(0.3)
    return []
