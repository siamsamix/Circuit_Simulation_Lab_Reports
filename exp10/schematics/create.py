#!/usr/bin/env python3
"""Draw the exp10 common-emitter tuned-amplifier schematic in capture style.

The component values, models and device names are read from
../netlist/tuned_nominal_schematic.cir, so the drawing always matches the
simulated circuit.

Usage:  /usr/bin/python3 create.py
"""
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST = HERE.parent / "netlist" / "tuned_nominal_schematic.cir"
sys.path.insert(0, str(ROOT))

from capture_theme import CAPTURE, Schematic   # noqa: E402

PRINT_THEME = replace(CAPTURE, name="capture-print", lw=1.8, fontsize=26, dpi=300)

# Layout coordinates (arbitrary drawing units).  Supply rail y=15.5,
# signal line y=5, ground rail y=0.
X_SRC = 0.0
X_BASE = 7.0
X_Q = 10.0
X_COLL = 11.0
X_TANK_L, X_TANK_R = 11.0, 19.0
X_CE = 15.0
X_RL = 21.0
X_VCC = 25.0
Y_BOT = 0.0
Y_BASE = 5.0
Y_COLL = 6.0
Y_EMIT = 4.0
Y_TANK_BOT = 10.0
Y_TANK_MID = 11.75
Y_TANK_TOP = 13.5
Y_TOP = 15.5


def draw(s):
    # DC supply VCC between the top rail (node 1) and ground (node 0).
    s.draw("VCC", {"1": (X_VCC, Y_TOP), "0": (X_VCC, Y_BOT)})

    # Input source VS and input coupling capacitor CIN to the base node.
    s.draw("VS", {"5": (X_SRC, Y_BASE), "0": (X_SRC, Y_BOT)})
    s.draw("CIN", {"5": (X_SRC, Y_BASE), "2": (X_BASE, Y_BASE)})

    # Voltage-divider bias: RB1 up to the supply rail, RB2 down to ground.
    s.draw("RB1", {"1": (X_BASE, Y_TOP), "2": (X_BASE, Y_BASE)})
    s.draw("RB2", {"2": (X_BASE, Y_BASE), "0": (X_BASE, Y_BOT)})

    # Transistor Q1: base on the left, collector on top, emitter at the bottom.
    pins = s.bjt("Q1", base=(X_Q, Y_BASE), theta=-90, label_pos=(11.7, 4.7))
    s.wire((X_BASE, Y_BASE), pins["base"])

    # Collector resistor RC from the collector node to the tank node 4.
    s.draw("RC", {"3": (X_COLL, Y_COLL), "4": (X_COLL, Y_TANK_BOT)})

    # Parallel tank: L1, C1 and the damping resistor RT between node 4 and Vcc.
    s.draw("RT", {"4": (X_TANK_L, Y_TANK_BOT), "1": (X_TANK_R, Y_TANK_BOT)})
    s.draw("C1", {"4": (X_TANK_L, Y_TANK_MID), "1": (X_TANK_R, Y_TANK_MID)})
    s.draw("L1", {"4": (X_TANK_L, Y_TANK_TOP), "1": (X_TANK_R, Y_TANK_TOP)})
    s.wire((X_TANK_L, Y_TANK_BOT), (X_TANK_L, Y_TANK_TOP))
    s.wire((X_TANK_R, Y_TANK_BOT), (X_TANK_R, Y_TANK_TOP))
    s.wire((X_TANK_R, Y_TANK_TOP), (X_TANK_R, Y_TOP))

    # Output coupling capacitor COUT and load resistor RL.
    s.draw("COUT", {"3": (X_COLL, Y_COLL), "6": (X_RL, Y_COLL)})
    s.draw("RL", {"6": (X_RL, Y_COLL), "0": (X_RL, Y_BOT)})

    # Emitter resistor RE and its bypass capacitor CE in parallel to ground.
    s.draw("RE", {"7": (X_COLL, Y_EMIT), "0": (X_COLL, Y_BOT)})
    s.wire((X_COLL, Y_EMIT), (X_CE, Y_EMIT))
    s.draw("CE", {"7": (X_CE, Y_EMIT), "0": (X_CE, Y_BOT)})

    # Supply and ground rails.
    s.wire((X_BASE, Y_TOP), (X_VCC, Y_TOP))
    s.wire((X_SRC, Y_BOT), (X_VCC, Y_BOT))

    # Junction dots.
    for p in ((X_BASE, Y_TOP), (X_BASE, Y_BASE),
              (X_COLL, Y_COLL), (X_COLL, Y_EMIT),
              (X_TANK_L, Y_TANK_BOT), (X_TANK_L, Y_TANK_MID),
              (X_TANK_L, Y_TANK_TOP),
              (X_TANK_R, Y_TANK_BOT), (X_TANK_R, Y_TANK_MID),
              (X_TANK_R, Y_TANK_TOP), (X_TANK_R, Y_TOP),
              (X_RL, Y_COLL), (X_CE, Y_BOT),
              (X_SRC, Y_BOT), (X_BASE, Y_BOT), (X_COLL, Y_BOT), (X_RL, Y_BOT)):
        s.dot(p)
    s.ground((X_CE, Y_BOT))
    s.text("0.5 Vac", -0.65, 3.7, ha="right", size=CAPTURE.fontsize - 1)


def main():
    out_plain = HERE / "tuned_nominal.png"
    s = Schematic(NETLIST, theme=CAPTURE)
    draw(s)
    s.save(out_plain, dpi=300)
    print(f"Wrote {out_plain.name}  ({len(s.netlist.parts)} components)")

    out_print = HERE / "tuned_nominal_print.png"
    s = Schematic(NETLIST, theme=PRINT_THEME)
    draw(s)
    s.save(out_print, dpi=300)
    print(f"Wrote {out_print.name}  ({len(s.netlist.parts)} components)")
    for warning in s.netlist.warnings:
        print("warning:", warning, file=sys.stderr)


if __name__ == "__main__":
    main()
