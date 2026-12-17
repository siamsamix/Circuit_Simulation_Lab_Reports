#!/usr/bin/env python3
"""Draw every exp5 diode-clipper schematic in capture style.

The layout of each circuit family is fixed in this file; component values,
models and names are read from ../netlist/<name>.cir, so editing a netlist
updates the drawing on the next run.

Usage:  ../../spice/bin/python3 create.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST_DIR = HERE.parent / "netlist"
sys.path.insert(0, str(ROOT))

from capture_theme import Schematic   # noqa: E402

# Standard clipper geometry: source on the left, clipper/load on the right.
X_LEFT, X_RIGHT = 0.0, 8.0
Y_TOP, Y_MID, Y_BOT = 6.0, 3.0, 0.0


def draw_standard(s, kind):
    """One-stage clipper: series (diode in the top rail) or shunt (diode on
    the right branch).  A bias source V2, when present in the netlist, is
    placed under the diode / load on the right branch."""
    has_bias = s.netlist.has("V2")
    bottom = (X_RIGHT, Y_BOT)

    # Signal source V1 between node 1 (top) and ground (bottom).
    s.draw("V1", {"1": (X_LEFT, Y_TOP), "0": (X_LEFT, Y_BOT)})

    if kind == "series":
        # Diode D1 in the top rail node 1 -> node 2.
        s.draw("D1", {"1": (X_LEFT, Y_TOP), "2": (X_RIGHT, Y_TOP)})
        if has_bias:
            s.draw("RL", {"2": (X_RIGHT, Y_TOP), "3": (X_RIGHT, Y_MID)})
            s.draw("V2", {"3": (X_RIGHT, Y_MID), "0": bottom})
        else:
            s.draw("RL", {"2": (X_RIGHT, Y_TOP), "0": bottom})
    else:  # shunt
        # Series resistor R1 in the top rail node 1 -> node 2.
        s.draw("R1", {"1": (X_LEFT, Y_TOP), "2": (X_RIGHT, Y_TOP)})
        if has_bias:
            s.draw("D1", {"2": (X_RIGHT, Y_TOP), "3": (X_RIGHT, Y_MID)})
            s.draw("V2", {"3": (X_RIGHT, Y_MID), "0": bottom})
        else:
            s.draw("D1", {"2": (X_RIGHT, Y_TOP), "0": bottom})

    # Bottom return wire and ground reference at the source.
    s.wire((X_LEFT, Y_BOT), (X_RIGHT, Y_BOT))
    s.dot((X_LEFT, Y_BOT))
    s.ground((X_LEFT, Y_BOT))


def draw_dual(s):
    """Two-stage series clipper (series_dual*): V1 on the left, D1/D2 in the
    top rail meeting at node 4, with R1/R2 legs on the middle and right."""
    xl, xm, xr = 0.0, 4.0, 8.0
    yt, ym, yb = 6.0, 3.0, 0.0

    s.draw("V1", {"1": (xl, yt), "0": (xl, yb)})
    s.draw("D1", {"1": (xl, yt), "4": (xm, yt)})
    s.draw("D2", {"2": (xr, yt), "4": (xm, yt)})

    if s.netlist.has("V2"):
        s.draw("R1", {"4": (xm, yt), "3": (xm, ym)})
        s.draw("V2", {"0": (xm, yb), "3": (xm, ym)})
        s.draw("R2", {"2": (xr, yt), "5": (xr, ym)})
        s.draw("V3", {"5": (xr, ym), "0": (xr, yb)})
    else:
        s.draw("R1", {"4": (xm, yt), "0": (xm, yb)})
        s.draw("R2", {"2": (xr, yt), "0": (xr, yb)})

    s.wire((xl, yb), (xr, yb))
    s.dot((xl, yb))
    s.dot((xm, yt))
    s.dot((xm, yb))
    s.ground((xl, yb))


def draw_netlist(path):
    s = Schematic(path)
    name = path.stem
    if name.startswith("series_dual"):
        draw_dual(s)
    elif name.startswith("series"):
        draw_standard(s, "series")
    elif name.startswith("shunt"):
        draw_standard(s, "shunt")
    else:
        raise SystemExit(f"No layout rule for {path.name}")
    out = HERE / f"{name}.png"
    s.save(out)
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
