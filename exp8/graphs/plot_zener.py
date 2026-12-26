#!/usr/bin/env python3
"""
plot_zener.py - Probe-style figures for the Experiment 8 report (Zener diode I-V
and Zener diode voltage regulator).

Five pages, one LaTeX float each, all on the shared pspice_theme.py page
(991 x 423 pt, white background, solid black major grid, dotted minor grid on
the y axis, green trace with hollow square markers, legend and centred axis
label underneath, thin-framed serif note box, cursor crosshairs with
"(x, y)" read-outs and a dV/dI right triangle):

  zener_iv_full.png        complete Part-1 I-V characteristic, both quadrants
  zener_forward_zoom.png   forward knee with the two slope points and the
                           5 mA / 55 mA points quoted in the report
  zener_reverse_zoom.png   Zener breakdown with the two slope points and the
                           end-of-sweep point
  zener_reg_source.png     Part-2 regulator output voltage against source
                           voltage with the marked operating points
  zener_reg_load.png       Part-2 regulator output voltage against load
                           resistance with the marked operating points

Data: ../netlist/zener_sweep.txt, a PSpice DC-sweep export with columns
V1, V(n002), I(D1) for Part-1, and ../netlist/zener_reg_source.txt /
zener_reg_load.txt (ngspice exports, columns V1 or RL_VALUE, V(2), I(D1))
for Part-2.

Measured quantities (all read from the export rows the markers sit on):
  V_Z   breakdown voltage at I_Z = 8.97304 mA
  R_F   static forward resistance at the knee point
  r_f   dynamic forward resistance between the two forward points
  R_r   static reverse resistance at the breakdown point
  r_r   dynamic reverse resistance between the two reverse points
  P_Z   power at the highest marked reverse point
  P_Z,max  power at the end of the reverse sweep (V1 = -60 V)

Every value quoted in the report is marked on the figure it came from, and the
assertions below tie each marked coordinate to an actual export row.

Usage: /usr/bin/python3 plot_zener.py [data_file] [--out folder] [--dpi 260]
"""

import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyBboxPatch

from pspice_theme import (AX_H_PT, AX_RECT, FIG_W_PT, NOTE_EDGE, NOTE_SERIF,
                          add_footer, add_y_label, choose_font, draw_trace,
                          load_table, major_ticks, minor_between, new_page,
                          qty_label, spice_format, style_axes, text_width)

NOTE = "Current through zener diode"

# Cursor points, exactly on export rows (V_D in V, I_D in A).
KNEE = (0.7729834, 0.009017017)
FWD_A = (0.8082932, 0.02786171)
FWD_B = (0.8209298, 0.03990907)
FWD_5MA = (0.7555437, 0.005004456)     # row nearest 5 mA
FWD_55MA = (0.8332586, 0.05499674)     # row nearest 55 mA
BRK_Z = (-4.656962, -0.00897304)       # export row carries -0.008973038 A
REV_C = (-4.718342, -0.02819166)
REV_E = (-4.735795, -0.03875421)
SWEEP_END = (-4.756176, -0.05524382)   # V1 = -60 V, end of reverse sweep

# Part-2 regulator sweep points are selected from the exported ngspice rows.
SRC_TARGETS = (("divider", 10.0), ("knee", 11.2),
               ("operating", 15.0), ("high_line", 19.0))
LOAD_TARGETS = (("heavy", 100.0), ("knee", 600.0),
                ("nominal", 1000.0), ("light", 10000.0))


def format_sig(value, sig=7):
    """Engineering-prefix read-out with enough digits to match the report."""
    if value == 0:
        return "0"
    for scale, suffix in ((1e9, "G"), (1e6, "Meg"), (1e3, "K"), (1.0, ""),
                          (1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if abs(value) >= scale:
            return f"{value / scale:.{sig}g}{suffix}"
    return f"{value:.{sig}g}"


def mark_point(ax, frame, x0, y0, label, fsize, dx=0.0, dy=0.0,
               ha="left", va="bottom", box=True, readout=None):
    """Theme cursor: crosshairs, a small dot on the point and (optionally) a
    grey-framed read-out box. Returns the box rectangle in page points."""
    xmin, ymin = ax.get_xlim()[0], ax.get_ylim()[0]
    ax.plot([xmin, x0], [y0, y0], color="black", linewidth=0.8, zorder=2)
    ax.plot([x0, x0], [ymin, y0], color="black", linewidth=0.55, zorder=2)
    ax.plot([x0], [y0], marker="o", markersize=3.4, color="black", zorder=6,
            linestyle="none")
    if not box:
        ax.annotate(label, xy=(x0, y0), xytext=(dx, dy), textcoords="offset points",
                    ha=ha, va=va, fontsize=fsize, color="black", zorder=7,
                    bbox=dict(boxstyle="square,pad=0.18", fc="white", ec="none"))
        return None

    if readout is None:
        readout = f"({format_sig(x0)}, {format_sig(y0)})"
    if label:
        readout = f"{label}\n{readout}"
    ax.annotate(readout, xy=(x0, y0), xytext=(dx, dy), textcoords="offset points",
                ha=ha, va=va, ma="left", fontsize=fsize, color="black", zorder=7,
                bbox=dict(boxstyle="square,pad=0.3", fc="white", ec=NOTE_EDGE, lw=1.0))

    lines = readout.split("\n")
    w = max(text_width(ln, fsize) for ln in lines)
    h = 1.2 * fsize * len(lines)
    pad = 0.3 * fsize
    px, py = (float(c) for c in frame.to_pt(x0, y0))
    bx0, bx1 = ((px + dx - pad, px + dx + w + pad) if ha == "left"
                else (px + dx - w - pad, px + dx + pad))
    by0, by1 = ((py + dy - pad, py + dy + h + pad) if va == "bottom"
                else (py + dy - h - pad, py + dy + pad))
    return (bx0, by0, bx1, by1)


def mark_simple(ax, x0, y0, label, fsize, dx=0.0, dy=0.0,
                ha="left", va="bottom"):
    """Reported point with a value label, without cursor crosshairs."""
    ax.plot([x0], [y0], marker="o", markersize=4.0, color="black", zorder=6,
            linestyle="none", clip_on=False)
    ax.annotate(label, xy=(x0, y0), xytext=(dx, dy), textcoords="offset points",
                ha=ha, va=va, fontsize=fsize, color="black", zorder=7,
                bbox=dict(boxstyle="square,pad=0.28", fc="white", ec=NOTE_EDGE, lw=1.0))


def draw_rtriangle(ax, xa, ya, xb, yb):
    """Axis-aligned dV (horizontal) and dI (vertical) legs closed by the chord
    between the two cursor points: the dynamic-resistance construction."""
    x1, x2 = sorted((xa, xb))
    y1, y2 = (ya, yb) if xa <= xb else (yb, ya)
    ax.plot([x1, x2, x2, x1], [y1, y1, y2, y1], color="black", linewidth=1.2, zorder=5)


def note_at(ax, note, frame, fx, fy):
    """White, thin-framed serif note box centred at (fx, fy) axes fractions."""
    installed = {f.name for f in font_manager.fontManager.ttflist}
    family = next((f for f in NOTE_SERIF if f in installed), "serif")
    prop = FontProperties(family=family)
    fontsize = 8.0 * (0.2256 * AX_RECT[2] * FIG_W_PT) / text_width(
        "Voltage across capacitor", 10, prop)
    box_w = text_width(note, fontsize, prop) + 2 * 0.0140 * AX_RECT[2] * FIG_W_PT
    box_h = 0.0925 * AX_H_PT
    fw, fh = box_w / frame.w, box_h / frame.h
    ax.add_patch(FancyBboxPatch((fx - fw / 2, fy - fh / 2), fw, fh,
                                boxstyle=f"round,pad=0,rounding_size={2.0 / frame.w}",
                                mutation_aspect=frame.w / frame.h, transform=ax.transAxes,
                                facecolor="white", edgecolor=NOTE_EDGE, linewidth=1.0,
                                zorder=10, clip_on=False))
    ax.text(fx, fy, note, transform=ax.transAxes, ha="center", va="center_baseline",
            fontproperties=prop, fontsize=fontsize, color="black", zorder=11)


def draw_page(fig, ax, frame, note, note_xy, trace_name, axis_label, y_label,
              path, dpi):
    add_footer(fig, trace_name, axis_label)
    add_y_label(fig, y_label, ax)
    if note:
        note_at(ax, note, frame, *note_xy)
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)


def assert_row(v, i, x0, y0, name):
    """The report quotes values that must exist on an actual export row."""
    ok = (np.abs(v - x0) <= 1e-9) & (np.abs(i - y0) <= max(1e-15, abs(y0) * 1e-6))
    assert np.any(ok), f"{name} {x0, y0} is not an export row"


def main():
    ap = argparse.ArgumentParser(description="Zener I-V Probe pages")
    ap.add_argument("data_file", nargs="?",
                    default=os.path.join(os.path.dirname(__file__),
                                         "..", "netlist", "zener_sweep.txt"))
    ap.add_argument("--out", default=os.path.dirname(__file__))
    ap.add_argument("--dpi", type=int, default=260)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    fsize = choose_font()[1]

    header, data = load_table(a.data_file)
    v = data[:, header.index("V(n002)")]
    i = data[:, header.index("I(D1)")]
    order = np.argsort(v)
    v, i = v[order], i[order]

    for name, (x0, y0) in (("KNEE", KNEE), ("FWD_A", FWD_A), ("FWD_B", FWD_B),
                           ("FWD_5MA", FWD_5MA), ("FWD_55MA", FWD_55MA),
                           ("BRK_Z", BRK_Z), ("REV_C", REV_C), ("REV_E", REV_E),
                           ("SWEEP_END", SWEEP_END)):
        assert_row(v, i, x0, y0, name)

    # ------------------------------------------------------------------ full
    xlo, xhi, ylo, yhi = -5.2, 1.0, -60e-3, 60e-3
    xticks = major_ticks(xlo, xhi, 1.0)
    yticks = major_ticks(ylo, yhi, 10e-3)
    fig, ax, frame = new_page((xlo, xhi), (ylo, yhi),
                              [qty_label(y, "A") for y in yticks])
    style_axes(ax, xticks, [qty_label(x, "V") for x in xticks],
               yticks, [qty_label(y, "A") for y in yticks], minor_between(yticks, 2))
    m = (v >= xlo) & (v <= xhi) & (i >= ylo) & (i <= yhi)
    draw_trace(ax, v[m], i[m], frame)
    draw_page(fig, ax, frame, NOTE, (0.70, 0.66), "I(D1)", r"$V_D$ (V)",
              "Current (A)",
              os.path.join(a.out, "zener_iv_full.png"), a.dpi)

    # ------------------------------------------------------------- forward
    xlo, xhi, ylo, yhi = 0.55, 0.90, 0.0, 60e-3
    xticks = major_ticks(xlo, xhi, 0.05)
    yticks = major_ticks(ylo, yhi, 10e-3)
    fig, ax, frame = new_page((xlo, xhi), (ylo, yhi),
                              [qty_label(y, "A") for y in yticks])
    style_axes(ax, xticks, [qty_label(x, "V") for x in xticks],
               yticks, [qty_label(y, "A") for y in yticks], minor_between(yticks, 2))
    m = (v >= xlo) & (v <= xhi) & (i >= ylo) & (i <= yhi)
    draw_trace(ax, v[m], i[m], frame)
    draw_rtriangle(ax, FWD_A[0], FWD_A[1], FWD_B[0], FWD_B[1])
    mark_point(ax, frame, KNEE[0], KNEE[1], "Knee", fsize,
               dx=-9, dy=10, ha="right", va="bottom")
    mark_point(ax, frame, FWD_A[0], FWD_A[1], "", fsize,
               dx=-9, dy=-10, ha="right", va="top")
    mark_point(ax, frame, FWD_B[0], FWD_B[1], "", fsize,
               dx=-9, dy=10, ha="right", va="bottom")
    mark_simple(ax, FWD_5MA[0], FWD_5MA[1],
                f"({FWD_5MA[0]:.4f} V, {FWD_5MA[1] * 1e3:.4g} mA)", fsize,
                dx=8, dy=-14, ha="left", va="top")
    mark_simple(ax, FWD_55MA[0], FWD_55MA[1],
                f"({FWD_55MA[0]:.4f} V, {FWD_55MA[1] * 1e3:.4g} mA)", fsize,
                dx=-8, dy=-10, ha="right", va="top")
    draw_page(fig, ax, frame, NOTE, (0.18, 0.80), "I(D1)", r"$V_D$ (V)",
              "Current (A)",
              os.path.join(a.out, "zener_forward_zoom.png"), a.dpi)

    # ------------------------------------------------------------- reverse
    xlo, xhi, ylo, yhi = -4.80, -4.55, -64e-3, 0.0
    xticks = major_ticks(xlo, xhi, 0.05)
    yticks = major_ticks(ylo, yhi, 10e-3)
    fig, ax, frame = new_page((xlo, xhi), (ylo, yhi),
                              [qty_label(y, "A") for y in yticks])
    style_axes(ax, xticks, [qty_label(x, "V") for x in xticks],
               yticks, [qty_label(y, "A") for y in yticks], minor_between(yticks, 2))
    m = (v >= xlo) & (v <= xhi) & (i >= ylo) & (i <= yhi)
    draw_trace(ax, v[m], i[m], frame)
    draw_rtriangle(ax, REV_C[0], REV_C[1], REV_E[0], REV_E[1])
    mark_point(ax, frame, BRK_Z[0], BRK_Z[1], r"$V_Z$", fsize,
               dx=10, dy=-10, ha="left", va="top")
    mark_point(ax, frame, REV_C[0], REV_C[1], "C", fsize,
               dx=-10, dy=8, ha="right", va="bottom")
    mark_point(ax, frame, REV_E[0], REV_E[1], "E", fsize,
               dx=-10, dy=8, ha="right", va="bottom")
    mark_point(ax, frame, SWEEP_END[0], SWEEP_END[1], "End of sweep", fsize,
               dx=10, dy=-8, ha="left", va="top")
    draw_page(fig, ax, frame, NOTE, (0.16, 0.80), "I(D1)", r"$V_D$ (V)",
              "Current (A)",
              os.path.join(a.out, "zener_reverse_zoom.png"), a.dpi)

    # ------------------------------------------- Part-2 source-voltage sweep
    reg_src = os.path.join(os.path.dirname(__file__), "..", "netlist",
                           "zener_reg_source.txt")
    header, data = load_table(reg_src)
    v1_reg = data[:, header.index("V1")]
    vout_reg = data[:, header.index("V(2)")]
    order = np.argsort(v1_reg)
    v1_reg, vout_reg = v1_reg[order], vout_reg[order]

    def pick_row(grid, target, tol, name):
        hits = np.where(np.abs(grid - target) <= tol)[0]
        assert len(hits) > 0, f"no export row near {name} = {target}"
        return int(hits[0])

    src_pts = {}
    for name, target in SRC_TARGETS:
        idx = pick_row(v1_reg, target, 5e-3, name)
        src_pts[name] = (float(v1_reg[idx]), float(vout_reg[idx]))

    xlo, xhi, ylo, yhi = 0.0, 20.0, 0.0, 7.0
    xticks = major_ticks(xlo, xhi, 5.0)
    yticks = major_ticks(ylo, yhi, 1.0)
    fig, ax, frame = new_page((xlo, xhi), (ylo, yhi),
                              [qty_label(y, "V") for y in yticks])
    style_axes(ax, xticks, [qty_label(x, "V") for x in xticks],
               yticks, [qty_label(y, "V") for y in yticks],
               minor_between(yticks, 2))
    m = (v1_reg >= xlo) & (v1_reg <= xhi) & (vout_reg >= ylo) & (vout_reg <= yhi)
    draw_trace(ax, v1_reg[m], vout_reg[m], frame)
    for name, (dx, dy, ha, va) in {
            "divider": (-8, 10, "right", "bottom"),
            "knee": (8, -16, "left", "top"),
            "operating": (14, -44, "left", "top"),
            "high_line": (-8, -14, "right", "top")}.items():
        x0, y0 = src_pts[name]
        mark_simple(ax, x0, y0, f"({x0:g} V, {y0:.4f} V)", fsize,
                    dx=dx, dy=dy, ha=ha, va=va)
    draw_page(fig, ax, frame, "Voltage across load resistor", (0.23, 0.86),
              "V(2)", r"$V_1$ (V)", "Voltage (V)",
              os.path.join(a.out, "zener_reg_source.png"), a.dpi)

    # ------------------------------------------- Part-2 load-resistance sweep
    reg_load = os.path.join(os.path.dirname(__file__), "..", "netlist",
                            "zener_reg_load.txt")
    header, data = load_table(reg_load)
    rl_reg = data[:, header.index("RL_VALUE")]
    vout_load = data[:, header.index("V(2)")]
    order = np.argsort(rl_reg)
    rl_reg, vout_load = rl_reg[order], vout_load[order]

    load_pts = {}
    for name, target in LOAD_TARGETS:
        idx = pick_row(rl_reg, target, 1.0, name)
        load_pts[name] = (float(rl_reg[idx]), float(vout_load[idx]))

    def res_label(value):
        return "0" if value == 0 else f"{value / 1000:g}K"

    xlo, xhi, ylo, yhi = 0.0, 10000.0, 0.0, 7.0
    xticks = major_ticks(xlo, xhi, 1000.0)
    yticks = major_ticks(ylo, yhi, 1.0)
    fig, ax, frame = new_page((xlo, xhi), (ylo, yhi),
                              [qty_label(y, "V") for y in yticks])
    style_axes(ax, xticks, [res_label(x) for x in xticks],
               yticks, [qty_label(y, "V") for y in yticks],
               minor_between(yticks, 2))
    m = (rl_reg >= xlo) & (rl_reg <= xhi) & (vout_load >= ylo) & (vout_load <= yhi)
    draw_trace(ax, rl_reg[m], vout_load[m], frame)
    for name, (dx, dy, ha, va) in {
            "heavy": (10, 12, "left", "bottom"),
            "knee": (8, -18, "left", "top"),
            "nominal": (10, 15, "left", "bottom"),
            "light": (-8, 12, "right", "bottom")}.items():
        x0, y0 = load_pts[name]
        mark_simple(ax, x0, y0, f"({x0:g} $\\Omega$, {y0:.4f} V)", fsize,
                    dx=dx, dy=dy, ha=ha, va=va)
    draw_page(fig, ax, frame, "Voltage across load resistor", (0.62, 0.40),
              "V(2)", r"$R_L$ ($\Omega$)", "Voltage (V)",
              os.path.join(a.out, "zener_reg_load.png"), a.dpi)

    # ------------------------------------------------------------ results
    res = {
        "knee": {"v": KNEE[0], "i": KNEE[1]},
        "forward_points": [[FWD_A[0], FWD_A[1]], [FWD_B[0], FWD_B[1]]],
        "forward_5mA": {"v": FWD_5MA[0], "i": FWD_5MA[1]},
        "forward_55mA": {"v": FWD_55MA[0], "i": FWD_55MA[1]},
        "breakdown": {"v": BRK_Z[0], "i": BRK_Z[1]},
        "reverse_points": [[REV_C[0], REV_C[1]], [REV_E[0], REV_E[1]]],
        "sweep_end": {"v": SWEEP_END[0], "i": SWEEP_END[1]},
        "R_F": KNEE[0] / KNEE[1],
        "r_f": (FWD_B[0] - FWD_A[0]) / (FWD_B[1] - FWD_A[1]),
        "R_r": -BRK_Z[0] / -BRK_Z[1],
        "r_r": (REV_E[0] - REV_C[0]) / (REV_E[1] - REV_C[1]),
        "P_Z": abs(REV_E[0] * REV_E[1]),
        "P_Z_max": abs(SWEEP_END[0] * SWEEP_END[1]),
        "regulator": {
            "source_points": {k: {"v1": x, "vo": y}
                              for k, (x, y) in src_pts.items()},
            "load_points": {k: {"rl": x, "vo": y}
                            for k, (x, y) in load_pts.items()},
            "V_Z": 5.6,
            "divider_100": 15.0 * 100.0 / (1000.0 + 100.0),
            "source_threshold": 5.6 * (1.0 + 1000.0 / 1000.0),
            "load_threshold": 5.6 * 1000.0 / (15.0 - 5.6),
            "nominal_IR1": (15.0 - 5.6) / 1000.0,
            "nominal_IL": 5.6 / 1000.0,
            "nominal_IZ": (15.0 - 5.6) / 1000.0 - 5.6 / 1000.0,
            "line_reg_pct": abs(src_pts["high_line"][1] - src_pts["operating"][1])
                            / abs(src_pts["high_line"][0] - src_pts["operating"][0])
                            * 100.0,
            "load_change_pct": abs(load_pts["light"][1] - load_pts["nominal"][1])
                               / load_pts["nominal"][1] * 100.0,
        },
    }
    with open(os.path.join(a.out, "results.json"), "w") as fh:
        json.dump(res, fh, indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
