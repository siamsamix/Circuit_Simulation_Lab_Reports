#!/usr/bin/env python3
"""
plot_ce.py - Probe-style figures for the Experiment 9 report.

Every figure is assembled from the shared pspice_theme.py page (991 x 423 pt,
white background, solid black major grid, dotted minor grid on y, green trace
with hollow white square markers, hollow-marker legend and centred axis label
underneath, thin-framed serif description box).  Where more than one trace is
shown, the Probe colour/marker cycle of the earlier experiments is reused
(green squares, violet triangles, red diamonds, blue circles, cyan triangles).

The report figures are one Probe page each:

  ce_transient_input.png   input V(5) in mV
  ce_transient_output.png  output V(6) in V
  ce_ac_gain.png           gain in dB, 40 Hz to 10 MHz, with the -3 dB levels and bandwidth
  ce_ac_phase.png          phase in degrees
  ce_bypass_compare.png    nominal vs C_E = 100 uF (task 6)
  ce_caps_compare.png      nominal vs C1 = 0.22 uF, C2 = 0.1 uF (task 6)
  ce_variants.png          nominal, R_C, R_2, C_1 and C_2 variations

Data comes from the ngspice raw files in ../netlist (through simulate_ce's
parse_raw) and from results.json.

Usage: /usr/bin/python3 plot_ce.py [--dpi 260]
"""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch

from pspice_theme import (AX_H_PT, AX_RECT, FIG_W_PT, Frame, GREEN,
                          MARKER_FIRST_PT, MARKER_SPACING_PT, NOTE_EDGE,
                          NOTE_SERIF, add_y_label, choose_font, dense_curve,
                          label_widths_pt, major_ticks, minor_between,
                          new_page, qty_label, rect_is_free, style_axes,
                          text_width)
from simulate_ce import parse_raw

HERE = Path(__file__).resolve().parent
NET = HERE.parent / "netlist"
R = json.loads((HERE / "results.json").read_text())

DPI = 260

PURPLE = "#5400ff"                     # second Probe trace colour (as before)
# Trace colour and marker per curve, in drawing order: the theme's green
# squares, then the Probe-like extras already used in exp5/exp6.
TRACE_STYLES = ((GREEN, "s"), (PURPLE, "v"), ("#ff0000", "D"),
                ("#0000ff", "o"), ("#00aaaa", "^"))

# Probe-style x tick labels for the AC sweeps (no unit; the axis title has it).
FREQ_LABELS = {10: "10", 100: "100", 1e3: "1K", 1e4: "10K",
               1e5: "100K", 1e6: "1M", 1e7: "10M", 1e8: "100M"}
# Probe-style labels with units on the linear frequency-response page
# (40 Hz to 10 MHz, as the PSpice axis reads).
GAIN_FREQ_LABELS = {40: "40Hz", 100: "100Hz", 1e3: "1.0KHz",
                    1e4: "10KHz", 1e5: "100KHz", 1e6: "1.0MHz",
                    1e7: "10MHz"}


# --------------------------------------------------------------------------- #
# Geometry: a frame whose x axis is logarithmic in data units
# --------------------------------------------------------------------------- #
class LogXFrame(Frame):
    """Like Frame, but x positions on the page follow log10(x)."""

    def __init__(self, xmin, xmax, ymin, ymax, w_pt, h_pt):
        super().__init__(xmin, xmax, ymin, ymax, w_pt, h_pt)
        self.lx0, self.lx1 = np.log10(xmin), np.log10(xmax)

    def to_pt(self, x, y):
        x_pt = (np.log10(np.asarray(x)) - self.lx0) / (self.lx1 - self.lx0) * self.w
        y_pt = (np.asarray(y) - self.ymin) / (self.ymax - self.ymin) * self.h
        return x_pt, y_pt


def marker_positions(t, y, frame, first_pt):
    """Points spaced at a constant on-screen distance along the plotted curve."""
    x_pt, y_pt = frame.to_pt(t, y)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x_pt), np.diff(y_pt)))])
    marks = np.arange(first_pt, s[-1], MARKER_SPACING_PT)
    return np.interp(marks, s, t), np.interp(marks, s, y)


def draw_trace(ax, x, y, frame, color, marker, zorder, first_pt):
    """Solid trace with hollow white markers (coloured rims) along the curve."""
    ax.plot(x, y, color=color, linewidth=2.6, solid_joinstyle="round", zorder=zorder)
    mx, my = marker_positions(x, y, frame, first_pt)
    ax.plot(mx, my, linestyle="none", marker=marker, markersize=4.4,
            markeredgewidth=1.1, markerfacecolor="white", markeredgecolor=color,
            zorder=zorder)


# --------------------------------------------------------------------------- #
# Time axis helpers (Probe-style 1-2-5 ticks, shared unit)
# --------------------------------------------------------------------------- #
def time_ticks(tmin, tmax, target=6):
    raw = (tmax - tmin) / target
    base = 10.0 ** np.floor(np.log10(raw))
    step = next(m * base for m in (1, 2, 5, 10) if m * base >= raw * (1 - 1e-9))
    first = np.ceil(tmin / step - 1e-9) * step
    n = int(np.floor((tmax - first) / step + 1e-9)) + 1
    return [round(first + k * step, 15) for k in range(n)]


def time_label(value):
    """Tick label for a time already expressed in milliseconds."""
    return f"{round(value, 9):g}ms"


# --------------------------------------------------------------------------- #
# Notes and legend footer (theme-consistent, from the exp5/exp7 scripts)
# --------------------------------------------------------------------------- #
def note_fontsize(prop):
    return 8.0 * (0.2256 * AX_RECT[2] * FIG_W_PT) / text_width(
        "Voltage across capacitor", 10, prop)


def note_prop():
    installed = {f.name for f in font_manager.fontManager.ttflist}
    return FontProperties(family=next((f for f in NOTE_SERIF if f in installed),
                                      "serif"))


def add_note_at(ax, note, frame, curve_pts, avoid_rects, prefer, fsize, prop,
                color="black", avoid_curves=True):
    """White thin-framed serif note at `prefer`, moved to the nearest free spot."""
    box_w = text_width(note, fsize, prop) + 2 * 0.0140 * AX_RECT[2] * FIG_W_PT
    box_h = 0.0925 * AX_H_PT
    m = 3.0
    no_curve = (np.empty(0), np.empty(0))

    def free(cx, cy):
        return rect_is_free((cx - box_w / 2, cy - box_h / 2,
                             cx + box_w / 2, cy + box_h / 2),
                            curve_pts if avoid_curves else no_curve,
                            avoid_rects, m, frame)

    cx, cy = prefer[0] * frame.w, prefer[1] * frame.h
    if not free(cx, cy):
        xs = np.arange(box_w / 2 + m, frame.w - box_w / 2 - m + 1e-9, 3.0)
        ys = np.arange(box_h / 2 + m, frame.h - box_h / 2 - m + 1e-9, 3.0)
        gx, gy = np.meshgrid(xs, ys)
        for i in np.argsort(np.hypot(gx - cx, gy - cy), axis=None):
            if free(gx.flat[i], gy.flat[i]):
                cx, cy = gx.flat[i], gy.flat[i]
                break

    fx, fy, fw, fh = cx / frame.w, cy / frame.h, box_w / frame.w, box_h / frame.h
    ax.add_patch(FancyBboxPatch((fx - fw / 2, fy - fh / 2), fw, fh,
                                boxstyle=f"round,pad=0,rounding_size={2.0 / frame.w}",
                                mutation_aspect=frame.w / frame.h,
                                transform=ax.transAxes, facecolor="white",
                                edgecolor=NOTE_EDGE, linewidth=1.0, zorder=10,
                                clip_on=False))
    ax.text(fx, fy, note, transform=ax.transAxes, ha="center",
            va="center_baseline", fontproperties=prop, fontsize=fsize,
            color=color, zorder=11)


def _legend_row(fig, entries, x0, y, gap):
    fsize = choose_font()[1]
    widths = label_widths_pt([name for _, _, name in entries], fsize)
    x = x0
    for (marker, edge, name), w in zip(entries, widths):
        fig.add_artist(Line2D([x], [y], marker=marker, markersize=4.4,
                              markeredgewidth=1.1, markerfacecolor="white",
                              markeredgecolor=edge, linestyle="none",
                              transform=fig.transFigure))
        fig.text(x + 0.0084, y, name, ha="left", va="center", color="black")
        x += 0.0084 + w / FIG_W_PT + gap


def add_legend_footer(fig, entries, axis_label, ax):
    """Hollow-marker legend row at the left edge of the axes, axis label centred."""
    _legend_row(fig, entries, ax.get_position().x0, 0.0314, 0.020)
    fig.text(0.491, 0.0137, axis_label, ha="center", va="center", color="black")


def add_family_footer(fig, entries, axis_label, ax):
    """Legend on its own row with the centred axis label below, for wide legends."""
    _legend_row(fig, entries, ax.get_position().x0, 0.050, 0.018)
    fig.text(0.491, 0.016, axis_label, ha="center", va="center", color="black")


def value_tag(ax, x, y, text, prop, ha="center", va="center", fsize=8.5,
              color="black"):
    """Small framed Probe-like read-out tag in data coordinates."""
    ax.text(x, y, text, fontproperties=prop, fontsize=fsize, ha=ha, va=va,
            color=color, zorder=12,
            bbox=dict(boxstyle="round,pad=0.28", facecolor="white",
                      edgecolor=NOTE_EDGE, linewidth=0.8))


def freq_text(hz):
    """Frequency with the engineering prefix used on the AC plots."""
    for scale, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz"), (1.0, "Hz")):
        if abs(hz) >= scale * 0.9995:
            return f"{hz / scale:.4g} {unit}"
    return f"{hz:.4g} Hz"


def time_text(ms):
    """Time in milliseconds for the transient read-outs."""
    return f"{ms:.4g} ms"


def _curve_sat(frame, curve_pts, pad=3):
    """Summed-area table of the curve mask grown by `pad` pt (no-touch zones)."""
    W = int(np.ceil(frame.w)) + 1
    H = int(np.ceil(frame.h)) + 1
    occ = np.zeros((H, W), dtype=bool)
    cx, cy = curve_pts
    inb = (cx >= 0) & (cx < W) & (cy >= 0) & (cy < H)
    occ[np.round(cy[inb]).astype(int), np.round(cx[inb]).astype(int)] = True
    grown = np.zeros_like(occ)
    for dy in range(-pad, pad + 1):
        for dx in range(-pad, pad + 1):
            ys0, ys1 = max(0, -dy), min(H, H - dy)
            xs0, xs1 = max(0, -dx), min(W, W - dx)
            grown[ys0 + dy:ys1 + dy, xs0 + dx:xs1 + dx] |= occ[ys0:ys1, xs0:xs1]
    sat = np.zeros((H + 1, W + 1), dtype=np.int32)
    sat[1:, 1:] = grown.astype(np.int32).cumsum(0).cumsum(1)
    return sat


def _sat_sums(sat, x0, y0, x1, y1):
    """Occupied cells inside each rectangle given in page points."""
    h, w = sat.shape
    ix0 = np.clip(np.floor(x0).astype(int), 0, w - 1)
    iy0 = np.clip(np.floor(y0).astype(int), 0, h - 1)
    ix1 = np.clip(np.ceil(x1).astype(int), 0, w - 1)
    iy1 = np.clip(np.ceil(y1).astype(int), 0, h - 1)
    return sat[iy1, ix1] - sat[iy0, ix1] - sat[iy1, ix0] + sat[iy0, ix0]


def coord_tag(ax, frame, x, y, text, sat, prop, fsize, color="black",
              marker_r=3.25, avoid_rects=None, avoid_curves=True):
    """Grey-framed (x, y) read-out placed as close to the point as the curves allow."""
    if avoid_rects is None:
        avoid_rects = []
    fsize = 0.8 * fsize
    pad = 0.28 * fsize
    box_w = text_width(text, fsize, prop) + 2 * pad
    box_h = 1.32 * fsize + 2 * pad
    px, py = (float(v) for v in frame.to_pt(x, y))
    avoid = list(avoid_rects) + [(px - marker_r, py - marker_r,
                                  px + marker_r, py + marker_r)]
    m = 2.0

    xs = np.arange(box_w / 2 + m, frame.w - box_w / 2 - m + 1e-9, 2.5)
    ys = np.arange(box_h / 2 + m, frame.h - box_h / 2 - m + 1e-9, 2.5)
    gx, gy = np.meshgrid(xs, ys)
    x0, x1 = gx - box_w / 2, gx + box_w / 2
    y0, y1 = gy - box_h / 2, gy + box_h / 2
    ok = np.ones_like(gx, dtype=bool)
    if avoid_curves:
        ok &= _sat_sums(sat, x0, y0, x1, y1) == 0
    for ax0, ay0, ax1, ay1 in avoid:
        ok &= ((x1 + m <= ax0) | (x0 - m >= ax1) |
               (y1 + m <= ay0) | (y0 - m >= ay1))
    dx = np.maximum(np.maximum(x0 - px, px - x1), 0.0)
    dy = np.maximum(np.maximum(y0 - py, py - y1), 0.0)
    dist = np.hypot(dx, dy)
    dist[~ok] = np.inf
    i = int(np.argmin(dist))
    if np.isfinite(dist.flat[i]):
        cx, cy = float(gx.flat[i]), float(gy.flat[i])
    else:
        cx, cy = px, py

    fx, fy, fw, fh = cx / frame.w, cy / frame.h, box_w / frame.w, box_h / frame.h
    ax.add_patch(FancyBboxPatch((fx - fw / 2, fy - fh / 2), fw, fh,
                                boxstyle=f"round,pad=0,rounding_size={2.0 / frame.w}",
                                mutation_aspect=frame.w / frame.h,
                                transform=ax.transAxes, facecolor="white",
                                edgecolor=NOTE_EDGE, linewidth=1.0, zorder=10,
                                clip_on=False))
    ax.text(fx, fy, text, transform=ax.transAxes, ha="center",
            va="center_baseline", fontproperties=prop, fontsize=fsize,
            color=color, zorder=11)
    rect = (cx - box_w / 2, cy - box_h / 2, cx + box_w / 2, cy + box_h / 2)
    avoid_rects.append(rect)
    print(f"  read-out {text}: {dist.flat[i]:.1f} pt from point")
    return rect


# --------------------------------------------------------------------------- #
# Page assembly
# --------------------------------------------------------------------------- #
def save_page(fig, path):
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)




def transient_page(out, column, yunit, lim, step, legend, note,
                   tmin=37.0, tmax=40.0):
    """One transient page: input (mV) or output (V) against time in ms."""
    d = parse_raw(NET / "ce_nominal_tran.raw")
    t = d["time"] * 1e3
    v = d[column] * (1e3 if yunit == "mV" else 1.0)
    m = (t >= tmin) & (t <= tmax)
    t, v = t[m], v[m]

    y_majors = major_ticks(-lim, lim, step)
    y_labels = [qty_label(y, yunit) for y in y_majors]
    y_minors = minor_between(y_majors, 5 if step >= 1 else 4)

    xticks = time_ticks(tmin, tmax, 6)
    xlabels = [time_label(x) for x in xticks]

    # a little headroom above the extreme ticks keeps their labels off the page edge
    pad = 0.12 * lim
    fig, ax, frame = new_page((tmin, tmax), (-lim - pad, lim + pad), y_labels)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    draw_trace(ax, t, v, frame, GREEN, "s", 4, MARKER_FIRST_PT)

    prop = note_prop()
    add_note_at(ax, note, frame, dense_curve(t, v, frame), [], (0.72, 0.70),
                note_fontsize(prop), prop)

    add_legend_footer(fig, [("s", GREEN, legend)], "Time (ms)", ax)
    add_y_label(fig, f"Voltage ({yunit})", ax)
    save_page(fig, out)


def transient_combined_page(out, lim=4.0, step=1.0, tmin=37.0, tmax=40.0):
    """Input and output on one page, both in mV, so the gain reads off directly."""
    d = parse_raw(NET / "ce_nominal_tran.raw")
    t = d["time"] * 1e3
    vin = d["v(5)"] * 1e3
    vout = d["v(6)"] * 1e3
    m = (t >= tmin) & (t <= tmax)
    t, vin, vout = t[m], vin[m], vout[m]

    y_majors = major_ticks(-lim, lim, step)
    y_labels = [qty_label(y, "mV") for y in y_majors]
    y_minors = minor_between(y_majors, 5 if step >= 1 else 4)

    xticks = time_ticks(tmin, tmax, 6)
    xlabels = [time_label(x) for x in xticks]

    pad = 0.12 * lim
    fig, ax, frame = new_page((tmin, tmax), (-lim - pad, lim + pad), y_labels)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)

    # output first so the smaller input trace stays on top where they cross
    draw_trace(ax, t, vout, frame, "#0000ff", "o", 4, MARKER_FIRST_PT)
    draw_trace(ax, t, vin, frame, "#ff0000", "D", 5, MARKER_FIRST_PT)

    prop = note_prop()
    fsize = note_fontsize(prop)

    # Reported data points: the positive and negative peaks of both traces.
    # The input peaks are taken from the first displayed cycle (left side);
    # the output peaks come from the last displayed cycle so both output
    # read-outs and their marked points sit on the right-hand side.
    i_in_max, i_in_min = int(np.argmax(vin)), int(np.argmin(vin))
    last = np.flatnonzero(t >= 39.5)
    i_out_max = int(last[np.argmax(vout[last])])
    i_out_min = int(last[np.argmin(vout[last])])
    p_in, p_out = dense_curve(t, vin, frame), dense_curve(t, vout, frame)
    pts = (np.concatenate([p_in[0], p_out[0]]), np.concatenate([p_in[1], p_out[1]]))
    sat = _curve_sat(frame, pts)
    avoid = []
    peaks = ((t[i_out_min], vout[i_out_min], "#0000ff"),
             (t[i_in_min], vin[i_in_min], "#ff0000"),
             (t[i_in_max], vin[i_in_max], "#ff0000"),
             (t[i_out_max], vout[i_out_max], "#0000ff"))
    for x, y, color in peaks:
        ax.plot([x], [y], linestyle="none", marker="o", markersize=6.5,
                markerfacecolor=color, markeredgecolor="black",
                markeredgewidth=1.1, zorder=15)
    for x, y, color in peaks:
        coord_tag(ax, frame, x, y,
                  f"({time_text(x)}, {y:.4f} mV)", sat, prop, fsize,
                  color=color, marker_r=3.25, avoid_rects=avoid,
                  avoid_curves=False)

    # Put each waveform note next to its own trace (overlapping the curves is
    # allowed); only the read-out tags are kept clear.
    in_note = f"Input waveform ({np.ptp(vin):.4f} mVpp)"
    out_note = f"Output waveform ({np.ptp(vout):.4f} mVpp)"
    in_x, in_y = frame.to_pt(38.125, 2.75)
    out_x, out_y = frame.to_pt(39.35, 3.72)
    add_note_at(ax, in_note, frame, pts, avoid,
                (in_x / frame.w, in_y / frame.h), fsize, prop,
                color="#ff0000", avoid_curves=False)
    add_note_at(ax, out_note, frame, pts, avoid,
                (out_x / frame.w, out_y / frame.h), fsize, prop,
                color="#0000ff", avoid_curves=False)

    add_legend_footer(fig, [("D", "#ff0000", "V(5)"), ("o", "#0000ff", "V(6)")],
                      "Time (ms)", ax)
    add_y_label(fig, "Voltage (mV)", ax)
    save_page(fig, out)


def ac_gain_page(out):
    """Normalized input and voltage gain in dB against frequency, with both corners."""
    d = parse_raw(NET / "ce_nominal_ac.raw")
    f = d["frequency"].real
    # Normalized Probe expressions: input reference DB(V(5)/V(5)) and gain DB(V(6)/V(5)).
    db_in = 20 * np.log10(np.abs(d["v(5)"] / d["v(5)"]))
    db_out = 20 * np.log10(np.abs(d["v(6)"] / d["v(5)"]))

    a = R["nominal"]["ac"]
    fl, fh = a["fl"], a["fh"]
    mid_db = 20 * np.log10(a["midband"])
    lower_db = mid_db - 3.0

    xlim, ylim = (40.0, 10e6), (0.0, 5.0)
    y_majors = major_ticks(0, 5, 1)
    y_labels = ["0" if y == 0 else f"{y:.1f}" for y in y_majors]
    y_minors = minor_between(y_majors, 5)
    xticks = sorted(GAIN_FREQ_LABELS)
    xlabels = [GAIN_FREQ_LABELS[x] for x in xticks]

    fig, ax, fr0 = new_page(xlim, ylim, y_labels)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LogXFrame(xlim[0], xlim[1], ylim[0], ylim[1], fr0.w, fr0.h)

    # Dotted vertical grid at 3x each decade, as on the Probe page.
    for fx in (3e2, 3e3, 3e4, 3e5, 3e6):
        if xlim[0] < fx < xlim[1]:
            ax.axvline(fx, color="black", lw=0.6, ls=(0, (1.2, 1.2)), zorder=1)

    # The sweep is sampled logarithmically; add the exact axis endpoints so the
    # trace starts and ends on the frame border.
    m = (f >= xlim[0]) & (f <= xlim[1])
    ff = np.concatenate([[xlim[0]], f[m], [xlim[1]]])
    db_out = np.concatenate([
        [np.interp(np.log10(xlim[0]), np.log10(f), db_out)],
        db_out[m],
        [np.interp(np.log10(xlim[1]), np.log10(f), db_out)]])
    db_in = np.zeros_like(ff)

    draw_trace(ax, ff, db_in, frame, "#ff0000", "D", 4, MARKER_FIRST_PT)
    draw_trace(ax, ff, db_out, frame, "#0000ff", "o", 5, MARKER_FIRST_PT)

    # midband and -3 dB levels, with the lower and upper corners
    ax.axhline(mid_db, color="black", lw=0.8, ls=(0, (1.6, 2.4)), zorder=3)
    ax.axhline(lower_db, color="black", lw=0.8, ls=(0, (4.5, 3.0)), zorder=3)
    ax.axvline(fl, color="black", lw=0.8, ls=(0, (4.5, 3.0)), zorder=3)
    ax.axvline(fh, color="black", lw=0.8, ls=(0, (4.5, 3.0)), zorder=3)
    i_mid = int(np.argmax(db_out))
    ax.plot([ff[i_mid]], [db_out[i_mid]], linestyle="none", marker="o",
            markersize=6.5, markerfacecolor="black", markeredgecolor="black",
            zorder=8)
    for fx in (fl, fh):
        ax.plot([fx], [lower_db], linestyle="none", marker="o",
                markersize=5.5, markerfacecolor="black", markeredgecolor="black",
                markeredgewidth=1.0, zorder=8)

    prop = note_prop()
    tag_size = note_fontsize(prop)
    p_in, p_out = dense_curve(ff, db_in, frame), dense_curve(ff, db_out, frame)
    pts = (np.concatenate([p_in[0], p_out[0]]),
           np.concatenate([p_in[1], p_out[1]]))
    # The gain labels may cover the 0 dB input reference line, but not the gain trace.
    sat = _curve_sat(frame, p_out)
    avoid = []
    coord_tag(ax, frame, ff[i_mid], db_out[i_mid],
              f"({freq_text(ff[i_mid])}, {mid_db:.2f} dB)", sat, prop,
              tag_size, marker_r=3.25, avoid_rects=avoid)
    for fx in (fl, fh):
        coord_tag(ax, frame, fx, lower_db,
                  f"({freq_text(fx)}, {lower_db:.2f} dB)", sat, prop,
                  tag_size, marker_r=2.75, avoid_rects=avoid)

    gain_x, gain_y = frame.to_pt(120e3, 4.55)
    add_note_at(ax, "Voltage gain", frame, pts, avoid,
                (gain_x / frame.w, gain_y / frame.h), note_fontsize(prop), prop,
                color="#0000ff")

    add_note_at(ax, f"BW = {a['bw'] / 1e6:.2f} MHz (fH - fL)",
                frame, pts, avoid, (0.58, 0.58), note_fontsize(prop), prop)

    add_legend_footer(fig, [("D", "#ff0000", "DB(V(5)/V(5))"),
                            ("o", "#0000ff", "DB(V(6)/V(5))")],
                      "Frequency (Hz)", ax)
    add_y_label(fig, "Gain (dB)", ax)
    save_page(fig, out)


def ac_phase_page(out):
    """Phase in degrees against frequency."""
    d = parse_raw(NET / "ce_nominal_ac.raw")
    f = d["frequency"].real
    phase = np.unwrap(np.angle(d["v(6)"] / d["v(5)"])) * 180 / np.pi
    a = R["nominal"]["ac"]

    xlim, ylim = (10.0, 1e8), (-280.0, 20.0)
    y_majors = [-270.0, -180.0, -90.0, 0.0]
    y_labels = [f"{y:g}" for y in y_majors]
    y_minors = minor_between(y_majors, 3)
    xticks = sorted(FREQ_LABELS)
    xlabels = [FREQ_LABELS[x] for x in xticks]

    fig, ax, fr0 = new_page(xlim, ylim, y_labels)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LogXFrame(xlim[0], xlim[1], ylim[0], ylim[1], fr0.w, fr0.h)

    ax.axhline(-180, color="black", lw=0.8, ls=(0, (1.6, 2.4)), zorder=3)
    ax.axhline(-270, color="black", lw=0.8, ls=(0, (1.6, 2.4)), zorder=3)
    draw_trace(ax, f, phase, frame, GREEN, "s", 4, MARKER_FIRST_PT)

    prop = note_prop()
    tag_size = note_fontsize(prop)
    logf = np.log10(f)
    points = [(2e3, float(np.interp(np.log10(2e3), logf, phase))),
              (a["fh"], float(np.interp(np.log10(a["fh"]), logf, phase))),
              (float(f[-1]), float(phase[-1]))]
    for px, py in points:
        ax.plot([px], [py], linestyle="none", marker="o",
                markersize=6.0, markerfacecolor="black", markeredgecolor="black",
                zorder=15)
    sat = _curve_sat(frame, dense_curve(f, phase, frame))
    avoid = []
    for px, py in points:
        coord_tag(ax, frame, px, py,
                  f"({freq_text(px)}, {py:.1f} deg)", sat, prop, tag_size,
                  marker_r=3.0, avoid_rects=avoid)

    add_legend_footer(fig, [("s", GREEN, "VP(V(6)/V(5))")],
                      "Frequency (Hz)", ax)
    add_y_label(fig, "Phase (degrees)", ax)
    save_page(fig, out)


def family_page(out, keys, labels, xlim, ylim, step, ytitle, note=None):
    """One page with one dB-gain curve per entry of `keys` (results.json)."""
    y_majors = major_ticks(ylim[0], ylim[1], step)
    y_labels = [f"{y:g}" for y in y_majors]
    y_minors = minor_between(y_majors, 4)

    # pad the plotted range past the extreme ticks so their labels stay on the page
    pad = 0.06 * (ylim[1] - ylim[0])
    dlim = (ylim[0] - pad, ylim[1] + pad)

    exps = (int(round(np.log10(xlim[0]))), int(round(np.log10(xlim[1]))))
    xticks = [10.0 ** k for k in range(exps[0], exps[1] + 1)]
    xlabels = [FREQ_LABELS[x] for x in xticks]

    fig, ax, fr0 = new_page(xlim, dlim, y_labels)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LogXFrame(xlim[0], xlim[1], dlim[0], dlim[1], fr0.w, fr0.h)

    curves = []
    for key in keys:
        a = R[key]["ac"]
        f = np.asarray(a["f"])
        g = np.asarray(a["gain"])
        m = (f >= xlim[0]) & (f <= xlim[1])
        curves.append((f[m], 20 * np.log10(g[m])))

    count = len(curves)
    for k in reversed(range(count)):
        color, marker = TRACE_STYLES[k % len(TRACE_STYLES)]
        draw_trace(ax, curves[k][0], curves[k][1], frame, color, marker,
                   max(4 - k, 1), MARKER_FIRST_PT + k * MARKER_SPACING_PT / count)

    prop = note_prop()
    if note:
        pts = [dense_curve(x, y, frame) for x, y in curves]
        every = (np.concatenate([p[0] for p in pts]),
                 np.concatenate([p[1] for p in pts]))
        add_note_at(ax, note, frame, every, [], (0.72, 0.62),
                    note_fontsize(prop), prop)

    entries = [(TRACE_STYLES[k % len(TRACE_STYLES)][1],
                TRACE_STYLES[k % len(TRACE_STYLES)][0], labels[k])
               for k in range(count)]
    add_family_footer(fig, entries, "Frequency (Hz)", ax)
    add_y_label(fig, ytitle, ax)
    save_page(fig, out)


def comparison_page(out, key, labels, ylim, step):
    """Nominal and one capacitor variant on a Probe-style frequency-response page.

    `labels` gives the two legend entries (nominal, variant).  Both the lower
    cutoff crossing (midband - 3 dB) and the midband gain point are marked and
    tagged for each curve, since those are the values compared in the report.
    """
    y_majors = major_ticks(ylim[0], ylim[1], step)
    y_labels = [f"{y:g}" for y in y_majors]
    y_minors = minor_between(y_majors, 4)
    xlim = (10.0, 1e8)
    xticks = sorted(FREQ_LABELS)
    xlabels = [FREQ_LABELS[x] for x in xticks]

    fig, ax, fr0 = new_page(xlim, ylim, y_labels)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LogXFrame(xlim[0], xlim[1], ylim[0], ylim[1], fr0.w, fr0.h)

    curves = []
    for k in ("nominal", key):
        a = R[k]["ac"]
        f = np.asarray(a["f"])
        g = np.asarray(a["gain"])
        m = (f >= xlim[0]) & (f <= xlim[1])
        curves.append((f[m], g[m], 20 * np.log10(g[m]), a))

    for idx, (f, g, db, a) in enumerate(curves):
        color, marker = TRACE_STYLES[idx % len(TRACE_STYLES)]
        draw_trace(ax, f, db, frame, color, marker, 5 - idx,
                   MARKER_FIRST_PT + idx * MARKER_SPACING_PT / 2)

    prop = note_prop()
    tag_size = note_fontsize(prop)
    pts = [dense_curve(f, db, frame) for f, _, db, _ in curves]
    every = (np.concatenate([p[0] for p in pts]),
             np.concatenate([p[1] for p in pts]))
    sat = _curve_sat(frame, every)
    avoid = []
    for idx, (f, g, db, a) in enumerate(curves):
        color, _ = TRACE_STYLES[idx % len(TRACE_STYLES)]
        i_mid = int(np.argmax(db))
        mid_db = db[i_mid]
        fl = a["fl"]
        ax.plot([f[i_mid]], [mid_db], linestyle="none", marker="o",
                markersize=6.5, markerfacecolor=color, markeredgecolor="black",
                markeredgewidth=1.1, zorder=12)
        ax.plot([fl], [mid_db - 3], linestyle="none", marker="o",
                markersize=5.5, markerfacecolor=color, markeredgecolor="black",
                markeredgewidth=1.0, zorder=12)
        coord_tag(ax, frame, f[i_mid], mid_db,
                  f"({freq_text(f[i_mid])}, {mid_db:.2f} dB)", sat, prop,
                  tag_size, color=color, marker_r=3.25, avoid_rects=avoid)
        coord_tag(ax, frame, fl, mid_db - 3,
                  f"({freq_text(fl)}, {mid_db - 3:.2f} dB)", sat, prop,
                  tag_size, color=color, marker_r=2.75, avoid_rects=avoid)

    entries = [(TRACE_STYLES[0][1], TRACE_STYLES[0][0], labels[0]),
               (TRACE_STYLES[1][1], TRACE_STYLES[1][0], labels[1])]
    add_family_footer(fig, entries, "Frequency (Hz)", ax)
    add_y_label(fig, "Gain (dB)", ax)
    save_page(fig, out)


def main():
    global DPI
    parser = argparse.ArgumentParser(
        description="PSpice/Probe-style figures for the CE amplifier report")
    parser.add_argument("--dpi", type=int, default=260)
    args = parser.parse_args()
    DPI = args.dpi

    tran = R["nominal"]["tran"]
    transient_combined_page(HERE / "ce_transient.png", lim=4.0, step=1.0)

    ac_gain_page(HERE / "ce_ac_gain.png")
    ac_phase_page(HERE / "ce_ac_phase.png")

    comparison_page(HERE / "ce_bypass_compare.png", "bypass_100u",
                    ["nominal (C_E absent)", "C_E = 100 \u00b5F"],
                    (-20.0, 50.0), 10.0)
    comparison_page(HERE / "ce_caps_compare.png", "caps_changed",
                    ["nominal (C1 = 1 \u00b5F, C2 = 0.82 \u00b5F)",
                     "C1 = 0.22 \u00b5F, C2 = 0.1 \u00b5F"],
                    (-50.0, 10.0), 10.0)

    family_page(HERE / "ce_variants.png",
                ["nominal", "rc_1k2", "r2_5k6", "c1_220n", "c2_100n"],
                ["nominal", "RC = 1.2 k\u03a9", "R2 = 5.6 k\u03a9",
                 "C1 = 0.22 \u00b5F", "C2 = 0.1 \u00b5F"],
                (10.0, 1e8), (-25.0, 10.0), 5, "Gain (dB)")

    print("figures written to", HERE)


if __name__ == "__main__":
    main()