#!/usr/bin/env python3
"""Draw the exp9 CE-amplifier schematic in capture style.

One explicit layout is used for both outputs; component values, models and
device names are read from ../netlist/ce_nominal_schematic.cir.

  ce_nominal.png        capture look tuned for on-screen size
  ce_nominal_print.png  same drawing with print-weight strokes and larger text

Usage:  ../../spice/bin/python3 create.py
"""
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST = HERE.parent / "netlist" / "ce_nominal_schematic.cir"
sys.path.insert(0, str(ROOT))

from capture_theme import CAPTURE, Schematic   # noqa: E402

PRINT_THEME = replace(CAPTURE, name="capture-print", lw=1.8, fontsize=26, dpi=300)

# Layout coordinates: top supply rail y=11, signal line y=5, ground rail y=0.
X_VCC, X_SRC = -4.0, 0.0
X_BASE, X_Q = 7.0, 10.0
X_COLL, X_CE, X_LOAD = 11.0, 15.0, 19.0
Y_TOP, Y_COLL, Y_BASE, Y_EMIT, Y_BOT = 11.0, 6.0, 5.0, 4.0, 0.0


def draw(s):
    # Supply source VCC between the top rail (node 1) and ground (node 0).
    s.draw("VCC", {"1": (X_VCC, Y_TOP), "0": (X_VCC, Y_BOT)})

    # Input source VIN and the input coupling capacitor C1 to the base node.
    s.draw("VIN", {"5": (X_SRC, Y_BASE), "0": (X_SRC, Y_BOT)})
    s.draw("C1", {"5": (X_SRC, Y_BASE), "3": (X_BASE, Y_BASE)})

    # Voltage-divider bias: R1 up to the supply rail, R2 down to ground.
    s.draw("R1", {"1": (X_BASE, Y_TOP), "3": (X_BASE, Y_BASE)})
    s.draw("R2", {"3": (X_BASE, Y_BASE), "0": (X_BASE, Y_BOT)})

    # Transistor Q1: base on the left, collector on top, emitter at the bottom.
    pins = s.bjt("Q1", base=(X_Q, Y_BASE), theta=-90, label_pos=(11.4, 5.0))
    s.wire((X_BASE, Y_BASE), pins["base"])

    # Collector load RC from the supply rail to the collector node 2.
    s.draw("RC", {"1": (X_COLL, Y_TOP), "2": (X_COLL, Y_COLL)})

    # Output coupling capacitor C2 and load resistor RLOAD.
    s.draw("C2", {"2": (X_COLL, Y_COLL), "6": (X_LOAD, Y_COLL)})
    s.draw("RLOAD", {"6": (X_LOAD, Y_COLL), "0": (X_LOAD, Y_BOT)})

    # Emitter resistor RE and its bypass capacitor CE in parallel to ground.
    s.draw("RE", {"4": pins["emitter"], "0": (X_COLL, Y_BOT)})
    #s.wire((X_COLL, Y_EMIT), (X_CE, Y_EMIT))
    #s.draw("CE", {"4": (X_CE, Y_EMIT), "0": (X_CE, Y_BOT)})

    # Supply and ground rails.
    s.wire((X_VCC, Y_TOP), (X_COLL, Y_TOP))
    s.wire((X_VCC, Y_BOT), (X_LOAD, Y_BOT))

    # Junction dots.
    for p in ((X_BASE, Y_TOP), (X_BASE, Y_BASE),
              (X_COLL, Y_COLL), (X_COLL, Y_EMIT),
              (X_SRC, Y_BOT), (X_BASE, Y_BOT), (X_COLL, Y_BOT), (X_CE, Y_BOT)):
        s.dot(p)
    s.ground((X_COLL, Y_BOT))


def main():
    out_plain = HERE / "ce_nominal.png"
    s = Schematic(NETLIST, theme=CAPTURE)
    draw(s)
    s.save(out_plain, dpi=300)
    print(f"Wrote {out_plain.name}  ({len(s.netlist.parts)} components)")

    out_print = HERE / "ce_nominal_print.png"
    s = Schematic(NETLIST, theme=PRINT_THEME)
    draw(s)
    s.save(out_print, dpi=300)
    print(f"Wrote {out_print.name}  ({len(s.netlist.parts)} components)")
    for warning in s.netlist.warnings:
        print("warning:", warning, file=sys.stderr)


if __name__ == "__main__":
    main()
