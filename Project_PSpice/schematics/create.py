#!/usr/bin/env python3
"""Draw the project schematics in PSpice capture style.

Two drawings are produced from the ngspice netlists, so component values,
models and names always match the simulated circuit:

  complete_schematic.png  the complete multi-waveform signal generator with
                          the passive RC low-pass filter sine shaper, drawn
                          from ../netlist/signal_generator_schematic.cir
  supply_schematic.png    the regulated dc supply close-up, drawn from
                          ../netlist/supply_schematic.cir

Usage:  /usr/bin/python3 create.py
"""
import sys
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
NETLIST = HERE.parent / "netlist"
sys.path.insert(0, str(HERE))

from capture_theme import CAPTURE, Schematic   # noqa: E402

PRINT_THEME = replace(CAPTURE, name="capture-print", lw=1.6, fontsize=26, dpi=170)
# the complete schematic is a wide two-page drawing; same symbol size, slightly
# larger labels so they stay readable at \textwidth
FULL_THEME = replace(CAPTURE, name="capture-full", lw=1.6, fontsize=28, dpi=170)

S = 2.5          # scale used by the supply close-up drawing


def q(x, y):
    """Layout coordinate in the original cm grid, scaled to capture units."""
    return (x * S, y * S)


def P(x, y):
    """Drawing coordinate (x right, y down) -> capture coordinates (y up)."""
    return (x, -y)


def W(s, a, b):
    s.wire(P(*a), P(*b))


def D(s, x, y):
    s.dot(P(x, y))


def G(s, x, y):
    s.ground(P(x, y))


def T(s, x, y):
    s.open_terminal(P(x, y))


def TXT(s, text, x, y, **kw):
    px, py = P(x, y)
    s.text(text, px, py, **kw)


def vpart(s, name, x, y0, top, bottom, label=True):
    s.draw(name, {top: P(x, y0), bottom: P(x, y0 + 3.0)}, label=label)


def hpart(s, name, x0, y, left, right, length=3.0):
    s.draw(name, {left: P(x0, y), right: P(x0 + length, y)})


def supply_draw(s):
    """Draw the regulated dc supply block (V9, L1-L3, D5/D6, C1, RS1, Dz1, C2).

    Node labels (N001...N005, Q2_collector) follow the simulation netlist.
    """
    # V9 across the transformer primary L1
    s.draw("V9", {"N001": q(0.8, 18.7), "N004": q(0.8, 16.7)})
    s.draw("L1", {"N001": q(2.5, 18.7), "N004": q(2.5, 16.7)})
    s.wire(q(0.8, 18.7), q(2.5, 18.7))
    s.wire(q(0.8, 16.7), q(2.5, 16.7))
    s.text("SINE(0 311.13 50)", *q(1.65, 16.25), ha="center")
    s.text("K1 L1 L2 L3 1", *q(1.65, 19.45), ha="center")

    # Centre-tapped secondary: L2 and L3 with the centre tap grounded
    s.draw("L2", {"N002": q(4.7, 18.9), "0": q(4.7, 17.85)})
    s.draw("L3", {"0": q(4.7, 17.85), "N005": q(4.7, 16.8)})
    s.dot(q(4.7, 17.85))
    s.ground(q(4.7, 17.85))

    # Full-wave rectifier D5/D6, cathodes joined at N003
    s.draw("D5", {"N002": q(4.7, 18.9), "N003": q(7.9, 18.9)})
    s.draw("D6", {"N005": q(4.7, 16.8), "N003": q(7.9, 16.8)})
    s.wire(q(7.9, 16.8), q(7.9, 18.9))
    s.dot(q(7.9, 17.85))
    s.wire(q(7.9, 17.85), q(8.3, 17.85))

    # Filter capacitor C1 and series resistor RS1 to the rail node
    s.draw("C1", {"N003": q(8.3, 17.85), "0": q(8.3, 16.75)}, label=False)
    s.ground(q(8.3, 16.75))
    s.text("C1\n470u", q(8.3, 15.9)[0], q(8.3, 15.9)[1], ha="center")
    s.dot(q(8.3, 17.85))
    s.draw("RS1", {"N003": q(8.3, 17.85), "Q2_collector": q(9.55, 17.85)})
    s.wire(q(9.55, 17.85), q(12.2, 17.85))

    # Zener shunt regulator and its smoothing capacitor C2
    s.draw("Dz1", {"0": q(9.7, 16.75), "Q2_collector": q(9.7, 17.85)})
    s.ground(q(9.7, 16.75))
    s.dot(q(9.7, 17.85))
    s.draw("C2", {"Q2_collector": q(12.2, 17.85), "0": q(12.2, 16.75)}, label=False)
    s.ground(q(12.2, 16.75))
    s.text("C2\n100u", q(12.2, 15.9)[0], q(12.2, 15.9)[1], ha="center")
    s.dot(q(12.2, 17.85))
    s.wire(q(12.2, 17.85), q(13.4, 17.85))
    s.open_terminal(q(13.4, 17.85))
    s.text("+4.7 V", *q(13.65, 18.18), ha="left")


def draw_full(s):
    """Complete schematic of the RC-filter alternative (4.7 V rail).

    Coordinates follow the same drawing-unit grid as the previous complete
    schematic (x right, y down); P() flips y for schemdraw.
    """
    # =====================================================================
    # POWER SUPPLY (top left)
    # =====================================================================
    W(s, (1.2, 1.5), (7.4, 1.5))
    W(s, (7.4, 1.5), (7.4, 4.0))
    vpart(s, "L1", 7.4, 4.0, "N001", "N004")
    W(s, (7.4, 7.0), (7.4, 10.5))
    W(s, (1.2, 10.5), (7.4, 10.5))
    W(s, (1.2, 1.5), (1.2, 4.0))
    vpart(s, "V9", 1.2, 4.0, "N001", "N004")
    W(s, (1.2, 7.0), (1.2, 10.5))
    TXT(s, "K1 L1 L2 L3 1", 1.0, 0.65, ha="left", size=17)
    TXT(s, "SINE(0 311.13 50)", 1.4, 12.3, ha="left", size=17)

    # secondary + centre tap
    W(s, (9.8, 1.5), (9.8, 2.0))
    vpart(s, "L2", 9.8, 2.0, "N002", "0")
    W(s, (9.8, 5.0), (9.8, 6.4))
    vpart(s, "L3", 9.8, 7.8, "0", "N005")
    W(s, (9.8, 6.4), (9.8, 7.8))
    W(s, (9.8, 10.8), (9.8, 11.2))
    W(s, (9.8, 1.5), (14.0, 1.5))
    W(s, (9.8, 11.2), (14.0, 11.2))
    W(s, (9.8, 6.4), (11.8, 6.4))
    W(s, (11.8, 6.4), (11.8, 7.4))
    G(s, 11.8, 7.4)
    D(s, 9.8, 6.4)

    # rectifier
    hpart(s, "D5", 14.0, 1.5, "N002", "N003")
    W(s, (17.0, 1.5), (19.0, 1.5))
    hpart(s, "D6", 14.0, 11.2, "N005", "N003")
    W(s, (17.0, 11.2), (19.0, 11.2))
    W(s, (19.0, 1.5), (19.0, 11.2))
    D(s, 19.0, 6.5)

    # filter and regulator
    W(s, (19.0, 6.5), (20.5, 6.5))
    W(s, (20.5, 6.5), (20.5, 7.2))
    vpart(s, "C1", 20.5, 7.2, "N003", "0")
    W(s, (20.5, 10.2), (20.5, 11.0))
    G(s, 20.5, 11.0)
    D(s, 20.5, 6.5)
    W(s, (20.5, 6.5), (21.5, 6.5))
    hpart(s, "RS1", 21.5, 6.5, "N003", "Q2_collector")
    W(s, (24.5, 6.5), (29.0, 6.5))
    D(s, 29.0, 6.5)
    W(s, (29.0, 6.5), (29.0, 7.5))
    vpart(s, "Dz1", 29.0, 7.5, "Q2_collector", "0", label=False)
    TXT(s, "Dz1\nD1N750", 28.45, 9.0, ha="right", size=22)
    W(s, (29.0, 10.5), (29.0, 11.2))
    G(s, 29.0, 11.2)
    W(s, (29.0, 6.5), (31.0, 6.5))
    D(s, 31.0, 6.5)
    W(s, (31.0, 6.5), (31.0, 7.5))
    vpart(s, "C2", 31.0, 7.5, "Q2_collector", "0", label=False)
    TXT(s, "C2\n100u", 31.55, 9.0, ha="left", size=22)
    W(s, (31.0, 10.5), (31.0, 11.2))
    G(s, 31.0, 11.2)
    W(s, (31.0, 6.5), (33.0, 6.5))
    D(s, 33.0, 6.5)
    W(s, (33.0, 6.5), (33.0, 4.0))
    T(s, 33.0, 4.0)
    TXT(s, "+4.7 V", 33.5, 3.2, ha="left", size=20)
    W(s, (33.0, 6.5), (33.0, 14.5))

    # =====================================================================
    # +4.7 V bus (top) and the second rail bus feeding the Q4/Q5 row
    # =====================================================================
    W(s, (18.0, 14.5), (63.5, 14.5))
    D(s, 33.0, 14.5)
    D(s, 23.5, 14.5)
    D(s, 31.5, 14.5)
    D(s, 37.0, 14.5)
    W(s, (63.5, 14.5), (63.5, 33.0))
    W(s, (47.0, 33.0), (63.5, 33.0))
    D(s, 51.5, 33.0)
    D(s, 58.5, 33.0)
    D(s, 63.5, 33.0)

    # =====================================================================
    # SQUARE SOURCE + INTEGRATOR
    # =====================================================================
    T(s, 1.5, 20.0)
    TXT(s, "TP1", 1.25, 20.0, ha="right", size=18)
    W(s, (1.5, 20.0), (6.0, 20.0))
    D(s, 3.5, 20.0)
    W(s, (3.5, 20.0), (3.5, 21.0))
    vpart(s, "V1", 3.5, 21.0, "TP1", "N007")
    W(s, (3.5, 24.0), (3.5, 25.0))
    vpart(s, "V7", 3.5, 25.0, "N007", "0")
    W(s, (3.5, 28.0), (3.5, 29.2))
    D(s, 3.5, 29.2)
    W(s, (3.5, 29.2), (3.5, 30.0))
    G(s, 3.5, 30.0)
    TXT(s, "PULSE(0 10 0 1n 1n 0.5m 1m)", 4.2, 29.9, ha="left", size=15)

    hpart(s, "Rint", 6.0, 20.0, "TP1", "TP2")
    W(s, (9.0, 20.0), (13.0, 20.0))
    D(s, 11.0, 20.0)
    W(s, (11.0, 20.0), (11.0, 18.5))
    T(s, 11.0, 18.5)
    TXT(s, "TP2", 11.0, 17.6, ha="center", size=18)
    W(s, (11.0, 20.0), (11.0, 21.0))
    vpart(s, "Cint", 11.0, 21.0, "TP2", "0")
    W(s, (11.0, 24.0), (11.0, 29.2))
    W(s, (3.5, 29.2), (11.0, 29.2))
    hpart(s, "C4", 13.0, 20.0, "TP2", "Q1_base")
    W(s, (16.0, 20.0), (18.0, 20.0))
    D(s, 18.0, 20.0)
    W(s, (18.0, 20.0), (20.2, 20.0))
    D(s, 20.2, 20.0)
    W(s, (20.2, 20.0), (22.5, 20.0))
    W(s, (20.2, 20.0), (20.2, 18.5))
    TXT(s, "Q1_base", 20.2, 17.2, rotation=90, size=17)

    # =====================================================================
    # Q1 COMMON-EMITTER STAGE
    # =====================================================================
    W(s, (18.0, 14.5), (18.0, 15.5))
    vpart(s, "RB1", 18.0, 15.5, "Q2_collector", "Q1_base")
    W(s, (18.0, 18.5), (18.0, 20.0))
    W(s, (18.0, 20.0), (18.0, 22.5))
    vpart(s, "RB2", 18.0, 22.5, "Q1_base", "0")
    W(s, (18.0, 25.5), (18.0, 29.2))

    s.bjt("Q1", base=P(22.5, 20.0), theta=-90, label=False)
    W(s, (23.5, 19.0), (23.5, 18.8))
    W(s, (23.5, 18.8), (24.5, 18.8))
    D(s, 24.5, 18.8)
    W(s, (24.5, 18.8), (24.5, 20.0))
    W(s, (24.5, 20.0), (27.3, 20.0))
    TXT(s, "Q1_collector", 27.4, 20.0, ha="left", size=18)
    TXT(s, "Q1\nQ2N2222", 20.85, 18.15, ha="left", size=14)

    W(s, (23.5, 14.5), (23.5, 15.5))
    vpart(s, "RC1", 23.5, 15.5, "Q2_collector", "Q1_collector")
    W(s, (23.5, 18.5), (23.5, 18.8))
    D(s, 23.5, 18.8)
    W(s, (24.5, 18.8), (25.2, 18.8))
    hpart(s, "C5", 25.2, 18.8, "Q1_collector", "Q2_base")
    W(s, (28.2, 18.8), (29.5, 18.8))
    W(s, (29.5, 18.8), (29.5, 20.0))
    W(s, (29.5, 20.0), (31.5, 20.0))

    W(s, (23.5, 21.0), (23.5, 21.5))
    D(s, 23.5, 21.5)
    W(s, (23.5, 21.5), (25.5, 21.5))
    TXT(s, "Q1_emitter", 25.6, 21.5, ha="left", size=18)
    W(s, (23.5, 21.5), (23.5, 21.8))
    vpart(s, "RE1", 23.5, 21.8, "Q1_emitter", "N006")
    W(s, (23.5, 24.8), (23.5, 25.1))
    D(s, 23.5, 25.1)
    W(s, (23.5, 25.1), (23.5, 25.4))
    vpart(s, "RE2", 23.5, 25.4, "N006", "0")
    W(s, (23.5, 28.4), (23.5, 29.2))
    W(s, (23.5, 25.1), (27.5, 25.1))
    W(s, (27.5, 25.1), (27.5, 25.6))
    vpart(s, "CE", 27.5, 25.6, "N006", "0")
    W(s, (27.5, 28.6), (27.5, 29.2))
    W(s, (18.0, 29.2), (27.5, 29.2))
    D(s, 18.0, 29.2)
    D(s, 23.5, 29.2)
    D(s, 27.5, 29.2)
    W(s, (23.5, 29.2), (23.5, 30.0))
    G(s, 23.5, 30.0)

    # =====================================================================
    # Q2 FOLLOWER (emitter = TP3)
    # =====================================================================
    W(s, (31.5, 14.5), (31.5, 15.2))
    vpart(s, "RB3", 31.5, 15.2, "Q2_collector", "Q2_base")
    W(s, (31.5, 18.2), (31.5, 20.0))
    D(s, 31.5, 20.0)
    W(s, (31.5, 20.0), (31.5, 22.5))
    vpart(s, "RB4", 31.5, 22.5, "Q2_base", "0")
    W(s, (31.5, 25.5), (31.5, 26.0))
    G(s, 31.5, 26.0)
    W(s, (31.5, 20.0), (33.5, 20.0))
    D(s, 33.5, 20.0)
    W(s, (33.5, 20.0), (33.5, 18.5))
    T(s, 33.5, 18.5)
    TXT(s, "Q2_base", 33.5, 17.2, rotation=90, size=16)
    W(s, (33.5, 20.0), (36.0, 20.0))

    s.bjt("Q2", base=P(36.0, 20.0), theta=-90, label=False)
    W(s, (37.0, 19.0), (37.0, 18.8))
    W(s, (37.0, 18.8), (37.0, 14.5))
    TXT(s, "Q2\nQ2N2222", 34.3, 18.1, ha="left", size=14)
    TXT(s, "Q2_collector", 37.4, 16.6, ha="left", size=16)

    W(s, (37.0, 21.0), (37.0, 21.5))
    D(s, 37.0, 21.5)
    W(s, (37.0, 21.5), (37.0, 22.5))
    vpart(s, "RE3", 37.0, 22.5, "Q2_emitter", "0")
    W(s, (37.0, 25.5), (37.0, 26.0))
    G(s, 37.0, 26.0)
    TXT(s, "Q2_emitter", 37.2, 22.2, ha="left", size=15)

    W(s, (37.0, 21.5), (38.5, 21.5))
    D(s, 38.5, 21.5)
    W(s, (38.5, 21.5), (38.5, 20.0))
    T(s, 38.5, 20.0)
    TXT(s, "TP3", 38.5, 18.7, rotation=90, size=18)
    W(s, (38.5, 21.5), (40.0, 21.5))

    # =====================================================================
    # RC LOW-PASS FILTER: Csh -> R1, C3 -> TP4, C6 down to Q4 base
    # =====================================================================
    W(s, (40.0, 21.5), (40.0, 22.0))
    vpart(s, "Csh", 40.0, 22.0, "Q2_emitter", "N008")
    D(s, 40.0, 25.0)
    W(s, (40.0, 25.0), (40.0, 26.5))
    hpart(s, "R1", 40.0, 26.5, "N008", "TP4")
    D(s, 43.0, 26.5)
    W(s, (43.0, 26.5), (43.0, 25.0))
    T(s, 43.0, 25.0)
    TXT(s, "TP4", 43.0, 24.1, ha="center", size=18)
    W(s, (43.0, 26.5), (43.0, 27.5))
    vpart(s, "C3", 43.0, 27.5, "TP4", "0")
    W(s, (43.0, 30.5), (43.0, 31.0))
    G(s, 43.0, 31.0)
    W(s, (43.0, 26.5), (45.0, 26.5))
    W(s, (45.0, 26.5), (45.0, 34.0))
    vpart(s, "C6", 45.0, 34.0, "TP4", "Q4_base")
    W(s, (45.0, 37.0), (45.0, 40.0))
    W(s, (45.0, 40.0), (47.0, 40.0))

    # =====================================================================
    # Q4 COMMON-EMITTER STAGE (second amplifier)
    # =====================================================================
    W(s, (47.0, 33.0), (47.0, 34.0))
    vpart(s, "RB8", 47.0, 34.0, "Q2_collector", "Q4_base")
    D(s, 47.0, 40.0)
    W(s, (47.0, 37.0), (47.0, 40.0))
    W(s, (47.0, 40.0), (47.0, 42.5))
    vpart(s, "RB7", 47.0, 42.5, "Q4_base", "0")
    W(s, (47.0, 45.5), (47.0, 46.0))
    G(s, 47.0, 46.0)
    TXT(s, "Q4_base", 48.4, 41.3, ha="left", size=15)
    W(s, (47.0, 40.0), (48.0, 40.0))
    D(s, 48.0, 40.0)
    W(s, (48.0, 40.0), (50.5, 40.0))

    s.bjt("Q4", base=P(50.5, 40.0), theta=-90, label=False)
    W(s, (51.5, 39.0), (51.5, 38.8))
    D(s, 51.5, 38.8)
    W(s, (51.5, 38.8), (53.0, 38.8))
    D(s, 53.0, 38.8)
    W(s, (53.0, 38.8), (53.0, 40.0))
    W(s, (53.0, 40.0), (55.6, 40.0))
    TXT(s, "Q4_collector", 55.7, 40.0, ha="left", size=18)
    TXT(s, "Q4\nQ2N2222", 48.85, 38.15, ha="left", size=14)

    W(s, (51.5, 33.0), (51.5, 34.0))
    vpart(s, "RC2", 51.5, 34.0, "Q2_collector", "Q4_collector")
    W(s, (51.5, 37.0), (51.5, 38.8))
    W(s, (53.0, 38.8), (53.5, 38.8))
    hpart(s, "C7", 53.5, 38.8, "Q4_collector", "Q5_base")
    W(s, (56.5, 38.8), (57.5, 38.8))
    W(s, (57.5, 38.8), (57.5, 40.5))
    W(s, (57.5, 40.5), (58.5, 40.5))

    W(s, (51.5, 41.0), (51.5, 41.5))
    D(s, 51.5, 41.5)
    W(s, (51.5, 41.5), (53.5, 41.5))
    TXT(s, "Q4_emitter", 53.6, 41.5, ha="left", size=18)
    W(s, (51.5, 41.5), (51.5, 41.8))
    vpart(s, "RE5", 51.5, 41.8, "Q4_emitter", "N016")
    W(s, (51.5, 44.8), (51.5, 45.1))
    D(s, 51.5, 45.1)
    W(s, (51.5, 45.1), (51.5, 45.4))
    vpart(s, "RE6", 51.5, 45.4, "N016", "0")
    W(s, (51.5, 48.4), (51.5, 49.0))
    G(s, 51.5, 49.0)
    W(s, (51.5, 45.1), (55.5, 45.1))
    W(s, (55.5, 45.1), (55.5, 45.6))
    vpart(s, "CE1", 55.5, 45.6, "N016", "0")
    W(s, (55.5, 48.6), (55.5, 49.0))
    G(s, 55.5, 49.0)

    # =====================================================================
    # Q5 OUTPUT FOLLOWER and Csh1 to TP5 (open-circuit output)
    # =====================================================================
    W(s, (58.5, 33.0), (58.5, 34.0))
    vpart(s, "RB9", 58.5, 34.0, "Q2_collector", "Q5_base")
    D(s, 58.5, 40.5)
    W(s, (58.5, 37.0), (58.5, 40.5))
    W(s, (58.5, 40.5), (58.5, 42.5))
    vpart(s, "RB10", 58.5, 42.5, "Q5_base", "0")
    W(s, (58.5, 45.5), (58.5, 46.0))
    G(s, 58.5, 46.0)
    W(s, (58.5, 40.5), (60.5, 40.5))
    D(s, 60.5, 40.5)
    W(s, (60.5, 40.5), (60.5, 39.0))
    T(s, 60.5, 39.0)
    TXT(s, "Q5_base", 60.5, 37.7, rotation=90, size=16)
    W(s, (60.5, 40.5), (62.5, 40.5))

    s.bjt("Q5", base=P(62.5, 40.5), theta=-90, label=False)
    W(s, (63.5, 39.5), (63.5, 33.0))
    TXT(s, "Q5\nQ2N2222", 64.1, 39.7, ha="left", size=14)

    W(s, (63.5, 41.5), (63.5, 42.0))
    D(s, 63.5, 42.0)
    W(s, (63.5, 42.0), (63.5, 42.5))
    vpart(s, "RE7", 63.5, 42.5, "Q5_emitter", "0")
    W(s, (63.5, 45.5), (63.5, 46.0))
    G(s, 63.5, 46.0)
    TXT(s, "Q5_emitter", 62.9, 41.7, ha="right", size=16)

    W(s, (63.5, 42.0), (65.5, 42.0))
    hpart(s, "Csh1", 65.5, 42.0, "Q5_emitter", "TP5")
    W(s, (68.5, 42.0), (70.0, 42.0))
    D(s, 70.0, 42.0)
    W(s, (70.0, 42.0), (70.0, 40.5))
    T(s, 70.0, 40.5)
    TXT(s, "TP5", 70.0, 39.5, ha="center", size=18)

    TXT(s, ".tran 1u 3 2.99 uic", 55.5, 50.0, ha="left", size=18)


def main():
    out = HERE / "complete_schematic.png"
    s = Schematic(NETLIST / "signal_generator_schematic.cir", theme=FULL_THEME)
    draw_full(s)
    s.save(out, dpi=FULL_THEME.dpi)
    print(f"Wrote {out.name}  ({len(s.netlist.parts)} components)")
    for warning in s.netlist.warnings:
        print("warning:", warning, file=sys.stderr)

    out_supply = HERE / "supply_schematic.png"
    s = Schematic(NETLIST / "supply_schematic.cir", theme=PRINT_THEME)
    supply_draw(s)
    s.save(out_supply, dpi=PRINT_THEME.dpi)
    print(f"Wrote {out_supply.name}  ({len(s.netlist.parts)} components)")
    for warning in s.netlist.warnings:
        print("warning:", warning, file=sys.stderr)


if __name__ == "__main__":
    main()
