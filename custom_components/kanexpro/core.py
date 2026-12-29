"""What a KanexPro box sends and reads, from its profile (profiles/<MODEL>.json).

Plain Python with no Home Assistant import, so it runs anywhere. The profile says every command the
box takes, the reads that report its state, and how each reply is read; this module formats the commands, cleans the
replies and keeps the readings.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILES = os.path.join(HERE, "profiles")
PROMPT_RE = re.compile(r"^[A-Z][A-Z0-9]*>")
LEVEL_SET = re.compile(r"^(set|s)( (?:output|input) \{(?:out|in)\} (?:audio )?(?:vol|gain)) \{\w+\}$")
LEVEL_SAID = re.compile(r"\b(?:volume|gain):?\s*([+-]?\d+(?:\.\d+)?)\s*(?:dB)?\s*$", re.I)
LEVEL_OF = re.compile(r"\b(?:in|out)\s+(?:ch)?(\d+)\s+(?:volume|gain)\b", re.I)
ONE_PART = re.compile(r"\b(?:in|out|input|output|dante|line|speaker|mixer|dca)\b", re.I)
LEVEL_ELSE = re.compile(r"\b(?:master|bluetooth|dca|mixer)\b", re.I)
E00_RE = re.compile(r"^\s*E00\b")
PROMPT_LEAD = re.compile(r"^(?:(?:[A-Z][A-Z0-9-]*)?>\s*)+")
PROMPT_ONLY = re.compile(r"^(?:[A-Z][A-Z0-9-]*)?>$")
SAID_BACK = re.compile(r"^(?:(?:[A-Z][A-Z0-9-]*)?>\s*)*(?:get|set|status|help|power|r|s)\b")
STEP_OPS = ("source_key", "display_key", "hdbt_display_key", "bt_transport")
STANDBY_SAID = re.compile(r"^\s*power\s*(?::|\bis\b)?\s*off\s*$", re.I)
DEFAULT_ON = r"^([oO][nN]|1|[tT][rR][uU][eE]|[eE][nN][aA][bB][lL][eE][dD]?|[yY][eE][sS]|[mM][uU][tT][eE][dD]?)$"


NO_WALL = [re.compile(r"no\s+video\s+wall", re.I), re.compile(r"\bwall\b.*\bnot\s+exist", re.I),
           re.compile(r"\bnot\s+(?:be\s+)?assign(?:ed)?\s+to\s+(?:a\s+|any\s+)?video\s*wall", re.I)]
WALL_HAS = re.compile(r"^(?:DEC\s*\d+\s+H\s*\d+|C\s*\d+\s+R\s*\d+\b|Name\s*:\s*\S|Preset\s*\d+)", re.I)


def no_wall(line: str) -> bool:
    t = re.sub(r"^\s*[A-Z][A-Z0-9]*>\s*", "", line).strip()
    return bool(t) and not re.match(r"^(GET|APPLY|SET)\s+WALL\b", t, re.I) and any(r.search(t) for r in NO_WALL)


def models() -> List[str]:
    """Every model this copy carries a profile for."""
    if not os.path.isdir(PROFILES):
        return []
    return sorted(f[:-5] for f in os.listdir(PROFILES) if f.endswith(".json"))


def load_profile(model: str) -> Dict[str, Any]:
    if model not in models():
        raise KeyError(model)
    with open(os.path.join(PROFILES, model + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


INDEX_TOKENS = ("[0-9]+", "\\d+")


class Pattern:
    """A reply pattern, matched line by line: m = any line; a0 = the first line only; a1 = the last line only."""

    def __init__(self, spec: Dict[str, Any], box: Optional[str] = None):
        src = spec["re"]
        if box is not None:
            src = src.replace("{box}", box)
        self.re = re.compile(src)
        cut = src.find("(")
        head = src if cut < 0 else src[:cut]
        self.src = src if any(t in head for t in INDEX_TOKENS) else None
        self._by_n: Dict[int, "re.Pattern[str]"] = {}
        self.names: List[Optional[str]] = spec.get("names", [])
        self.m = spec.get("m", True)
        self.a0 = spec.get("a0", False)
        self.a1 = spec.get("a1", False)

    def _caps(self, mt: "re.Match[str]") -> Dict[str, str]:
        out: Dict[str, str] = {}
        for k, val in enumerate(mt.groups()):
            if val is None:
                continue
            out["#%d" % (k + 1)] = val
            name = self.names[k] if k < len(self.names) else None
            if name:
                out[name] = val
        return out

    def _lines(self, lines: List[str]):
        for i, line in enumerate(lines):
            if self.m or ((not self.a0 or i == 0) and (not self.a1 or i == len(lines) - 1)):
                yield line

    def first(self, lines: List[str]) -> Optional[Dict[str, str]]:
        for line in self._lines(lines):
            mt = self.re.search(line)
            if mt:
                return self._caps(mt)
        return None

    def first_for(self, lines: List[str], n: Optional[int]) -> Optional[Dict[str, str]]:
        """first, but for a numbered read only a line that names n itself (any leading zeros)."""
        if self.src is None or n is None:
            return self.first(lines)
        rx = self._by_n.get(n)
        if rx is None:
            src = self.src
            for t in INDEX_TOKENS:
                i = src.find(t)
                if 0 <= i < (src.find("(") if "(" in src else len(src)):
                    src = src[:i] + "0*%d(?![0-9])" % int(n) + src[i + len(t):]
                    break
            rx = self._by_n[n] = re.compile(src)
        for line in self._lines(lines):
            mt = rx.search(line)
            if mt:
                return self._caps(mt)
        return None

    def all(self, lines: List[str]) -> List[Dict[str, str]]:
        out = []
        for line in self._lines(lines):
            out.extend(self._caps(mt) for mt in self.re.finditer(line))
        return out


def untelnet(data: bytes) -> bytes:
    """Drop a Telnet console's option bytes (never answered)."""
    data = re.sub(rb"\xff\xfa.*?\xff\xf0", b"", data, flags=re.S)
    data = re.sub(rb"\xff[\xfb-\xfe].", b"", data, flags=re.S)
    data = re.sub(rb"\xff[\xf0-\xf9]", b"", data)
    return data.replace(b"\xff\xff", b"\xff")


def atoi(s: str) -> Optional[int]:
    s = s.strip()
    return int(s) if re.fullmatch(r"[+-]?\d+", s) else None


def _norm(x: str) -> str:
    x = re.sub(r"[!.]+$", "", x.lower())
    return re.sub(r"\s+", "", x)


def choice_of(raw: str, choices: List[str], base: int) -> Optional[int]:
    v = _norm(raw)
    if v == "":
        return None
    if re.fullmatch(r"[+-]?\d+", v):
        n = int(v)
        return n if base <= n < base + len(choices) else None
    fits = [lambda c: c == v, lambda c: c.startswith(v) or v.startswith(c), lambda c: v in c]
    for fit in fits:
        found = [i for i, c in enumerate(choices) if fit(_norm(c))]
        if len(found) > 1:
            return None
        if found:
            return found[0] + base
    return None


class Box:
    """One box: its profile, its readings, and the commands it takes. box_number is its number in its controller's
    list (a box driven through its controller); role is 'dec' or 'enc' for a box set as either at install."""

    def __init__(self, profile: Dict[str, Any], box_number: Optional[int] = None, role: Optional[str] = None):
        self.p = profile
        self.wire = profile["wire"]
        self.ops = profile["ops"]
        self.shared = bool(self.wire.get("shared"))
        self.role = role or ("dec" if self.wire.get("set_as") else None)
        self.boxn: Optional[str] = None
        if self.wire.get("box"):
            n = int(box_number or 0)
            self.boxn = str(n).zfill(self.wire.get("box_pad") or 1) if n >= 1 else "0"
        self.refuse = Pattern(profile["refuse"])
        self.standby = Pattern(profile["standby"]) if profile.get("standby") else None
        self.qs = []
        for q in profile["qs"]:
            q = dict(q)
            if q.get("re"):
                q["pat"] = Pattern(q["re"], self.boxn)
            if q.get("on"):
                q["on_pat"] = re.compile(q["on"])
            if q["kind"] == "table":
                q["rows"] = [dict(r, pat=Pattern(r["re"]), put=[self._put_spec(x) for x in r["put"]]) for r in q.get("rows", [])]
                q["next"] = [dict(r, after_pat=Pattern(r["after"]), pat=Pattern(r["re"]), put=[self._put_spec(x) for x in r["put"]])
                             for r in q.get("next", [])]
            self.qs.append(q)
        self.events = [dict(e, pat=Pattern(e["re"])) for e in profile.get("events", [])]
        self.state: Dict[str, Any] = {}
        self.ctl_seen: Optional[Dict[str, Any]] = None
        self.walls: Dict[int, bool] = {}
        self.walls_at: Optional[float] = None
        self.box_names: Dict[str, Dict[int, str]] = {}
        self.names_at: Optional[float] = None
        self.ebuf = ""
        self.listeners: List[Callable[[str], None]] = []

    @staticmethod
    def _put_spec(x: Dict[str, Any]) -> Dict[str, Any]:
        x = dict(x)
        if x.get("on"):
            x["on_pat"] = re.compile(x["on"])
        return x

    def ctls(self) -> List[Dict[str, Any]]:
        """The controls, without those of the role this box is not set as."""
        return [c for c in self.p["ctls"] if not c.get("role") or c["role"] == self.role]

    def asks(self) -> List[Dict[str, Any]]:
        return [dict(a, cmd=self.boxed(a["cmd"])) for a in self.p["asks"]]

    def boxed(self, cmd: str) -> str:
        return cmd.replace("{box}", self.boxn) if self.boxn is not None else cmd

    def names_spec(self) -> Optional[Dict[str, Any]]:
        """How this box keeps an encoder's or decoder's own name, or None (it keeps none: Home Assistant names it)."""
        return self.p.get("names")

    def name_check(self, name: str) -> str:
        """The name as the box takes it (one line, spaces collapsed); ValueError for one it would not take."""
        spec = self.names_spec() or {}
        nm = " ".join(str(name or "").split())
        if len(nm) > int(spec.get("max") or 20):
            raise ValueError("The box keeps names of up to %d characters" % int(spec.get("max") or 20))
        if nm and not re.fullmatch("[%s]+" % spec.get("chars", "A-Za-z0-9 "), nm):
            raise ValueError("The box keeps names of letters, digits, spaces and %s only"
                             % " ".join(c for c in re.sub(r"A-Za-z0-9 ", "", spec.get("chars", "")) if c not in "\\"))
        return nm

    def name_cmds(self, role: str, n: Optional[int], name: str) -> Tuple[str, str]:
        """(set, read back) for encoder/decoder n's own name ("enc"/"dec"); n None: this box itself (its {box} number).
        An empty name puts back the box's own default (Decoder 001)."""
        spec = self.names_spec()
        if not spec:
            raise ValueError("This box keeps no name of its own")
        num = self.boxn if n is None else str(int(n))
        if not num or num.strip("0") == "":
            raise ValueError("No box number")
        nm = self.name_check(name) or spec["defaults"][role] % int(num)
        word = "ENC" if role == "enc" else "DEC"
        return (spec["set"].replace("{role}", word).replace("{n}", num).replace("{name}", nm),
                spec["get"].replace("{role}", word).replace("{n}", num))

    def given_name(self, role: str, n: int, name: Optional[str]) -> Optional[str]:
        """A name the box keeps that someone gave it: None for none, or for its own default (Encoder 001 / Decoder 001)."""
        spec = self.names_spec() or {}
        nm = " ".join(str(name or "").split())
        dflt = (spec.get("defaults") or {}).get(role)
        if not nm or (dflt and nm.lower() == (dflt % int(n)).lower()):
            return None
        return nm

    def name_of(self, cmd: str, raw: str) -> Optional[str]:
        """The Name its STATUS row ends with ("In Net Sig ... Name" / "Out Net HPD ... Name", then the row), or None."""
        lines = self.clean_reply(raw, cmd)
        for i, line in enumerate(lines):
            head = line.split()
            if len(head) >= 2 and head[0] in ("In", "Out") and head[-1] == "Name":
                for row in lines[i + 1:]:
                    t = row.split()
                    if t and t[0].isdigit():
                        return " ".join(t[len(head) - 1:])
                return None
        return None

    def fmt(self, op_name: str, args: Dict[str, Any]) -> str:
        """The command for an op and its values, exactly as the driver table writes it (without the line ending)."""
        o = self.ops[op_name]
        cmd = o["Cmd"]
        for a in o["Args"]:
            v = args.get(a["Name"])
            if a.get("Text"):
                t = "" if v is None else str(v)
                if "\r" in t or "\n" in t:
                    raise ValueError("%s: the words must be one line" % op_name)
                if len(t) > (a.get("Max") or 20):
                    raise ValueError("%s: at most %d characters" % (op_name, a.get("Max") or 20))
                if t == "":
                    t = " "
            elif a.get("Bool"):
                b = v is True or v == 1
                t = (a.get("On") if b else a.get("Off")) or ("1" if b else "0")
            else:
                n = int(v)
                if n < a["Lo"] or n > a["Hi"]:
                    raise ValueError("%s: %s out of range" % (op_name, a["Name"]))
                t = a["Words"][n - a["Lo"]] if a.get("Words") else "%d" % (n + (a.get("Add") or 0))
            cmd = cmd.replace("{" + a["Name"] + "}", t)
        cmd = self.boxed(cmd)
        if "{" in cmd:
            raise ValueError("%s: not something this device does" % op_name)
        return cmd

    def command(self, ctl: Dict[str, Any], value: Any = None) -> str:
        args = dict(ctl.get("fixed") or {})
        if ctl["kind"] == "toggle":
            args[ctl["value"]] = bool(value)
        elif ctl["kind"] == "knob":
            args[ctl["value"]] = int(round(float(value)))
        elif ctl["kind"] == "words":
            args[ctl["value"]] = value
        elif ctl["kind"] == "combo":
            if value not in ctl["choices"]:
                raise ValueError("%s: no such choice" % value)
            args[ctl["value"]] = ctl["choices"].index(value) + ctl["lo"]
        return self.fmt(ctl["op"], args)

    def level_ask(self, ctl: Dict[str, Any]) -> Optional[str]:
        """The box's own question for a level its regular reads leave out, or None (it has none, or a read reports it)."""
        if ctl.get("kind") != "knob" or ctl.get("key") or ctl.get("event"):
            return None
        mt = LEVEL_SET.match((self.ops.get(ctl.get("op")) or {}).get("Cmd") or "")
        if not mt:
            return None
        words = mt.group(2)
        for k, v in (ctl.get("fixed") or {}).items():
            words = words.replace("{%s}" % k, str(v))
        return None if "{" in words else ("r" if mt.group(1) == "s" else "get") + words

    def level_in(self, ctl: Dict[str, Any], lines: List[str]) -> Optional[float]:
        """The level the box says in these lines, or None: a stray E00 beside it is passed over, a line that names another
        output or a number outside the control's range is not this level."""
        lines = [x for x in lines if not E00_RE.match(x)]
        if self.refused(lines):
            return None
        fixed = ctl.get("fixed") or {}
        own = fixed.get("out", fixed.get("in"))
        if self.shared:
            lines = [x for x in reversed(lines) if self._level_of(ctl, x)]
        for line in lines:
            mt = LEVEL_SAID.search(line)
            of = LEVEL_OF.search(line)
            if not mt or (of and own is not None and int(of.group(1)) != int(own)):
                continue
            v = float(mt.group(1))
            if ctl["min"] <= v <= ctl["max"]:
                return v
        return None

    def _level_of(self, ctl: Dict[str, Any], line: str) -> bool:
        """This line can be this output's (or input's) own level: not the master's, not an input's for an output, and not one
        that carries another output's name ("Line out left" for the speaker's left)."""
        out = "out" in (ctl.get("fixed") or {})
        if LEVEL_ELSE.search(line) or re.search(r"\b(?:in|input)\b" if out else r"\b(?:out|output)\b", line, re.I):
            return False
        if not out or LEVEL_OF.search(line):
            return True

        def words(t: str) -> List[str]:
            return [w for w in re.findall(r"[a-z]+|\d+", t.lower()) if w not in ("out", "output", "ch", "volume", "gain", "set")]
        names = [words(x) for x in self.p["outputs"]]
        said = words(line)
        fits = [i + 1 for i, nm in enumerate(names) if nm and all(w in said for w in nm)]
        return not fits or int(ctl["fixed"]["out"]) in fits

    def step(self, ctl: Optional[Dict[str, Any]]) -> bool:
        """A step or a key press, not a line that names where the box ends up."""
        op = (ctl or {}).get("op") or ""
        return op.endswith("_step") or op in STEP_OPS

    def read_key(self, ctl: Dict[str, Any]) -> Optional[str]:
        """The reading that shows what this control changes: its own, or the one its buttons share."""
        if ctl.get("key"):
            return ctl["key"]
        if ctl.get("op") == "route" and (ctl.get("fixed") or {}).get("out") == 0:
            return "routes"
        return "power" if ctl.get("op") == "power" else None

    def _as_asked(self, ctl: Dict[str, Any], value: Any) -> Optional[bool]:
        """The readings now hold what this control was set to; None: they do not say."""
        key = self.read_key(ctl)
        if not ctl.get("key"):
            now = self.state.get(key) if key else None
            if key == "power":
                want = (ctl.get("fixed") or {}).get("on")
                return None if now is None or want is None else now is bool(want)
            if key == "routes" and isinstance(now, dict) and value in (ctl.get("choices") or []):
                want = ctl["choices"].index(value) + ctl["lo"]
                return all(now.get(str(o)) == want for o in range(1, len(self.p["outputs"]) + 1))
            return None
        now = self.reading(ctl)
        if now is None:
            return None
        if ctl["kind"] == "toggle":
            return now is bool(value)
        if ctl["kind"] == "knob":
            return float(now) == float(int(round(float(value))))
        return now == value if ctl["kind"] == "combo" else None

    def _heard(self, key: str, lines: List[str]) -> Dict[str, Any]:
        """What these lines alone say of this reading."""
        kept, self.state = self.state, {}
        try:
            for a in self.asks():
                for qn in a["qs"]:
                    q = self.qs[qn["q"] - 1]
                    if q.get("key") == key and q["kind"] not in ("table", "ctl"):
                        self.parse(q, qn.get("n"), lines)
            return self.state
        finally:
            self.state = kept

    def took(self, ctl: Dict[str, Any], value: Any, lines: List[str]) -> List[str]:
        """The lines that are the box's own yes to this change: they name it and the value asked for. Whatever stands beside
        them, somebody else's refusal too, is not about it. None of them: this answer does not say that it was taken."""
        lines = [x for x in lines if not E00_RE.match(x)]
        key = self.read_key(ctl)

        def says(some: List[str]) -> bool:
            if key:
                kept = self.state
                self.state = self._heard(key, some)
                try:
                    return self._as_asked(ctl, value) is True
                finally:
                    self.state = kept
            if ctl["kind"] == "knob":
                return self.level_in(ctl, some) == float(int(round(float(value))))
            words = (self.p.get("says") or {}).get(ctl.get("op"))
            return bool(words) and any(x.lower() == words.replace("{x}", str((ctl.get("fixed") or {}).get("x"))) for x in some)
        if key == "routes" and not ctl.get("key"):
            return lines if says(lines) else []
        return [x for x in lines if says([x])]

    def hear(self, ask: Dict[str, Any], raw: str) -> Dict[str, Any]:
        """read, and what this reply alone said."""
        kept, self.state = self.state, {}
        try:
            self.read(ask, raw)
            new = self.state
        finally:
            self.state = kept
        self._keep(new)
        return new

    def _keep(self, new: Dict[str, Any]) -> None:
        for k, v in new.items():
            self.state[k] = {**self.state[k], **v} if isinstance(v, dict) and isinstance(self.state.get(k), dict) else v

    def take(self, key: str, lines: List[str]) -> None:
        """The box's own yes to a change (took) into the readings: it holds the value asked for."""
        self._keep(self._heard(key, lines))

    def said_back(self, raw: str, cmd: str) -> bool:
        """This box says every command back, and ours is among these lines: what clean_reply keeps is our own answer."""
        return bool(self.wire.get("says_back")) and any(PROMPT_LEAD.sub("", x.strip()).lower() == cmd.strip().lower() for x in raw.replace("\r", "").split("\n"))

    def own_part(self, raw: str, cmd: str) -> str:
        """A box whose answer ends at its prompt (profile "prompt"): our own part of what every line gets, once it is whole: the command
        said back on a line of its own, then all up to the next prompt (a word or nothing, then ">", first on its line). "": not there yet."""
        if not self.p.get("prompt"):
            return ""
        mt = re.search(r"(?:^|[\n>])(%s[ ]*\n(?:.*?\n)??)[A-Z0-9]*>" % re.escape(cmd.strip()), raw.replace("\r", "").replace("\0", ""), re.I | re.S)
        return mt.group(1) if mt else ""

    def parts(self, ask: Dict[str, Any], raw: str) -> int:
        """How many readings these lines hold for this read: more than before, and its answer is still coming."""
        kept, self.state = self.state, {}
        try:
            self.read(ask, raw)
            return sum(len(v) if isinstance(v, dict) else 1 for v in self.state.values())
        finally:
            self.state = kept

    def checked(self, ctl: Dict[str, Any], value: Any, new: Dict[str, Any]) -> Optional[bool]:
        """What was just read says the change is there (True), is not (False), or does not say (None)."""
        kept, self.state = self.state, new
        try:
            return self._as_asked(ctl, value)
        finally:
            self.state = kept

    @staticmethod
    def own_lines(raw: str, cmd: str, says_back: bool = False, echoes: bool = False) -> List[str]:
        """The lines that answer cmd. A shared console (Home's AVO-IPCTL-265HD) prints every client's command and answer
        on every connection, so another client's '[ERROR] unknown parameter' can land in our reply window and read as our
        set refused (12-05: 'refused: SET DEC 2 OUTPUT MUTE OFF' while the unit said [SUCCESS]). When the reply holds our
        own echoed command, only the lines after its last echo, up to the next prompt, are ours; with no echo, all of it.
        says_back: this box always says a command back, so an answer behind another command only is not ours at all.
        echoes (wire "echo"): so does this one, and whatever comes with no echo of ours is not ours: another client's answer
        can stand there alone before ours begins."""
        lines = raw.replace("\r", "").split("\n")
        want = cmd.strip().lower()

        def bare(t: str) -> str:
            t = t.strip()
            while t.startswith(">"):
                t = t[1:].strip()
            mt = PROMPT_RE.match(t)
            return (t[mt.end():] if mt else t).strip()

        echo = [i for i, line in enumerate(lines) if want and bare(line).lower() == want]
        if not echo:
            return [] if echoes or says_back and any(SAID_BACK.match(x.strip()) for x in lines) else lines
        out: List[str] = []
        for line in lines[echo[-1] + 1:]:
            if PROMPT_RE.match(line.strip().lstrip(">").strip()):
                break
            if says_back and any(x.strip() for x in out) and (line.strip().startswith(">") or PROMPT_ONLY.match(line.strip()) or SAID_BACK.match(line.strip())):
                break
            out.append(line)
        return out

    def clean_reply(self, raw: str, cmd: str) -> List[str]:
        out = []
        for line in self.own_lines(raw, cmd, bool(self.wire.get("says_back")), bool(self.wire.get("echo"))):
            t = line.strip()
            while t.startswith(">"):
                t = t[1:].strip()
            if self.wire.get("prompts"):
                again = True
                while again:
                    mt = PROMPT_RE.match(t)
                    again = bool(mt)
                    if mt:
                        t = t[mt.end():].strip()
            if t and t.lower() != cmd.lower():
                out.append(t)
        if self.shared:
            out = [x for x in out if not PROMPT_ONLY.match(x)]
        if self.shared and "master" in cmd.lower().split():
            out = [x for x in out if "master" in x.lower() or not ONE_PART.search(x)]
        return out

    def refused(self, lines: List[str]) -> bool:
        return not lines or self.refuse.first(lines) is not None

    def went_to_standby(self, ctl: Dict[str, Any], lines: List[str]) -> bool:
        """Power Standby answered with the box's standby line ("Power: off") is done, though any other change answered so is
        refused: only for a box whose profile names that line (the Dante bridges, )."""
        return self.standby is not None and ctl.get("op") == "power" and (ctl.get("fixed") or {}).get("on") is False \
            and self.standby.first(lines) is not None

    def refusal(self, cmd: str, lines: List[str]) -> str:
        """A refused set in words: what was sent, and the box's own reason when it gives one ('[ERROR]Decoder 001 is
        offline.'), so a person sees why and not only the command."""
        said = self.refuse.first(lines)
        line = next((x for x in lines if said is not None and self.refuse.first([x]) is not None), "")
        why = re.sub(r"^\W*(error|err|fail(ed)?)\b[\]\s:!.-]*", "", line.strip(), flags=re.I).strip()
        if len(why.split()) < 2:
            return "refused: %s" % cmd
        return "refused: %s (the box says: %s)" % (cmd, why.rstrip(".")[:160])

    def complete(self, ask: Dict[str, Any], raw: str) -> bool:
        """Every read the ask carries has its line (an early end to the reply window)."""
        lines = self.clean_reply(raw, ask["cmd"])
        if self.shared and lines and not all(E00_RE.match(x) for x in lines):
            lines = [x for x in lines if not E00_RE.match(x)]
        if lines and self.refuse.first(lines) is not None:
            return True
        want_join, got_join = set(), set()
        for qn in ask["qs"]:
            q = self.qs[qn["q"] - 1]
            if q["kind"] == "ctl":
                return False
            if q.get("join"):
                want_join.add((q["key"], qn.get("n")))
                if q["pat"].first([" ".join(lines)]) is not None:
                    got_join.add((q["key"], qn.get("n")))
                continue
            if q["kind"] == "table":
                if not self._table_done(q, lines):
                    return False
                continue
            if q["kind"] == "inout":
                if len(q["pat"].all(lines)) < len(self.p["outputs"]):
                    return False
            elif (q["pat"].first_for(lines, qn.get("n")) if q["kind"] == "each" else q["pat"].first(lines)) is None:
                return False
        return want_join <= got_join

    def value(self, q: Dict[str, Any], raw: Optional[str]) -> Any:
        raw = (raw or "").strip()
        if q["as"] == "int":
            n = atoi((raw + " x").split()[0] if raw else "")
            return None if n is None else n + (q.get("add") or 0)
        if q["as"] == "choice":
            return choice_of(raw, q["choices"], q.get("base") or 0)
        if q["as"] == "bool":
            return q["on_pat"].search(raw) is not None
        return raw

    def put(self, key: str, k: Optional[str], v: Any) -> None:
        if k is None:
            self.state[key] = v
        else:
            if not isinstance(self.state.get(key), dict):
                self.state[key] = {}
            self.state[key][k] = v

    def read(self, ask: Dict[str, Any], raw: str) -> None:
        """Read one ask's reply into the readings."""
        lines = self.clean_reply(raw, ask["cmd"])
        if self.shared:
            lines = [x for x in lines if not E00_RE.match(x)]
        if self.refused(lines):
            return
        for qn in ask["qs"]:
            self.parse(self.qs[qn["q"] - 1], qn.get("n"), lines)

    def parse(self, q: Dict[str, Any], n: Optional[int], lines: List[str]) -> None:
        kind = q["kind"]
        if kind == "ctl":
            return self.ctl_read(q, lines)
        if kind == "table":
            return self.table_read(q, lines)
        if kind == "inout":
            for c in q["pat"].all(lines):
                i, o = atoi(c.get("in", "")), atoi(c.get("out", ""))
                if i is not None and o is not None and 1 <= o <= len(self.p["outputs"]):
                    self.put(q["key"], str(o), i)
        elif kind == "iv":
            for c in q["pat"].all(lines):
                v = self.value(q, c.get("v"))
                if v is not None and "i" in c:
                    self.put(q["key"], c["i"].lstrip("0"), v)
        else:
            if q.get("join"):
                lines = [" ".join(lines)]
            c = q["pat"].first_for(lines, n) if kind == "each" else q["pat"].first(lines)
            if c and c.get(q["first"]) is not None:
                v = self.value(q, c[q["first"]])
                if v is not None:
                    self.put(q["key"], str(n) if kind == "each" else None, v)

    def _table_rows(self, q: Dict[str, Any], lines: List[str]):
        """(idx or None, put specs, captures) for every row and every line after a header the table names."""
        for i, line in enumerate(lines):
            for r in q["rows"]:
                c = r["pat"].first([line])
                if c and c.get(r["idx"]) is not None:
                    yield c[r["idx"]].lstrip("0") or "0", r["put"], c
            for r in q["next"]:
                if r["after_pat"].first([line]) is None:
                    continue
                nxt = next((x for x in lines[i + 1:] if x.strip()), None)
                c = r["pat"].first([nxt]) if nxt is not None else None
                if c:
                    yield None, r["put"], c

    def _table_done(self, q: Dict[str, Any], lines: List[str]) -> bool:
        """Every row the outputs number, and every header's line, are in (an early end to the reply window)."""
        got = list(self._table_rows(q, lines))
        rows = {k for k, _, _ in got if k is not None}
        heads = sum(1 for k, _, _ in got if k is None)
        return (not q["rows"] or len(rows) >= len(self.p["outputs"])) and heads >= len(q["next"])

    def table_read(self, q: Dict[str, Any], lines: List[str]) -> None:
        for k, puts, c in self._table_rows(q, lines):
            for x in puts:
                raw = c.get(x["from"])
                if raw is None:
                    continue
                v = self.value({"as": x["as"], "on_pat": x.get("on_pat"), "add": x.get("add"), "choices": x.get("choices"), "base": x.get("base")}, raw)
                if v is not None:
                    self.put(x["key"], k, v)

    @staticmethod
    def _on_off(a: Optional[str], b: Optional[str]):
        a = (a or "").lower()
        b = b.lower() if b else None
        if a not in ("on", "off") or (b is not None and b not in ("on", "off")):
            return None, None
        return a == "on", (None if b is None else b == "on")

    @classmethod
    def ctl_rows(cls, lines: List[str]) -> Dict[str, Any]:
        R: Dict[str, Any] = {"enc": {}, "dec": {}, "ne": 0, "nd": 0}
        sec = ""
        for ln in lines:
            low = ln.lower()
            if re.match(r"enc\s+type", low):
                sec = "enc"
            elif re.match(r"dec\s+type", low):
                sec = "dec"
            elif re.match(r"in\s+edid\s+ip", low):
                sec = "in"
            elif re.match(r"out\s+fromin\s+ip", low):
                sec = "out"
            elif re.match(r"lan\s+dhcp|usb2\.0\s+|telnet\s+ssh|domain\s*name", low):
                sec = ""
            elif sec in ("enc", "in"):
                if sec == "enc":
                    mt = re.match(r"(\d\d\d)\s+[gG][eE][nN]\s*(?P<gen>\d)\s+\S+\s+(?P<ip>[\d.]+)\s+(?P<on>[A-Za-z]+)\s*/\s*(?P<sig>[A-Za-z]+)", ln)
                else:
                    mt = re.match(r"(\d\d\d)\s+\S+\s+(?P<ip>[\d.]+)\s+(?P<on>[A-Za-z]+)\s*/\s*(?P<sig>[A-Za-z]+)", ln)
                if mt:
                    on, sig = cls._on_off(mt.group("on"), mt.group("sig"))
                    if on is not None and sig is not None:
                        row = {"online": on, "signal": sig, "ip": mt.group("ip")}
                        if sec == "enc":
                            row["gen"] = int(mt.group("gen"))
                        snap = re.search(r"\s(\d{1,3}(?:\.\d{1,3}){3})\s*$", ln[mt.end():])
                        if snap:
                            row["snap"] = snap.group(1)
                        R["enc"][int(mt.group(1))] = row
                        R["ne"] += 1
            elif sec in ("dec", "out"):
                ident = frm = a = b = gen = None
                if sec == "dec":
                    mt = re.match(r"(\d\d\d)\s+[gG][eE][nN]\s*(\d)\s+(\S+)\s+[\d.]+\s+([A-Za-z]+)\s*/\s*([A-Za-z]+)\s+\S+\s+\S+", ln)
                    if mt:
                        ident, gen, frm, a, b = mt.groups()
                else:
                    mt = re.match(r"(\d\d\d)\s+(\S+)\s+[\d.]+\s+([A-Za-z]+)\s*/\s*([A-Za-z]+)\s+\S+\s+\S+", ln)
                    if mt:
                        ident, frm, a, b = mt.groups()
                    else:
                        mt = re.match(r"(\d\d\d)\s+(\S+)\s+[\d.]+\s+([A-Za-z]+)\s+\S+\s+\S+", ln)
                        if mt:
                            ident, frm, a = mt.groups()
                    if frm is not None and not (re.fullmatch(r"\d\d\d", frm) or re.fullmatch(r"-+", frm)):
                        ident = None
                on, hdmi = cls._on_off(a, b)
                if ident and on is not None:
                    src = int(frm) if re.fullmatch(r"\d+", frm) else 0
                    R["dec"][int(ident)] = {"source": src if src > 0 else None, "online": on, "hdmi": on if hdmi is None else hdmi}
                    if gen is not None:
                        R["dec"][int(ident)]["gen"] = int(gen)
                    R["nd"] += 1
        R["ne"], R["nd"] = len(R["enc"]), len(R["dec"])
        return R

    def ctl_read(self, q: Dict[str, Any], lines: List[str]) -> None:
        if q.get("role") and q["role"] != self.role:
            return
        R = self.ctl_rows(lines)
        self.ctl_seen = R
        what = q["ctl"]
        if what == "routes":
            for ident, d in R["dec"].items():
                if 1 <= ident <= len(self.p["outputs"]):
                    self.put(q["key"], str(ident), d["source"] or 0)
        elif what == "count":
            self.put(q["key"], None, "%d encoder%s, %d decoder%s" % (R["ne"], "" if R["ne"] == 1 else "s", R["nd"], "" if R["nd"] == 1 else "s"))
        else:
            side, f = what.split(".")
            row = R[side].get(int(self.boxn or "0"))
            if f == "source":
                self.put(q["key"], None, None if row is None else (row.get("source") or 0))
            else:
                self.put(q["key"], None, (row or {}).get(f) is True)

    def wall_asks(self) -> List[Tuple[int, str]]:
        """(wall number, its read) for each wall_preset control, in the model's own number form (one model pads 01);
        [] off the controllers whose wall preset is APPLY WALL {x} (only they have GET WALL n STATUS)."""
        o = self.ops.get("wall_preset") or {}
        if not str(o.get("Cmd") or "").startswith("APPLY WALL {x}"):
            return []
        a = next((g for g in o.get("Args") or [] if g.get("Name") == "x"), {})
        out: List[Tuple[int, str]] = []
        for c in self.ctls():
            x = (c.get("fixed") or {}).get("x") if c.get("op") == "wall_preset" else None
            if x is None or any(n == int(x) for n, _ in out):
                continue
            word = str(x)
            if a.get("Words"):
                i = int(x) - (a.get("Lo") or 1)
                if not 0 <= i < len(a["Words"]):
                    continue
                word = a["Words"][i]
            out.append((int(x), "GET WALL %s STATUS" % word))
        return out

    def wall_read(self, x: int, cmd: str, raw: str) -> Optional[bool]:
        """Wall x from its GET WALL n STATUS reply: False when the box says it is not there ('s words: 'No Video Wall', '[ERROR]Video wall 01 not exist.', '... not assign to video wall'), True only
        when the reply describes a wall (a decoder in it, its size, a name or a preset), None (cannot tell) otherwise."""
        lines = self.clean_reply(raw, cmd)
        if any(no_wall(t) for t in lines):
            return False
        if any(t.startswith("[ERROR]") for t in lines):
            return None
        if any(WALL_HAS.search(t) for t in lines):
            return True
        return None

    def event_data(self, chunk: str) -> List[Dict[str, Any]]:
        """Whole lines the unit sent; returns what each meant (for the event bus)."""
        if not self.events:
            return []
        self.ebuf += chunk.replace("\r", "")
        out = []
        while "\n" in self.ebuf:
            line, self.ebuf = self.ebuf.split("\n", 1)
            line = line.strip()
            if line:
                e = self.on_line(line)
                if e:
                    out.append(e)
        if len(self.ebuf) > 4096:
            self.ebuf = ""
        return out

    def on_line(self, line: str) -> Optional[Dict[str, Any]]:
        for e in self.events:
            c = e["pat"].first([line])
            if c is None:
                continue
            ev: Dict[str, Any] = {"line": line, "what": e["what"]}
            if e["do"] == "led":
                name = e["ctl"].replace("{i}", c.get("i", ""))
                self.state["@" + name] = c.get("v") == e["on_word"]
                ev.update(control=name, pressed=self.state["@" + name])
            elif e["do"] == "pulse":
                ev.update(control=e["ctl"])
            elif e["do"] == "text":
                self.state["@" + e["ctl"]] = c.get("v", "")
                ev.update(control=e["ctl"], value=c.get("v", ""))
            elif e["do"] == "put":
                v = self.value({"as": e["as"], "choices": e.get("choices"), "base": 0}, c.get("v"))
                if v is not None:
                    self.put(e["key"], None, v)
                ev.update(key=e["key"], value=v)
            if self.p.get("event_last"):
                self.state["@" + self.p["event_last"]] = line
            return ev
        return None

    def reading(self, ctl: Dict[str, Any]) -> Any:
        if ctl.get("event"):
            return self.state.get("@" + ctl["name"])
        key = ctl.get("key")
        if not key or key not in self.state:
            return None
        if ctl.get("all"):
            m = self.state[key] if isinstance(self.state[key], dict) else {}
            parts = []
            for i in sorted(m, key=lambda x: int(x) if x.lstrip("-").isdigit() else 0):
                x = m[i]
                if ctl.get("choices") and isinstance(x, int) and 0 <= x - ctl["lo"] < len(ctl["choices"]):
                    x = ctl["choices"][x - ctl["lo"]]
                parts.append("%s: %s" % (i, x))
            return ", ".join(parts)
        v = self.state[key]
        if ctl.get("idx") is not None:
            v = v.get(str(ctl["idx"])) if isinstance(v, dict) else None
        if v is None:
            return None
        kind = ctl["kind"]
        if kind == "knob":
            return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        if kind in ("toggle", "led"):
            return v is True
        if kind == "combo":
            if isinstance(v, int) and not isinstance(v, bool) and 0 <= v - ctl["lo"] < len(ctl["choices"]):
                return ctl["choices"][v - ctl["lo"]]
            return None
        if isinstance(v, bool):
            return "true" if v else "false"
        return str(v)


CONNECT_CONTROLLER = "Controller"
CONNECT_BOX = "The box itself"
IPV4_RE = re.compile(r"^\s*(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\s*$")
CGI_ANSWER_RE = re.compile(r"^\s*cb\s*\((.*)\);\s*$", re.S)
DIGITS_RE = re.compile(r"^[0-9]+\Z")


def ipv4(s: Any) -> Optional[str]:
    """An IPv4 address as four numbers 0-255 and nothing else (the only typed value that reaches the box), or None."""
    mt = IPV4_RE.match(s) if isinstance(s, str) else None
    if not mt or any(int(n) > 255 for n in mt.groups()):
        return None
    return ".".join(str(int(n)) for n in mt.groups())


def raw_request(host: str, path: str, body: str, ctype: str) -> bytes:
    """The request exactly as every runtime sends it (one per connection)."""
    b = body.encode("latin-1")
    head = "POST %s HTTP/1.1\r\nHost: %s\r\nContent-Type: %s\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % (path, host, ctype, len(b))
    return head.encode("latin-1") + b


def json_body(verb: str, pairs: List[Any]) -> str:
    return "{" + ",".join(['"comhead":' + json.dumps(verb)] + ["%s:%d" % (json.dumps(k), v) for k, v in pairs]) + "}"


def json_reply(s: Optional[str]) -> Optional[Dict[str, Any]]:
    if not isinstance(s, str) or "{" not in s or "}" not in s:
        return None
    try:
        j = json.loads(s[s.index("{"):s.rindex("}") + 1])
    except ValueError:
        return None
    return j if isinstance(j, dict) else None


def num_text(v: Any) -> str:
    if isinstance(v, float) and v == int(v):
        return "%d" % v
    return str(v)


EMPTY_WORDS = {"USB_DISABLE_PORTS": "None"}


class BoxItself:
    """One box reached on its own address (port 80): its controls, the requests they send, and its readings."""

    itself = True

    def __init__(self, profile: Dict[str, Any], host: str):
        self.p = profile
        self.b = profile["box_itself"]
        self.host = host.strip()
        self.cgi = self.b["api"] == "cgi"
        self.wire = {"port": self.b["port"], "timeout": self.b.get("timeout", 5)}
        self.state: Dict[str, Any] = {}
        self.online: Optional[bool] = None

    def ctls(self) -> List[Dict[str, Any]]:
        """The box's entities: every control but a "keep" key (part of a whole set, no setting of its own: _now)."""
        return [c for c in self.b["ctls"] if c["kind"] != "keep"]

    def names_spec(self) -> Optional[Dict[str, Any]]:
        """A box on its own web port keeps no name of its own: it renames in Home Assistant only (rename.py). Without
        this, kanexpro/boxes failed for any box set up this way and the KanexPro page did not load (1.4.3)."""
        return None

    def request(self, path: str, body: str, ctype: str) -> bytes:
        return raw_request(self.host, path, body, ctype)

    def read_of(self, r: str):
        """(path, body, content type) of one fixed read."""
        if self.cgi:
            return self.b["read_paths"][r], "", "text/plain"
        return self.b["path"], json_body(r, []), "application/json"

    def take_read(self, r: str, code: int, data: Optional[str]) -> bool:
        """A read's answer into the readings. False: not this read's answer (no answer)."""
        if code != 200 or not data:
            return False
        if self.cgi:
            mt = CGI_ANSWER_RE.match(data)
            if not mt:
                return False
            v = mt.group(1).strip()
            self.state[r] = None if ("not defined" in v or (v == "" and r not in EMPTY_WORDS)) else v
            return True
        j = json_reply(data)
        if not j or j.get("comhead") != r:
            return False
        self.state[r] = j
        return True

    def _val(self, c: Dict[str, Any], value: Any):
        """A control's value as it goes out, or ValueError: only a fixed word, a whole number in range, an address, or
        exactly as many digits as the control has (the USB channel: four, 0000 to 9999)."""
        if c.get("digits"):
            n = int(c["digits"])
            if isinstance(value, str) and DIGITS_RE.match(value) and len(value) == n:
                return value
            raise ValueError("%s: exactly %d digits" % (c["label"], n))
        if c.get("ipv4"):
            v = ipv4(value)
            if v is None:
                raise ValueError("%s: an IP address, four numbers 0-255" % c["label"])
            return v
        if c["kind"] == "combo":
            if value in c["choices"]:
                return c["vals"][c["choices"].index(value)]
            raise ValueError("%s: no such choice" % value)
        if c["kind"] == "keep":
            lo, hi = c["range"]
            if isinstance(value, int) and not isinstance(value, bool) and lo <= value <= hi:
                return value
            raise ValueError("%s: %s to %s" % (c["label"], lo, hi))
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("%s: a number" % c["label"])
        n = int(round(float(value)))
        if n < c["min"] or n > c["max"]:
            raise ValueError("%s: %s to %s" % (c["label"], c["min"], c["max"]))
        return n

    def _now(self, c: Dict[str, Any]) -> Any:
        """A control's value as the box last said it (the other keys of a set that sends several), checked as a send."""
        if self.cgi:
            v = self.state.get(c["key"])
        else:
            j = self.state.get(c["read"])
            v = j.get(c["key"]) if isinstance(j, dict) else None
        if v is None:
            return None
        if c["kind"] == "combo":
            return v if v in c["vals"] else None
        return self._val(c, v)

    def set_of(self, ctl: Dict[str, Any], value: Any = None):
        """(path, body, content type, op) of a control's set, or ValueError if that value may not go out."""
        op = self.b["ops"][ctl["op"]]
        mates = {c.get("arg"): c for c in self.b["ctls"] if c.get("op") == ctl["op"]}
        vals = []
        for k in op["Args"]:
            c = mates[k]
            v = self._val(c, value) if c["name"] == ctl["name"] else self._now(c)
            if v is None:
                raise ValueError("%s: the box has not been read yet" % ctl["label"])
            vals.append((k, v))
        if self.cgi:
            return self.b["set"] + op["Event"] + "::".join(str(v) for _, v in vals) + op["Tail"], "", "text/plain", op
        return self.b["path"], json_body(op["Verb"], vals), "application/json", op

    def take_set(self, op: Dict[str, Any], code: int, data: Optional[str]) -> Optional[bool]:
        """True: done; False: the box refused it; None: no answer to it (a reply that is not this verb's)."""
        if code != 200 or not data:
            return None
        if self.cgi:
            return "e_stdout" in data
        j = json_reply(data)
        if not j or j.get("comhead") != op["Verb"]:
            return None
        return j.get("result") == 1

    @staticmethod
    def reads_after(op: Dict[str, Any]) -> List[str]:
        return [op["Read"]] + list(op.get("Also") or [])

    def reading(self, ctl: Dict[str, Any]) -> Any:
        if ctl.get("online"):
            return self.online is True
        r = ctl.get("read")
        if not r:
            return None
        if self.cgi:
            v = self.state.get(ctl["key"])
            if v is None:
                return None
            if ctl["kind"] == "combo":
                return ctl["choices"][ctl["vals"].index(v)] if v in ctl["vals"] else None
            for k, t in ctl.get("words") or []:
                if k == v:
                    return t
            return EMPTY_WORDS.get(r, v) if v == "" else v
        j = self.state.get(r)
        if not isinstance(j, dict):
            return None
        if ctl.get("parts"):
            out = []
            for p in ctl["parts"]:
                if "t" in p:
                    out.append(p["t"])
                    continue
                if j.get(p["k"]) is None:
                    return None
                x = j[p["k"]]
                out.append(next((t for k, t in (p.get("w") or []) if k == x), num_text(x)))
            return "".join(out)
        v = j.get(ctl.get("key"))
        if v is None:
            return None
        if ctl["kind"] == "knob":
            return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        if ctl["kind"] == "combo":
            return ctl["choices"][ctl["vals"].index(v)] if v in ctl["vals"] else None
        return num_text(v)


def make_box(profile: Dict[str, Any], connect: Optional[str], host: str, box_number: Optional[int] = None, role: Optional[str] = None):
    """The box as set up: on its own address (Connect to = The box itself, a profile with that mode) or as before."""
    if profile.get("box_only") or (connect == CONNECT_BOX and profile.get("box_itself")):
        return BoxItself(profile, host)
    return Box(profile, box_number, role)
