#!/usr/bin/env python3
"""Draw every exp6 diode-clamper schematic in capture style.

The layout is fixed in this file; component values, diode models and source
values are read from ../netlist/<name>.cir on each run.

Usage:  ../../spice/bin/python3 create.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST_DIR = HERE.parent / "netlist"
sys.path.insert(0, str(ROOT))

from capture_theme import Schematic   # noqa: E402

# Clamper geometry: source on the left, series capacitor in the top rail,
# diode (+ optional bias source) branch in the middle, load on the right.
X_SRC, X_DIODE, X_LOAD = 0.0, 6.0, 9.0
Y_TOP, Y_MID, Y_BOT = 6.0, 3.0, 0.0


def draw_clamper(s):
    has_bias = s.netlist.has("V2")

    # Source V1 between node 1 (top) and ground (bottom).
    s.draw("V1", {"1": (X_SRC, Y_TOP), "0": (X_SRC, Y_BOT)})

    # Coupling capacitor C1 between node 1 and output node 2.
    s.draw("C1", {"1": (X_SRC, Y_TOP), "2": (X_DIODE, Y_TOP)})

    # Diode branch from node 2 down to ground, with bias V2 in series when present.
    if has_bias:
        s.draw("D1", {"2": (X_DIODE, Y_TOP), "3": (X_DIODE, Y_MID)})
        s.draw("V2", {"3": (X_DIODE, Y_MID), "0": (X_DIODE, Y_BOT)})
    else:
        s.draw("D1", {"2": (X_DIODE, Y_TOP), "0": (X_DIODE, Y_BOT)})

    # Load resistor RL from node 2 to ground, fed by the top wire to the right.
    s.wire((X_DIODE, Y_TOP), (X_LOAD, Y_TOP))
    s.draw("RL", {"2": (X_LOAD, Y_TOP), "0": (X_LOAD, Y_BOT)})

    # Bottom return wire and ground reference at the source.
    s.wire((X_SRC, Y_BOT), (X_LOAD, Y_BOT))
    s.dot((X_SRC, Y_BOT))
    s.dot((X_DIODE, Y_TOP))
    s.dot((X_DIODE, Y_BOT))
    s.ground((X_SRC, Y_BOT))


def draw_netlist(path):
    s = Schematic(path)
    draw_clamper(s)
    out = HERE / f"{path.stem}.svg"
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
