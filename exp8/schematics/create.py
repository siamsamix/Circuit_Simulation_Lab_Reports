#!/usr/bin/env python3
"""Draw the exp8 circuit schematics in capture style.

Part-1 is the D1N750 DC-sweep circuit (V1, R1, D1); Part-2 is the Zener
voltage regulator read from ../netlist/zener_reg_source.cir:

  V1 1 0 DC 15V, R1 1 2 1K, D1 0 2 DZ, RL 2 0 1K
  .MODEL DZ D(IS=1E-14 BV=5.6 IBV=5mA)

  zener_dc_sweep.png    Part-1 PSpice capture-style schematic
  zener_regulator.png   Part-2 PSpice capture-style schematic

Usage: /usr/bin/python3 create.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NETLIST = HERE.parent / "netlist" / "zener_reg_source.cir"
sys.path.insert(0, str(ROOT))

import capture_theme   # noqa: E402
from capture_theme import CAPTURE, Schematic, parse_netlist   # noqa: E402
import schemdraw.elements as elm   # noqa: E402

# Use the bent-cathode Zener symbol for diode parts in this experiment.
_ORIG_ELEMENT_CLASS = capture_theme._element_class


def _element_class(part, theme):
    if part.kind == "D":
        return elm.Zener
    return _ORIG_ELEMENT_CLASS(part, theme)


capture_theme._element_class = _element_class

PART1_NETLIST = """* Zener diode characteristic, change of source voltage
V1 1 0 DC 0V
R1 1 2 1K
D1 2 0 D1N750
.MODEL D1N750 D(Bv=4.7 Ibv=20m Rs=1.5)
.END
"""

X_SRC, X_R1L, X_R1R, X_LOAD = -4.0, 0.0, 6.0, 10.0
Y_TOP, Y_BOT = 6.0, 0.0


def draw_part1(s):
    """D1N750 DC-sweep circuit (no labels added)."""
    s.draw("V1", {"1": (X_SRC, Y_TOP), "0": (X_SRC, Y_BOT)})
    s.draw("R1", {"1": (X_R1L, Y_TOP), "2": (X_R1R, Y_TOP)})
    s.draw("D1", {"2": (X_R1R, Y_TOP), "0": (X_R1R, Y_BOT)})

    s.wire((X_SRC, Y_TOP), (X_R1L, Y_TOP))
    s.wire((X_SRC, Y_BOT), (X_R1R, Y_BOT))

    ground_x = (X_SRC + X_R1R) / 2
    s.dot((ground_x, Y_BOT))
    s.ground((ground_x, Y_BOT))



def draw(s):
    """Regulator schematic with no node or measurement labels."""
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
    for out_name, netlist, draw_fn in (
        ("zener_dc_sweep.png", parse_netlist(PART1_NETLIST), draw_part1),
        ("zener_regulator.png", NETLIST, draw),
    ):
        out = HERE / out_name
        s = Schematic(netlist, theme=CAPTURE)
        draw_fn(s)
        s.save(out, dpi=300)
        print(f"Wrote {out.name}  ({len(s.netlist.parts)} components)")
        for warning in s.netlist.warnings:
            print("warning:", warning, file=sys.stderr)


if __name__ == "__main__":
    main()
