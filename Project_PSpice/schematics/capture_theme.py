#!/usr/bin/env python3
"""capture_theme.py - shared capture-style schematic primitives.

Used by the per-experiment ``schematics/create.py`` scripts.  Each script
describes the complete drawing (component positions, wires, junctions,
labels), while the component values / models / names are read automatically
from the experiment's SPICE netlists, matched by component name.

The palette and symbols mirror the PSpice schematic-capture look:
green wires and symbol bodies, blue labels / junction discs / ground /
source symbols, DC sources drawn as 4-plate batteries, SIN/AC sources as
sine-wave circles, no node names, no title and no background grid.

Quick API
---------
    s = Schematic("netlist.cir")
    s.draw("R1", {"1": (0, 0), "2": (3, 0)})      # node -> position
    s.wire((3, 0), (3, 2))
    s.dot((3, 0)); s.ground((0, 0))
    pins = s.bjt("Q1", base=(2, 2), theta=-90)    # returns pin positions
    s.save("out.png")                             # errors if a part was not drawn

For a two-terminal part the call takes a dict mapping each netlist node to
its drawing position (so diode/source polarity follows the netlist node
order automatically) or a (p0, p1) pair for node[0] and node[1] in order.
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field

import schemdraw
import schemdraw.elements as elm
from schemdraw.segments import Segment

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

ELEN = 3.0          # nominal length of a two-terminal symbol (drawing units)


@dataclass(frozen=True)
class Theme:
    name: str = "capture"
    wire: str = "#008000"          # connecting wires
    body: str = "#008000"          # component symbol bodies
    source: str = "#0000ff"        # V/I/B source symbols
    pin: str = "#008000"           # colour of symbol lead stubs
    marks: str = "#008000"         # +/- marks on voltage sources
    text: str = "#0000ff"          # part labels / captions
    node_text: str = "#0000ff"
    dot: str = "#0000ff"           # junction discs
    ground: str = "#0000ff"
    dot_radius: float = 0.1
    lw: float = 0.6
    fontsize: float = 14
    fonts: tuple = ("Liberation Sans", "Arial", "Helvetica", "DejaVu Sans")
    grid: str = None               # dotted background grid colour (None -> white)
    grid_pitch: float = 0.5
    split_labels: bool = True      # name above a horizontal part, value below
    ac_symbols: bool = True        # sine / pulse symbol for AC, SIN and PULSE sources
    dc_battery: bool = True        # 4-plate battery symbol for DC voltage sources
    lead: float = 0.5              # fixed lead length on each side of a symbol
    units: bool = False            # append Ohm / F / H to R, C, L values
    dpi: int = 176


CAPTURE = Theme()

_PREFIX = {"meg": "M", "mil": "mil", "t": "T", "g": "G", "k": "k", "m": "m",
           "u": "µ", "n": "n", "p": "p", "f": "f", "a": "a"}
_UNIT = {"R": "Ω", "C": "F", "L": "H"}
_NUM = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?"
_VALUE_RE = re.compile(rf"^({_NUM})(meg|mil|[tgkmunpfa])?([a-z]*)$", re.IGNORECASE)
_SIGNAL_RE = re.compile(r"\b(ac|sin|pulse|pwl|exp|sffm|am)\b", re.I)

GROUND_NAMES = {"0", "gnd", "gnd!"}


def norm_node(node):
    """Canonical node key: every ground alias becomes '0', everything lower-case."""
    node = str(node).strip()
    return "0" if node.lower() in GROUND_NAMES else node.lower()


def is_ground(node):
    return str(node).strip().lower() in GROUND_NAMES


# ---------------------------------------------------------------------------
# Netlist reader
# ---------------------------------------------------------------------------

@dataclass
class Part:
    name: str
    kind: str                      # upper-case first letter of the name
    nodes: list
    value: str = ""
    model: str = ""


@dataclass
class Netlist:
    title: str = ""
    parts: list = field(default_factory=list)
    models: dict = field(default_factory=dict)    # model name (lower) -> TYPE (upper)
    warnings: list = field(default_factory=list)

    def part(self, name):
        """Case-insensitive lookup of a part by name."""
        target = name.lower()
        for p in self.parts:
            if p.name.lower() == target:
                return p
        names = ", ".join(p.name for p in self.parts)
        raise KeyError(f"{name!r} is not in the netlist (have: {names})")

    def has(self, name):
        try:
            self.part(name)
            return True
        except KeyError:
            return False


def _logical_lines(text):
    """Strip comments and join '+' continuation lines."""
    out = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.lstrip().startswith("*"):
            continue
        line = re.split(r"\s;|\s\$|;", line, maxsplit=1)[0].rstrip()
        if not line.strip():
            continue
        if line.lstrip().startswith("+") and out:
            out[-1] += " " + line.lstrip()[1:].strip()
        else:
            out.append(line.strip())
    return out


def _value_like(tok):
    return bool(_VALUE_RE.match(tok)) or tok.startswith("{") or "=" in tok


def _parse_element(line, models):
    raw = line.split()
    if not raw or not re.match(r"^[A-Za-z]", raw[0]):
        return None
    kind = raw[0][0].upper()
    # Behavioural source: Bname n+ n- <expression...>
    if kind == "B" and len(raw) >= 4:
        return Part(raw[0], "B", raw[1:3], value=" ".join(raw[3:]))

    flat = re.sub(r"\(([^)]*)\)", lambda m: "(" + m.group(1).replace(" ", ",") + ")", line)
    tok = flat.split()
    name, t = tok[0], tok[1:]
    t = [x.replace(",", " ") if x.startswith(("SIN(", "PULSE(", "PWL(", "EXP(", "sin(",
                                                "pulse(", "pwl(", "exp("))
         else x for x in t]

    if kind in "RCL":
        if len(t) >= 3 and _value_like(t[2]):
            return Part(name, kind, t[:2], value=t[2])
    elif kind in "VI":
        if len(t) >= 2:
            return Part(name, kind, t[:2], value=" ".join(t[2:]))
    elif kind == "D":
        if len(t) >= 3:
            return Part(name, kind, t[:2], model=t[2])
    elif kind == "Q":
        if len(t) >= 4:
            if len(t) >= 5 and t[4].lower() in models and t[3].lower() not in models:
                return Part(name, kind, t[:3], model=t[4])      # 4-node form
            return Part(name, kind, t[:3], model=t[3])
    elif kind == "M":
        if len(t) >= 5:
            return Part(name, kind, t[:4], model=t[4])
    elif kind in "EG":
        if len(t) >= 5:
            return Part(name, kind, t[:2], value=t[4])
    elif kind in "FH":
        if len(t) >= 4:
            return Part(name, kind, t[:2], value=t[3])
    elif kind == "X":
        pos = [x for x in t if "=" not in x]
        if len(pos) >= 2:
            return Part(name, kind, pos[:-1], model=pos[-1])
    return None


def parse_netlist(text, first_line="auto"):
    net = Netlist()
    raw_lines = text.splitlines()
    title_line = None
    if raw_lines and first_line != "element":
        first = raw_lines[0].strip()
        if first_line == "title":
            title_line = first
        elif first.startswith("*"):
            title_line = first.lstrip("* ").strip()
        elif first and not first.startswith("."):
            toks = first.split()
            kind0 = toks[0][0].upper()
            plausible_name = bool(re.search(r"\d", toks[0])) or \
                (len(toks[0]) <= 4 and kind0 in "RCLVI")
            comp = _parse_element(first, {})
            strict = comp is not None and plausible_name and all(
                re.fullmatch(r"[\w!#.+\-]+", n) for n in comp.nodes)
            if strict and kind0 in "VI" and len(toks) < 4:
                strict = False
            if not strict:
                title_line = first
        if title_line is not None:
            raw_lines = raw_lines[1:]
            net.title = title_line

    lines = _logical_lines("\n".join(raw_lines))

    for ln in lines:
        m = re.match(r"^\.model\s+(\S+)\s+([A-Za-z0-9_]+)", ln, re.IGNORECASE)
        if m:
            net.models[m.group(1).lower()] = m.group(2).upper()

    depth = 0
    for ln in lines:
        low = ln.lower()
        if low.startswith(".subckt"):
            depth += 1
            continue
        if low.startswith(".ends"):
            depth = max(0, depth - 1)
            continue
        if depth:
            continue
        if low.startswith(".end") and not low.startswith(".ends"):
            break
        if ln.startswith("."):
            continue
        comp = _parse_element(ln, net.models)
        if comp is None:
            net.warnings.append(f"Skipped unsupported/unparsable line: {ln!r}")
        else:
            net.parts.append(comp)
    return net


def read_netlist(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return parse_netlist(fh.read())


# ---------------------------------------------------------------------------
# Label formatting
# ---------------------------------------------------------------------------

def fmt_value(value, unit):
    m = _VALUE_RE.match(value)
    if not m:
        return value
    number, prefix, rest = m.groups()
    if rest:                                   # user already wrote units, e.g. 10uF
        return value.replace("u", "µ") if value[-1:].isalpha() else value
    return number + _PREFIX.get((prefix or "").lower(), "") + unit


def _eng(number):
    x = float(number)
    if x == 0 or abs(x) >= 1:
        return number
    for scale, pre in ((1e-3, "m"), (1e-6, "u"), (1e-9, "n")):
        if abs(x) >= scale * 0.9999:
            return f"{x / scale:.6g}{pre}"
    return number


def fmt_source(spec, unit):
    spec = spec.strip()
    spec = re.sub(r"^(?i:dc)\s+", "", spec)
    first = spec.split()[0] if spec else ""
    if unit == "A" and re.fullmatch(_NUM, first, re.IGNORECASE):
        first_new = _eng(first)
        spec = first_new + spec[len(first):]
        first = first_new
    if _VALUE_RE.match(first):
        spec = fmt_value(first, unit) + spec[len(first):]
    return spec if len(spec) <= 26 else spec[:25] + "…"


def _source_family(part):
    """'sin' / 'pulse' / 'dc' for voltage sources (drives the symbol choice)."""
    spec = part.value.lower()
    if re.search(r"\b(sin|ac)\b", spec):
        return "sin"
    if re.search(r"\bpulse\b", spec):
        return "pulse"
    return "dc"


def part_label(part, theme):
    """Two-line label text (name + value/model) for a part."""
    if part.kind in "RCL":
        value = fmt_value(part.value, _UNIT[part.kind]) if theme.units else part.value
        return f"{part.name}\n{value}"
    if part.kind == "V":
        if theme.ac_symbols and _source_family(part) != "dc":
            return part.name                       # AC source symbol says it all
        return f"{part.name}\n{fmt_source(part.value, 'V')}".rstrip()
    if part.kind == "I":
        return f"{part.name}\n{fmt_source(part.value, 'A')}".rstrip()
    if part.kind == "D":
        return f"{part.name}\n{part.model}".rstrip()
    if part.kind == "B":
        return f"{part.name}\n{part.value}".rstrip()
    return f"{part.name}\n{part.value}".rstrip()


# ---------------------------------------------------------------------------
# Capture-theme symbols
# ---------------------------------------------------------------------------

class SineSource(elm.Source):
    """Source circle holding one small sine cycle (flatter than elm.SourceSin)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        pts = []
        for i in range(41):                # time axis runs across the element
            s = -0.3 + 0.6 * i / 40
            pts.append((0.5 + 0.14 * math.sin(2 * math.pi * s / 0.6), -s))
        self.segments.append(Segment(pts))


class BatterySource(elm.Element2Term):
    """DC voltage source drawn like the capture tool: long, short, long, short
    plates (long plate = + end) on a 2.0-unit symbol."""
    symbol_len = 2.0
    own_leads = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        b = 0.6
        self.segments.append(Segment([(0, 0), (math.nan, math.nan), (b, 0)]))
        self.segments.append(Segment([(0, 0), (0.1, 0)]))
        for x, half in ((0.1, 0.25), (0.3, 0.5), (0.45, 0.25), (b, 0.5)):
            self.segments.append(Segment([(x, half), (x, -half)]))


class CaptureBjt(elm.Element):
    """BJT drawn like the capture tool (no circle, wide base bar, open arrowhead).

    Home orientation (rotate by multiples of 90 degrees, never mirror):

            C ----\\      /---- E
                   \\____/
                   ------
                     |
                     B

    Anchors with the base pin at the origin: base (0, 0), collector (-1, 1),
    emitter (1, 1).  NPN and PNP differ only in the emitter arrow.
    """
    pnp = False
    _element_defaults = {"lblloc": "rgt"}

    def __init__(self, *, lead_color=None, **kwargs):
        super().__init__(**kwargs)
        self.elmparams["ilabel"] = "right"
        bar_y, half = 0.5, 0.5
        x0, x1, pin_x, pin_y = 0.25, 0.5, 1.0, 1.0
        self.segments.append(Segment([(0, 0), (0, bar_y)], color=lead_color))
        self.segments.append(Segment([(-half, bar_y), (half, bar_y)]))
        for sgn in (-1, 1):
            self.segments.append(Segment([(sgn * x0, bar_y), (sgn * x1, pin_y)]))
            self.segments.append(Segment([(sgn * x1, pin_y), (sgn * pin_x, pin_y)],
                                         color=lead_color))
        a, b = (x0, bar_y), (x1, pin_y)
        n = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
        if self.pnp:
            tip, back = (a[0] + 0.11 * ux, a[1] + 0.11 * uy), (ux, uy)
        else:
            tip, back = (b[0] - 0.11 * ux, b[1] - 0.11 * uy), (-ux, -uy)
        for ang in (math.radians(18.5), -math.radians(18.5)):
            c, sn = math.cos(ang), math.sin(ang)
            bx, by = back[0] * c - back[1] * sn, back[0] * sn + back[1] * c
            self.segments.append(Segment([tip, (tip[0] + 0.345 * bx, tip[1] + 0.345 * by)]))
        self.anchors["base"] = (0, 0)
        self.anchors["collector"] = (-pin_x, pin_y)
        self.anchors["emitter"] = (pin_x, pin_y)
        self.anchors["center"] = (0, bar_y)


class CaptureBjtNpn(CaptureBjt):
    pnp = False


class CaptureBjtPnp(CaptureBjt):
    pnp = True


def _pick_font(names):
    if not names:
        return None
    try:
        from matplotlib import font_manager as fm
        have = {f.name for f in fm.fontManager.ttflist}
    except Exception:
        return None
    return next((n for n in names if n in have), None)


_LEADS = {}


def _lead_length(cls):
    """Length of the plain lead on each side of a symbol body at length ELEN."""
    if cls not in _LEADS:
        try:
            probe = schemdraw.Drawing(show=False)
            e = cls().right().at((0, 0)).length(ELEN)
            probe += e
            lead = -float(e.segments[0].path[0][0])
            _LEADS[cls] = lead if 0.05 < lead < ELEN / 2 else None
        except Exception:
            _LEADS[cls] = None
    return _LEADS[cls]


def _element_class(part, theme):
    k = part.kind
    if k == "R":
        return elm.Resistor
    if k == "C":
        return elm.Capacitor
    if k == "L":
        return elm.Inductor2
    if k == "V":
        if theme.ac_symbols:
            fam = _source_family(part)
            if fam == "sin":
                return SineSource
            if fam == "pulse":
                return elm.SourcePulse
            return BatterySource if theme.dc_battery else elm.SourceV
        return elm.SourceV
    if k == "I":
        return elm.SourceI
    if k == "D":
        return elm.Diode
    if k == "B":
        return elm.SourceControlledV
    if k in "EH":
        return elm.SourceControlledV
    if k in "FG":
        return elm.SourceControlledI
    raise ValueError(f"no symbol for part kind {k!r}")


def _logical_start_is_first(kind):
    """Whether the element's start anchor is SPICE node[0].
    V/E/H/B sources have their + terminal at the element's end, so their start
    is node[1]; R/C/L/D/I/G/F start at node[0]."""
    return kind not in "VEHB"


def place(cls, a, b, labels=(), color=None, lead_color=None, **kw):
    """Axis-aligned element from a to b (explicit direction and length because
    schemdraw sources ignore .to())."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    e = cls(**kw).at(a)
    if abs(dx) > abs(dy):
        e = e.right() if dx > 0 else e.left()
    else:
        e = e.up() if dy > 0 else e.down()
    e = e.length(length)
    if color:
        e = e.color(color)
    if lead_color:
        nlead = 2 if cls is BatterySource else 1
        for seg in e.segments[:nlead]:
            seg.color = lead_color
    for text, loc, lcolor in labels:
        opts = {"loc": loc}
        if lcolor:
            opts["color"] = lcolor
        e = e.label(text, **opts)
    return e


# ---------------------------------------------------------------------------
# Schematic canvas
# ---------------------------------------------------------------------------

class Schematic:
    """Explicit capture-style schematic drawing bound to a netlist.

    Parameters
    ----------
    netlist : path or Netlist instance
    theme : Theme (default CAPTURE)
    """

    def __init__(self, netlist, theme=None):
        self.netlist = read_netlist(netlist) if isinstance(netlist, (str, os.PathLike)) else netlist
        self.t = theme or CAPTURE
        self.d = schemdraw.Drawing(show=False)
        cfg = dict(unit=3, fontsize=self.t.fontsize, lw=self.t.lw)
        font = _pick_font(self.t.fonts)
        if font:
            cfg["font"] = font
        self.d.config(**cfg)
        self._texts = []                      # exact-position text, drawn in save()
        self.drawn = set()                    # lower-case names drawn so far

    # -- lookup / bookkeeping ------------------------------------------------
    def part(self, name):
        return self.netlist.part(name)

    def _mark_drawn(self, part):
        self.drawn.add(part.name.lower())

    # -- drawing primitives --------------------------------------------------
    def line(self, a, b):
        if abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9:
            return
        self.d += elm.Line().at(a).to(b).color(self.t.wire)

    def wire(self, a, b):
        self.line(a, b)

    def wire_path(self, pts):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b)

    def dot(self, p):
        self.d += elm.Dot(radius=self.t.dot_radius).at(p).color(self.t.dot)

    def open_terminal(self, p):
        self.d += elm.Dot(open=True).at(p).color(self.t.dot)

    def ground(self, p):
        self.d += elm.Ground().at(p).color(self.t.ground)

    def text(self, text, x, y, *, color=None, ha="center", size=None, rotation=0):
        """Free text positioned with (x, y) at the vertical centre."""
        self._texts.append(dict(x=x, y=y, text=text, color=color or self.t.text,
                                ha=ha, size=size or self.t.fontsize,
                                rotation=rotation))

    # -- two-terminal parts --------------------------------------------------
    def _symbol_len(self, cls):
        if hasattr(cls, "symbol_len"):
            return cls.symbol_len
        lead = _lead_length(cls)
        if self.t.lead is None or lead is None:
            return ELEN
        return (ELEN - 2 * lead) + 2 * self.t.lead

    def _body_color(self, part):
        return self.t.source if part.kind in "VIB" else self.t.body

    def _label_text(self, part):
        return part_label(part, self.t)

    def _labels(self, part, cls, horizontal):
        if cls is BatterySource:
            return []
        text = self._label_text(part)
        if horizontal and self.t.split_labels and "\n" in text:
            name, rest = text.split("\n", 1)
            return [(name, "top", self.t.text), (rest, "bottom", self.t.text)]
        return [(text, "top" if horizontal else "bottom", self.t.text)]

    def _battery_extras(self, part, p_from, p_to, ux, uy):
        T, B = p_to, p_from                        # + end, - end
        left = (-uy, ux)
        col = self.t.marks or self.t.text
        lw = max(self.t.lw * 1.6, 1.0)

        def at(base, along, side):
            return (base[0] + ux * along + left[0] * side,
                    base[1] + uy * along + left[1] * side)

        def stroke(a, b):
            self.d += elm.Line().at(a).to(b).color(col).linewidth(lw)

        px, py = at(T, -0.25, 0.30)
        stroke((px - 0.07, py), (px + 0.07, py))
        stroke((px, py - 0.07), (px, py + 0.07))
        mx, my = at(B, 0.24, 0.25)
        stroke((mx - 0.033, my), (mx + 0.033, my))

        name = part.name
        value = fmt_source(part.value, "V")
        if abs(uy) >= abs(ux):                     # vertical: name right, value left
            for text, along, side in ((name, -0.21, -0.456), (value, -0.76, 0.811)):
                if not text:
                    continue
                x, y = at(T, along, side)
                self._texts.append(dict(x=x, y=y, text=text, color=self.t.text,
                                        ha="left" if left[0] * side > 0 else "right",
                                        size=self.t.fontsize))
        else:                                      # horizontal: name/value above/below
            cx, cy = (T[0] + B[0]) / 2, (T[1] + B[1]) / 2
            for text, side in ((name, -0.7), (value, 0.7)):
                if text:
                    self._texts.append(dict(x=cx + left[0] * side, y=cy + left[1] * side,
                                            text=text, color=self.t.text, ha="center",
                                            size=self.t.fontsize))

    def _decorate(self, part, cls, p_from, p_to):
        length = math.hypot(p_to[0] - p_from[0], p_to[1] - p_from[1])
        ux, uy = (p_to[0] - p_from[0]) / length, (p_to[1] - p_from[1]) / length
        if cls is BatterySource:
            self._battery_extras(part, p_from, p_to, ux, uy)
            return
        lead = _lead_length(cls)
        if self.t.pin and lead and part.kind not in "VI" and self.t.pin != self.t.body:
            lead = self.t.lead if self.t.lead is not None else lead
            for a, sgn in ((p_from, 1), (p_to, -1)):
                b = (a[0] + sgn * ux * lead, a[1] + sgn * uy * lead)
                self.d += elm.Line().at(a).to(b).color(self.t.pin)
        if self.t.ac_symbols and part.kind == "V" and cls is not BatterySource:
            cx, cy = (p_from[0] + p_to[0]) / 2, (p_from[1] + p_to[1]) / 2
            col = self.t.marks or self.t.text
            lw = max(self.t.lw * 1.6, 1.0)
            for sign, off in (("+", 0.33), ("-", -0.33)):
                mx, my = cx + ux * off, cy + uy * off
                arms = [((mx - 0.08, my), (mx + 0.08, my))]
                if sign == "+":
                    arms.append(((mx, my - 0.08), (mx, my + 0.08)))
                else:
                    arms = [((mx - 0.06, my), (mx + 0.06, my))]
                for a, b in arms:
                    self.d += elm.Line().at(a).to(b).color(col).linewidth(lw)

    def _draw_two_terminal(self, part, p_first, p_second, *, label=True, center=None):
        cls = _element_class(part, self.t)
        total = math.hypot(p_second[0] - p_first[0], p_second[1] - p_first[1])
        if total < 1e-9:
            raise ValueError(f"{part.name}: zero-length span in layout")
        ux = (p_second[0] - p_first[0]) / total
        uy = (p_second[1] - p_first[1]) / total
        length = self._symbol_len(cls)
        if total < length - 1e-6:
            raise ValueError(f"{part.name}: {total:.2f}-unit span is shorter than "
                             f"its {length:.2f}-unit symbol")
        t_mid = total / 2 if center is None else \
            (center[0] - p_first[0]) * ux + (center[1] - p_first[1]) * uy
        a = (p_first[0] + ux * (t_mid - length / 2), p_first[1] + uy * (t_mid - length / 2))
        b = (p_first[0] + ux * (t_mid + length / 2), p_first[1] + uy * (t_mid + length / 2))
        start_at_first = _logical_start_is_first(part.kind)
        p_from, p_to = (a, b) if start_at_first else (b, a)
        self.line(p_first, a)
        self.line(b, p_second)
        lead_color = self.t.pin if (part.kind in "VI" and self.t.pin) else None
        labels = self._labels(part, cls, abs(uy) < 1e-9) if label else []
        self.d += place(cls, p_from, p_to, labels, self._body_color(part),
                        lead_color=lead_color)
        self._decorate(part, cls, p_from, p_to)
        self._mark_drawn(part)

    def draw(self, name, nodes, *, label=True, center=None):
        """Draw two-terminal part `name` between the given node positions.

        nodes   dict mapping each netlist node name (str) to a drawing point,
                e.g. {"1": (0, 0), "2": (3, 0)}, or a (p0, p1) pair in
                netlist node order.  The symbol orientation, value and model
                come from the netlist entry.
        center  optional point at which to centre the symbol inside its span.
        """
        part = self.part(name)
        if len(part.nodes) != 2:
            raise ValueError(f"{part.name}: draw() expects a two-terminal part, "
                             f"got {len(part.nodes)} nodes")
        if isinstance(nodes, dict):
            nmap = {norm_node(k): tuple(v) for k, v in nodes.items()}
            try:
                p0 = nmap[norm_node(part.nodes[0])]
                p1 = nmap[norm_node(part.nodes[1])]
            except KeyError as exc:
                raise ValueError(
                    f"{part.name}: missing position for node {exc.args[0]!r} "
                    f"(part nodes: {part.nodes})") from None
        else:
            p0, p1 = tuple(nodes[0]), tuple(nodes[1])
        self._draw_two_terminal(part, p0, p1, label=label, center=center)

    # -- transistors ---------------------------------------------------------
    def bjt(self, name, base, theta=0.0, *, label=True, label_pos=None, halign="left"):
        """Draw BJT `name` with its base pin at `base`, rotated by `theta`
        (0 = base down, collector left, emitter right; +90 = base right;
        -90 = base left).  Returns {'base': ..., 'collector': ..., 'emitter': ...}
        in drawing coordinates.  The NPN/PNP symbol comes from the netlist model."""
        part = self.part(name)
        if part.kind != "Q":
            raise ValueError(f"{part.name}: bjt() expects a Q part, got {part.kind!r}")
        mtype = self.netlist.models.get(part.model.lower(), "")
        pnp = "PNP" in mtype or (not mtype and "pnp" in part.model.lower())
        cls = CaptureBjtPnp if pnp else CaptureBjtNpn
        lead = self.t.pin if self.t.pin and self.t.pin != self.t.body else None
        e = cls(lead_color=lead).at(base).theta(theta).color(self.t.body)
        self.d += e
        pos = {k: (float(v[0]), float(v[1])) for k, v in e.absanchors.items()
               if k in ("base", "collector", "emitter")}
        if label:
            caption = f"{part.name}\n{part.model}".strip()
            if label_pos is None:
                right = max(p[0] for p in pos.values())
                mid = (min(p[1] for p in pos.values()) + max(p[1] for p in pos.values())) / 2
                label_pos = (right + 0.9, mid)
            self.d += elm.Label().at(label_pos).label(
                caption, fontsize=self.t.fontsize - 1, color=self.t.text, halign=halign)
        self._mark_drawn(part)
        return pos

    # -- final checks / output ----------------------------------------------
    def assert_complete(self):
        missing = [p.name for p in self.netlist.parts if p.name.lower() not in self.drawn]
        if missing:
            raise RuntimeError("netlist parts not drawn in the layout: " + ", ".join(missing))

    def save(self, path, dpi=None, show=False, strict=True):
        if strict:
            self.assert_complete()
        dpi = dpi or self.t.dpi
        fig = self.d.draw(show=False)
        ax, f = fig.ax, fig.getfig()
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        per_unit = f.get_size_inches()[0] / (x1 - x0)

        if self._texts:
            kw = {}
            font = _pick_font(self.t.fonts)
            if font:
                kw["family"] = font
            arts = []
            for t in self._texts:
                size = t.get("size") or self.t.fontsize
                rot = t.get("rotation", 0)
                if rot:
                    arts.append(ax.text(t["x"], t["y"], t["text"], ha="center",
                                        va="center", rotation=rot, fontsize=size,
                                        color=t["color"], **kw))
                else:
                    cap = 0.716 * size / 72 / per_unit
                    arts.append(ax.text(t["x"], t["y"] - cap / 2, t["text"], ha=t["ha"],
                                        va="baseline", fontsize=size, color=t["color"], **kw))
            f.canvas.draw()
            inv, rend = ax.transData.inverted(), f.canvas.get_renderer()
            for a in arts:
                bb = a.get_window_extent(rend)
                (bx0, by0), (bx1, by1) = inv.transform((bb.x0, bb.y0)), inv.transform((bb.x1, bb.y1))
                x0, x1 = min(x0, bx0), max(x1, bx1)
                y0, y1 = min(y0, by0), max(y1, by1)
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            f.set_size_inches((x1 - x0) * per_unit, (y1 - y0) * per_unit)

        pad = self.t.grid_pitch
        x0, x1, y0, y1 = x0 - pad, x1 + pad, y0 - pad, y1 + pad
        f.set_size_inches((x1 - x0) * per_unit, (y1 - y0) * per_unit)
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)

        if self.t.grid:
            import numpy as np
            p = self.t.grid_pitch
            gx = np.arange(math.ceil(x0 / p), math.floor(x1 / p) + 1) * p
            gy = np.arange(math.ceil(y0 / p), math.floor(y1 / p) + 1) * p
            X, Y = np.meshgrid(gx, gy)
            ax.plot(X.ravel(), Y.ravel(), linestyle="none", marker=",",
                    color=self.t.grid, zorder=0)
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
        f.subplots_adjust(0, 0, 1, 1)
        f.savefig(path, bbox_inches="tight", pad_inches=0, dpi=dpi, transparent=False,
                  facecolor="white", bbox_extra_artists=ax.get_default_bbox_extra_artists())
        if show:
            import matplotlib.pyplot as plt
            plt.show()
        return path
