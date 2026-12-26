#!/usr/bin/env python3
"""Draw the project schematics in PSpice capture style.

Two drawings are produced from the ngspice netlists, so component values,
models and names always match the simulated circuit:

  complete_schematic.png  the complete multi-waveform signal generator,
                          laid out like the Project report's complete
                          schematic (supply top left, long +4.7 V rail,
                          Q1 upper left, Q2 lower left, shaper middle,
                          Q3 right), drawn from ../netlist/signal_generator_schematic.cir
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
    """Complete schematic laid out like the Project report's complete schematic.

    The coordinates follow the Project schematic's arrangement (x right, y down,
    in compact drawing units); P() flips y for schemdraw.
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
    # +4.7 V bus and the long feed down the left side to the ladder
    # =====================================================================
    W(s, (1.0, 14.5), (57.7, 14.5))
    W(s, (1.0, 14.5), (1.0, 48.5))
    D(s, 18.0, 14.5)
    D(s, 23.5, 14.5)
    D(s, 33.0, 14.5)
    D(s, 38.0, 14.5)
    D(s, 57.7, 14.5)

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
    W(s, (28.2, 18.8), (31.0, 18.8))
    W(s, (31.0, 18.8), (31.0, 30.4))
    W(s, (31.0, 30.4), (4.8, 30.4))
    W(s, (4.8, 30.4), (4.8, 36.0))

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
    # Q2 FOLLOWER and the +4.7 V branch to RB3, Q2 collector, RB5
    # =====================================================================
    W(s, (38.0, 14.5), (38.0, 32.0))
    W(s, (38.0, 32.0), (7.5, 32.0))
    D(s, 13.5, 32.0)
    W(s, (7.5, 32.0), (7.5, 32.3))
    vpart(s, "RB3", 7.5, 32.3, "Q2_collector", "Q2_base")
    W(s, (7.5, 35.3), (7.5, 36.0))
    D(s, 7.5, 36.0)
    W(s, (7.5, 36.0), (7.5, 36.8))
    vpart(s, "RB4", 7.5, 36.8, "Q2_base", "0")
    W(s, (7.5, 39.8), (7.5, 43.2))
    G(s, 7.5, 43.2)

    W(s, (4.8, 36.0), (7.5, 36.0))
    W(s, (7.5, 36.0), (10.0, 36.0))
    D(s, 10.0, 36.0)
    W(s, (10.0, 36.0), (12.5, 36.0))
    W(s, (10.0, 36.0), (10.0, 34.5))
    TXT(s, "Q2_base", 10.2, 33.2, rotation=90, size=16)

    s.bjt("Q2", base=P(12.5, 36.0), theta=-90, label=False)
    W(s, (13.5, 32.0), (13.5, 33.8))
    D(s, 13.5, 33.8)
    W(s, (13.5, 35.0), (13.5, 33.8))
    W(s, (13.5, 33.8), (15.7, 33.8))
    TXT(s, "Q2_collector", 15.8, 33.8, ha="left", size=18)
    TXT(s, "Q2\nQ2N2222", 14.2, 35.9, ha="left", size=15)

    W(s, (13.5, 37.0), (13.5, 37.8))
    D(s, 13.5, 37.8)
    W(s, (13.5, 37.8), (15.5, 37.8))
    TXT(s, "Q2_emitter", 15.6, 37.8, ha="left", size=18)
    W(s, (13.5, 37.8), (13.5, 38.8))
    D(s, 13.5, 38.8)
    W(s, (13.5, 38.8), (20.0, 38.8))
    D(s, 20.0, 38.8)
    W(s, (20.0, 38.8), (22.0, 38.8))
    TXT(s, "TP3", 22.1, 38.8, ha="left", size=18)
    W(s, (20.0, 38.8), (20.0, 36.0))
    W(s, (13.5, 38.8), (13.5, 39.5))
    vpart(s, "RE3", 13.5, 39.5, "Q2_emitter", "0")
    W(s, (13.5, 42.5), (13.5, 43.2))
    G(s, 13.5, 43.2)

    # =====================================================================
    # SHAPER INPUT Csh + R18 and the TP4 bus
    # =====================================================================
    W(s, (20.0, 36.0), (20.6, 36.0))
    hpart(s, "Csh", 20.6, 36.0, "Q2_emitter", "N008")
    W(s, (23.6, 36.0), (25.0, 36.0))
    hpart(s, "R18", 25.0, 36.0, "N008", "TP4")
    W(s, (28.0, 36.0), (30.0, 36.0))
    D(s, 30.0, 36.0)

    W(s, (30.0, 36.0), (49.5, 36.0))
    D(s, 33.5, 36.0)
    D(s, 39.5, 36.0)
    D(s, 43.0, 36.0)
    D(s, 47.5, 36.0)
    W(s, (49.5, 36.0), (49.5, 34.5))
    T(s, 49.5, 34.5)
    TXT(s, "TP4", 49.7, 33.2, rotation=90, size=18)

    # branches: R12+D3 (outer +), R11+D1 (inner -), R10+D2 (inner +), R13+D4 (outer -)
    for x, rname, rbottom, dname, dtop, dbottom in (
            (30.0, "R12", "N009", "D3", "N009", "N013"),
            (33.5, "R11", "N011", "D1", "N011", "N014"),
            (39.5, "R10", "N010", "D2", "N010", "N016"),
            (43.0, "R13", "N012", "D4", "N012", "N017")):
        W(s, (x, 36.0), (x, 38.2))
        vpart(s, rname, x, 38.2, "TP4", rbottom)
        W(s, (x, 41.2), (x, 43.4))
        vpart(s, dname, x, 43.4, dtop, dbottom, label=False)
        W(s, (x, 46.4), (x, 48.5))
        D(s, x, 48.5)
    TXT(s, "D3\nD1N4148", 29.55, 45.0, ha="right", size=18)
    TXT(s, "D1\nD1N4148", 33.95, 45.0, ha="left", size=18)
    TXT(s, "D2\nD1N4148", 39.05, 45.0, ha="right", size=18)
    TXT(s, "D4\nD1N4148", 43.45, 45.0, ha="left", size=18)

    # Rref (from TP4) and C10 (to Q3 base)
    W(s, (47.5, 36.0), (47.5, 39.5))
    D(s, 47.5, 39.5)
    W(s, (47.5, 39.5), (48.2, 39.5))
    hpart(s, "C10", 48.2, 39.5, "TP4", "Q3_base")
    W(s, (51.2, 39.5), (52.2, 39.5))
    W(s, (47.5, 39.5), (47.5, 41.0))
    vpart(s, "Rref", 47.5, 41.0, "TP4", "N015", label=False)
    TXT(s, "Rref\n100k", 47.05, 42.9, ha="right", size=20)
    W(s, (47.5, 44.0), (47.5, 54.0))
    W(s, (47.5, 54.0), (36.5, 54.0))
    D(s, 36.5, 54.0)

    # =====================================================================
    # BIAS LADDER RT1 ... RT6 and bypass capacitors
    # =====================================================================
    W(s, (1.0, 48.5), (25.0, 48.5))
    hpart(s, "RT1", 25.0, 48.5, "Q2_collector", "N013")
    W(s, (28.0, 48.5), (30.0, 48.5))
    D(s, 30.0, 48.5)
    hpart(s, "RT2", 30.0, 48.5, "N013", "N014", length=3.5)
    D(s, 33.5, 48.5)
    hpart(s, "RT3", 33.5, 48.5, "N014", "N015")
    D(s, 36.5, 48.5)
    hpart(s, "RT4", 36.5, 48.5, "N015", "N016")
    D(s, 39.5, 48.5)
    hpart(s, "RT5", 39.5, 48.5, "N016", "N017", length=3.5)
    D(s, 43.0, 48.5)
    hpart(s, "RT6", 43.0, 48.5, "N017", "0")
    W(s, (46.0, 48.5), (46.6, 48.5))
    G(s, 46.6, 48.5)

    for x, cap, node in ((30.0, "C3", "N013"), (33.5, "C6", "N014"),
                         (39.5, "C7", "N016"), (43.0, "C8", "N017")):
        W(s, (x, 48.5), (x, 49.4))
        vpart(s, cap, x, 49.4, node, "0")
        W(s, (x, 52.4), (x, 52.7))
        G(s, x, 52.7)

    W(s, (36.5, 48.5), (36.5, 54.5))
    vpart(s, "C9", 36.5, 54.5, "N015", "0")
    W(s, (36.5, 57.5), (36.5, 57.8))
    G(s, 36.5, 57.8)

    # =====================================================================
    # Q3 OUTPUT STAGE
    # =====================================================================
    W(s, (57.7, 14.5), (57.7, 33.0))
    D(s, 57.7, 33.0)
    W(s, (57.7, 33.0), (52.2, 33.0))
    W(s, (52.2, 33.0), (52.2, 33.2))
    vpart(s, "RB5", 52.2, 33.2, "Q2_collector", "Q3_base")
    W(s, (52.2, 36.2), (52.2, 39.5))
    D(s, 52.2, 39.5)
    W(s, (52.2, 39.5), (52.2, 40.3))
    vpart(s, "RB6", 52.2, 40.3, "Q3_base", "0", label=False)
    TXT(s, "RB6\n100k", 51.85, 42.0, ha="right", size=20)
    W(s, (52.2, 43.3), (52.2, 45.5))
    G(s, 52.2, 45.5)

    W(s, (52.2, 39.5), (54.0, 39.5))
    D(s, 54.0, 39.5)
    W(s, (54.0, 39.5), (56.7, 39.5))
    W(s, (54.0, 39.5), (54.0, 38.0))
    TXT(s, "Q3_base", 54.2, 36.7, rotation=90, size=16)

    s.bjt("Q3", base=P(56.7, 39.5), theta=-90, label=False)
    W(s, (57.7, 33.0), (57.7, 37.5))
    D(s, 57.7, 37.5)
    W(s, (57.7, 38.5), (57.7, 37.5))
    W(s, (57.7, 37.5), (60.0, 37.5))
    TXT(s, "Q3_collector", 60.1, 37.5, ha="left", size=18)
    TXT(s, "Q3\nQ2N2222", 58.6, 39.6, ha="left", size=15)

    W(s, (57.7, 40.5), (57.7, 41.2))
    D(s, 57.7, 41.2)
    W(s, (57.7, 41.2), (55.5, 41.2))
    TXT(s, "Q3_emitter", 55.35, 41.2, ha="right", size=17)
    W(s, (57.7, 41.2), (57.7, 41.8))
    vpart(s, "RE4", 57.7, 41.8, "Q3_emitter", "0")
    W(s, (57.7, 44.8), (57.7, 45.5))
    G(s, 57.7, 45.5)
    W(s, (57.7, 41.2), (60.1, 41.2))
    hpart(s, "Cout", 60.1, 41.2, "Q3_emitter", "TP5")
    W(s, (63.1, 41.2), (65.2, 41.2))
    D(s, 65.2, 41.2)
    W(s, (65.2, 41.2), (65.2, 42.0))
    vpart(s, "RLoad", 65.2, 42.0, "TP5", "0")
    W(s, (65.2, 45.0), (65.2, 45.5))
    G(s, 65.2, 45.5)
    W(s, (65.2, 41.2), (67.7, 41.2))
    W(s, (67.7, 41.2), (67.7, 39.5))
    T(s, 67.7, 39.5)
    TXT(s, "TP5", 67.7, 38.5, ha="center", size=18)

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
