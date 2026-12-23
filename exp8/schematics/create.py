#!/usr/bin/env python3
"""Draw the exp8 Part-2 Zener voltage regulator schematic in capture style.

Component values, model and names are read from
../netlist/zener_reg_source.cir:

  V1 1 0 DC 15V, R1 1 2 1K, D1 0 2 DZ, RL 2 0 1K
  .MODEL DZ D(IS=1E-14 BV=5.6 IBV=5mA)

The layout puts the source on the left, the series resistor along the top
rail, the Zener and the load resistor in parallel to the earth ground rail.

  zener_regulator.png   PSpice capture-style schematic

Usage: /usr/bin/python3 create.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST = HERE.parent / "netlist" / "zener_reg_source.cir"
sys.path.insert(0, str(ROOT))

import capture_theme   # noqa: E402
from capture_theme import CAPTURE, Schematic   # noqa: E402
import schemdraw.elements as elm   # noqa: E402

# Use the bent-cathode Zener symbol for diode parts in this experiment.
_ORIG_ELEMENT_CLASS = capture_theme._element_class


def _element_class(part, theme):
    if part.kind == "D":
        return elm.Zener
    return _ORIG_ELEMENT_CLASS(part, theme)


capture_theme._element_class = _element_class

X_SRC, X_R1L, X_R1R, X_LOAD = -4.0, 0.0, 6.0, 10.0
Y_TOP, Y_BOT = 6.0, 0.0


def draw(s):
    # DC source V1 from node 1 (top rail) to earth ground (bottom rail).
    s.draw("V1", {"1": (X_SRC, Y_TOP), "0": (X_SRC, Y_BOT)})

    # Series current-limiting resistor R1 between node 1 and output node 2.
    s.draw("R1", {"1": (X_R1L, Y_TOP), "2": (X_R1R, Y_TOP)})

    # Zener diode: anode at ground (node 0), cathode at output node 2.
    s.draw("D1", {"0": (X_R1R, Y_BOT), "2": (X_R1R, Y_TOP)})

    # Load resistor across the output.
    s.draw("RL", {"2": (X_LOAD, Y_TOP), "0": (X_LOAD, Y_BOT)})

    # Wires: source to R1, output rail to RL, and the earth-ground return.
    s.wire((X_SRC, Y_TOP), (X_R1L, Y_TOP))
    s.wire((X_R1R, Y_TOP), (X_LOAD, Y_TOP))
    s.wire((X_SRC, Y_BOT), (X_LOAD, Y_BOT))

    # Junction dots at node 2, the load return, and the source return.
    for p in ((X_R1R, Y_TOP), (X_R1R, Y_BOT), (X_LOAD, Y_BOT),
              (X_SRC, Y_BOT)):
        s.dot(p)
    s.ground((X_R1R, Y_BOT))


def main():
    out = HERE / "zener_regulator.png"
    s = Schematic(NETLIST, theme=CAPTURE)
    draw(s)
    s.save(out, dpi=300)
    print(f"Wrote {out.name}  ({len(s.netlist.parts)} components)")
    for warning in s.netlist.warnings:
        print("warning:", warning, file=sys.stderr)


if __name__ == "__main__":
    main()
