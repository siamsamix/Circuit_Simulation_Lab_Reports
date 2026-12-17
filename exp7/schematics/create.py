#!/usr/bin/env python3
"""Draw every exp7 BJT-characteristic schematic in capture style.

Textbook layouts for the common-base, common-emitter and common-collector
circuits (NPN and PNP).  The company geometry is fixed here; component
values, transistor models (NPN/PNP symbol) and source polarities come from
../netlist/<name>.cir, matched by component name and netlist node order.

Usage:  ../../spice/bin/python3 create.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST_DIR = HERE.parent / "netlist"
sys.path.insert(0, str(ROOT))

from capture_theme import Schematic   # noqa: E402


def draw_cb(s):
    """Common base: base grounded at the bottom, collector on the left with
    RC + VCC, emitter on the right with RE + VEE."""
    assert s.part("Q1").nodes == ["c", "0", "e"], s.part("Q1").nodes
    xl, xr, y, yb = -7.0, 7.0, 4.0, 0.0

    pins = s.bjt("Q1", base=(0.0, 3.0), theta=0, label_pos=(0.0, 5.4),
                 halign="center")
    s.draw("RC", {"c": pins["collector"], "ncs": (xl, y)})
    s.draw("VCC", {"ncs": (xl, y), "0": (xl, yb)})
    s.draw("RE", {"e": pins["emitter"], "nes": (xr, y)})
    s.draw("VEE", {"nes": (xr, y), "0": (xr, yb)})

    s.wire(pins["base"], (0.0, yb))
    s.wire((xl, yb), (xr, yb))
    s.dot((0.0, yb))
    s.ground((0.0, yb))


def draw_ce(s):
    """Common emitter: emitter grounded at the bottom, base on the left with
    RB + VBB, collector on the right/top with RC and the collector supply
    (VCC, or the behavioural source BVCE with its isolated index source VK)."""
    assert s.part("Q1").nodes == ["c", "b", "0"], s.part("Q1").nodes
    x_left, x_right, x_vk = -5.0, 6.0, 14.0
    y_base, y_coll, y_emit, yb = 4.0, 5.0, 3.0, 0.0
    has_bvce = s.netlist.has("BVCE")

    pins = s.bjt("Q1", base=(0.0, y_base), theta=-90, label_pos=(1.35, 3.25))
    s.draw("RB", {"b": pins["base"], "nbs": (x_left, y_base)})
    s.draw("VBB", {"nbs": (x_left, y_base), "0": (x_left, yb)})
    s.draw("RC", {"c": pins["collector"], "ncs": (x_right, y_coll)})

    if has_bvce:
        s.draw("BVCE", {"ncs": (x_right, y_coll), "0": (x_right, yb)})
        s.draw("VK", {"k": (x_vk, y_base), "0": (x_vk, yb)})
        s.open_terminal((x_vk, y_base))
        s.wire((x_left, yb), (x_vk, yb))
        s.dot((x_right, yb))
    else:
        s.draw("VCC", {"ncs": (x_right, y_coll), "0": (x_right, yb)})
        s.wire((x_left, yb), (x_right, yb))

    s.wire(pins["emitter"], (pins["emitter"][0], yb))
    s.dot((pins["emitter"][0], yb))
    s.ground((pins["emitter"][0], yb))


def draw_cc(s):
    """Common collector: collector grounded at the bottom, emitter on the
    left/top with RE + VEE, base on the right with RB + VBB."""
    assert s.part("Q1").nodes == ["0", "b", "e"], s.part("Q1").nodes
    x_left, x_right, x_base = -4.0, 7.0, 2.0
    y_base, y_emit, yb = 4.0, 5.0, 0.0

    pins = s.bjt("Q1", base=(x_base, y_base), theta=90, label_pos=(2.6, 2.4))
    s.draw("RE", {"e": pins["emitter"], "nes": (x_left, y_emit)})
    s.draw("VEE", {"nes": (x_left, y_emit), "0": (x_left, yb)})
    s.draw("RB", {"b": pins["base"], "nbs": (x_right, y_base)})
    s.draw("VBB", {"nbs": (x_right, y_base), "0": (x_right, yb)})

    s.wire(pins["collector"], (pins["collector"][0], yb))
    s.wire((x_left, yb), (x_right, yb))
    s.dot((pins["collector"][0], yb))
    s.ground((pins["collector"][0], yb))


def draw_netlist(path):
    s = Schematic(path)
    name = path.stem
    if name.startswith("cb_"):
        draw_cb(s)
    elif name.startswith("cc_"):
        draw_cc(s)
    elif name.startswith("ce_"):
        draw_ce(s)
    else:
        raise SystemExit(f"No layout rule for {path.name}")
    out = HERE / f"{name}.png"
    s.save(out, dpi=300)
    print(f"Wrote {out.name}  ({len(s.netlist.parts)} components)")
    for warning in s.netlist.warnings:
        print("warning:", warning, file=sys.stderr)


def main():
    netlists = sorted(NETLIST_DIR.glob("*.cir"))
    if not netlists:
        raise SystemExit(f"No .cir netlists in {NETLIST_DIR}")
    for path in netlists:
        draw_netlist(path)


if __name__ == "__main__":
    main()
