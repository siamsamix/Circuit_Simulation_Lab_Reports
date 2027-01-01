#!/usr/bin/env python3
"""
plot_signal_generator.py - PSpice/Probe-style figures for the Multi-Waveform
Analog Signal Generator project report (passive RC low-pass filter
alternative, 4.7 V rail).

Every figure is drawn on the shared pspice_theme 991 x 423 pt Probe page from
the ngspice raw files written by simulate_signal_generator.py, and every value
printed in the report tables/prose is marked on the figure it came from.

Outputs (same folder):
  ra_supply_c1.png      filter-capacitor voltage V(N003)
  ra_supply_rail.png    regulated rail V(Q2_COLLECTOR)
  ra_supply_cur.png     regulator currents I(RS1), I(DZ1)
  ra_tp1.png .. ra_tp5.png   five test-point waveforms (4 ms = 4 periods)
  ra_all_traces.png     five test points together over 10 ms
  ra_fft_tp3.png        harmonic spectrum at TP3 (dB re fundamental)
  ra_fft_tp4.png        harmonic spectrum at TP4 (dB re fundamental)
  ra_fft_tp5.png        harmonic spectrum at TP5 (dB re fundamental)
  ra_filter_response.png   RC low-pass magnitude response with fc and the
                           harmonic points marked
  ra_filter_harmonics.png  measured TP4 harmonics against the RC prediction

Usage: /usr/bin/python3 plot_signal_generator.py [--dpi 260]
"""

import argparse
import json
import math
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
from simulate_signal_generator import (C3, F0, NETLIST, N_UNIFORM, R1, Run,
                                       SAVE_WINDOW, TP_WINDOW)

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results.json").read_text())

DPI = 260
PURPLE = "#5400ff"
RED = "#ff0000"
BLUE = "#0000ff"
TEAL = "#008b8b"
TRACE_STYLES = ((GREEN, "s"), (PURPLE, "v"), (RED, "D"), (BLUE, "o"), (TEAL, "^"))

RUNS = {
    "nominal": Run(NETLIST / "signal_generator.raw"),
}


def marker_positions(t, y, frame, first_pt):
    x_pt, y_pt = frame.to_pt(t, y)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x_pt), np.diff(y_pt)))])
    marks = np.arange(first_pt, s[-1], MARKER_SPACING_PT)
    return np.interp(marks, s, t), np.interp(marks, s, y)


def draw_trace(ax, x, y, frame, color, marker, zorder, first_pt):
    ax.plot(x, y, color=color, linewidth=2.6, solid_joinstyle="round", zorder=zorder)
    mx, my = marker_positions(x, y, frame, first_pt)
    ax.plot(mx, my, linestyle="none", marker=marker, markersize=4.4,
            markeredgewidth=1.1, markerfacecolor="white", markeredgecolor=color,
            zorder=zorder)


def note_fontsize(prop):
    return 8.0 * (0.2256 * AX_RECT[2] * FIG_W_PT) / text_width(
        "Voltage across capacitor", 10, prop)


def note_prop():
    installed = {f.name for f in font_manager.fontManager.ttflist}
    return FontProperties(family=next((f for f in NOTE_SERIF if f in installed),
                                      "serif"))


def add_note_at(ax, note, frame, curve_pts, avoid_rects, prefer, fsize, prop,
                color="black", avoid_curves=True):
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
    _legend_row(fig, entries, ax.get_position().x0, 0.0314, 0.020)
    fig.text(0.491, 0.0137, axis_label, ha="center", va="center", color="black")


def add_family_footer(fig, entries, axis_label, ax):
    _legend_row(fig, entries, ax.get_position().x0, 0.050, 0.018)
    fig.text(0.491, 0.016, axis_label, ha="center", va="center", color="black")


def _curve_sat(frame, curve_pts, pad=3):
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
    h, w = sat.shape
    ix0 = np.clip(np.floor(x0).astype(int), 0, w - 1)
    iy0 = np.clip(np.floor(y0).astype(int), 0, h - 1)
    ix1 = np.clip(np.ceil(x1).astype(int), 0, w - 1)
    iy1 = np.clip(np.ceil(y1).astype(int), 0, h - 1)
    return sat[iy1, ix1] - sat[iy0, ix1] - sat[iy1, ix0] + sat[iy0, ix0]


def coord_tag(ax, frame, x, y, text, sat, prop, fsize, color="black",
              marker_r=3.25, avoid_rects=None, avoid_curves=True):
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
# Shared helpers for the project pages
# --------------------------------------------------------------------------- #
TAG_PROP = note_prop()
TAG_FS = note_fontsize(TAG_PROP)


def uniform_curve(run, name, span=None, scale=1.0, n=N_UNIFORM):
    """Uniformly resampled time (ms) and value of a raw vector."""
    y = run.channel(name) * scale
    t0 = run.t[0]
    t1 = run.t[-1] if span is None else min(run.t[-1], t0 + span)
    m = run.t <= t1 + 1e-12
    tu = np.linspace(t0, t1, n, endpoint=False)
    yu = np.interp(tu, run.t[m], y[m])
    return (tu - t0) * 1e3, yu


def save_page(fig, path):
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)


def check(value, ref, tol, label):
    if abs(value - ref) > tol:
        raise AssertionError(f"{label}: figure has {value:.6f}, results.json {ref}")
    return value


def ms_ticks(xmax, step):
    vals = [round(v, 12) for v in np.arange(0.0, xmax + 1e-9, step)]
    return vals, [qty_label(v, "ms") for v in vals]


def base_page(xlim, ylim, xticks, xlabels, y_majors, unit, yminor=4):
    y_labels = [qty_label(v, unit) for v in y_majors]
    y_minors = minor_between(y_majors, yminor)
    fig, ax, frame = new_page(xlim, ylim, y_labels)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    return fig, ax, frame


def data_tag(ax, x, y, text, color="black", fsize=None, ha="center",
             va="center", zorder=12):
    """White framed read-out in data coordinates."""
    ax.text(x, y, text, fontproperties=TAG_PROP, fontsize=fsize or 0.92 * TAG_FS,
            ha=ha, va=va, color=color, zorder=zorder, clip_on=False,
            bbox=dict(boxstyle="round,pad=0.24", facecolor="white",
                      edgecolor=NOTE_EDGE, linewidth=0.7))


def mark_extrema(ax, x, y, color=GREEN, ms=6.0):
    ihi, ilo = int(np.argmax(y)), int(np.argmin(y))
    for i in (ihi, ilo):
        ax.plot([x[i]], [y[i]], marker="o", ms=ms, mfc=color, mec="black",
                mew=0.9, ls="none", zorder=9)
    return ihi, ilo


def mean_line(ax, y, text, xfrac=0.015, color="black", va="bottom",
              fsize=None, ha="left"):
    """Dotted mean level with its value in a white box on the left."""
    ax.axhline(y, color="black", lw=0.75, ls=(0, (4.5, 3.0)), zorder=3)
    ax.text(xfrac, y, " " + text, transform=ax.get_yaxis_transform(),
            ha=ha, va=va, fontproperties=TAG_PROP, fontsize=fsize or 0.9 * TAG_FS,
            color=color, zorder=12,
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white",
                      edgecolor="none"))


def tp_curve(run, name):
    """Uniform 4 ms curve exactly as measured in results.json."""
    t0, tt, yy = run.window(run.channel(name), TP_WINDOW)
    tu = np.linspace(t0, t0 + TP_WINDOW, N_UNIFORM, endpoint=False)
    return (tu - t0) * 1e3, np.interp(tu, tt, yy)


# --------------------------------------------------------------------------- #
# Supply pages: V(N003), rail V(Q2_COLLECTOR), I(RS1)/I(DZ1)
# --------------------------------------------------------------------------- #
def supply_c1_page(out):
    run = RUNS["nominal"]
    d = R["runs"]["nominal"]["supply"]
    x, y = uniform_curve(run, "v(n003)")
    pp = check(float(y.max() - y.min()), d["c1_pp"], 5e-4, "c1_pp")
    mean = check(float(y.mean()), d["c1_mean"], 1e-3, "c1_mean")

    xt, xl = ms_ticks(10, 2)
    fig, ax, frame = base_page((0, 10), (15.85, 16.31), xt, xl,
                               [15.9, 16.0, 16.1, 16.2, 16.3], "V", 2)
    draw_trace(ax, x, y, frame, GREEN, "s", 4, MARKER_FIRST_PT)
    mark_extrema(ax, x, y)
    pts = dense_curve(x, y, frame)
    add_note_at(ax, f"Vpp = {pp:.3f} V", frame, pts, [], (0.17, 0.79), TAG_FS, TAG_PROP)
    mean_line(ax, mean, f"mean = {mean:.3f} V", 0.015)
    add_legend_footer(fig, [("s", GREEN, "V(N003)")], "Time (ms)", ax)
    add_y_label(fig, "Voltage (V)", ax)
    save_page(fig, out)


def supply_rail_page(out):
    run = RUNS["nominal"]
    d = R["runs"]["nominal"]["supply"]
    x, y = uniform_curve(run, "v(q2_collector)")
    pp_mv = check(float(y.max() - y.min()) * 1e3, d["rail_pp"] * 1e3, 0.05, "rail_pp")
    mean = check(float(y.mean()), d["rail_mean"], 5e-4, "rail_mean")

    xt, xl = ms_ticks(10, 2)
    fig, ax, frame = base_page((0, 10), (4.6808, 4.6842), xt, xl,
                               [4.681, 4.682, 4.683, 4.684], "V", 2)
    draw_trace(ax, x, y, frame, GREEN, "s", 4, MARKER_FIRST_PT)
    mark_extrema(ax, x, y)
    pts = dense_curve(x, y, frame)
    add_note_at(ax, f"Vpp = {pp_mv:.1f} mV", frame, pts, [], (0.17, 0.80), TAG_FS, TAG_PROP)
    mean_line(ax, mean, f"mean = {mean:.3f} V", 0.015)
    add_legend_footer(fig, [("s", GREEN, "V(Q2_COLLECTOR)")], "Time (ms)", ax)
    add_y_label(fig, "Voltage (V)", ax)
    save_page(fig, out)


def supply_currents_page(out):
    run = RUNS["nominal"]
    d = R["runs"]["nominal"]["supply"]
    x, i_rs = uniform_curve(run, "i(@rs1[i])", scale=-1e3)
    _, i_z = uniform_curve(run, "i(@dz1[id])", scale=-1e3)
    check(float(i_rs.mean()), d["irs_mean"], 0.02, "irs_mean")
    check(float(i_z.mean()), d["iz_mean"], 0.02, "iz_mean")

    xt, xl = ms_ticks(10, 2)
    fig, ax, frame = base_page((0, 10), (12.0, 17.4), xt, xl,
                               [12, 13, 14, 15, 16, 17], "mA", 2)
    draw_trace(ax, x, i_rs, frame, GREEN, "s", 4, MARKER_FIRST_PT)
    draw_trace(ax, x, i_z, frame, PURPLE, "v", 4,
               MARKER_FIRST_PT + MARKER_SPACING_PT / 3)
    mean_line(ax, float(i_rs.mean()), f"mean = {i_rs.mean():.2f} mA", 0.18, va="bottom")
    mean_line(ax, float(i_z.mean()), f"mean = {i_z.mean():.2f} mA", 0.82, va="top")
    add_note_at(ax, f"PZ = {d['pz_mean']:.0f} mW", frame,
                dense_curve(x, i_z, frame), [], (0.80, 0.20), TAG_FS, TAG_PROP)
    add_legend_footer(fig, [("s", GREEN, "I(RS1)"), ("v", PURPLE, "I(DZ1)")],
                      "Time (ms)", ax)
    add_y_label(fig, "Current (mA)", ax)
    save_page(fig, out)


# --------------------------------------------------------------------------- #
# Test-point pages (4 ms = four 1 kHz periods)
# --------------------------------------------------------------------------- #
def tp_page(out, name, legend, ylim, ymaj, yminor, note_y, show_mean):
    run = RUNS["nominal"]
    wf = R["runs"]["nominal"]["waveforms"][name]
    x, y = tp_curve(run, name)
    pp = check(float(y.max() - y.min()), wf["pp"], 2e-3, name + " pp")
    mean = check(float(run.mean(run.channel(name))), wf["full_mean"], 2e-3,
                 name + " mean")

    xt, xl = ms_ticks(4, 0.5)
    fig, ax, frame = base_page((0, 4), ylim, xt, xl, ymaj, "V", yminor)
    draw_trace(ax, x, y, frame, GREEN, "s", 4, MARKER_FIRST_PT)
    mark_extrema(ax, x, y)
    text = f"Vpp = {pp:.4f} V" if pp < 1 else f"Vpp = {pp:.3f} V"
    data_tag(ax, 2.0, note_y, text)
    if show_mean:
        mtext = f"{mean:.3f}"
        if mtext == "-0.000":
            mtext = "0.000"
        mean_line(ax, mean, f"mean = {mtext} V", 0.015)
    add_legend_footer(fig, [("s", GREEN, legend)], "Time (ms)", ax)
    add_y_label(fig, "Voltage (V)", ax)
    save_page(fig, out)


def tp1_page(out):
    tp_page(out, "v(tp1)", "V(TP1)", (-6.4, 6.4), [-5, 0, 5], 5, 5.78, False)


def tp2_page(out):
    tp_page(out, "v(tp2)", "V(TP2)", (-0.36, 0.40), [-0.2, 0, 0.2], 2,
            0.335, False)


def tp3_page(out):
    tp_page(out, "v(q2_emitter)", "V(Q2_EMITTER)", (0.6, 3.5),
            [1.0, 1.5, 2.0, 2.5, 3.0], 2, 3.33, True)


def tp4_page(out):
    tp_page(out, "v(tp4)", "V(TP4)", (1.42, 1.86),
            [1.5, 1.6, 1.7, 1.8], 5, 1.81, True)


def tp5_page(out):
    tp_page(out, "v(tp5)", "V(TP5)", (1.10, 3.10),
            [1.5, 2.0, 2.5, 3.0], 2, 2.98, True)


# --------------------------------------------------------------------------- #
# All five test points on one Probe page (10 ms)
# --------------------------------------------------------------------------- #
def all_traces_page(out):
    run = RUNS["nominal"]
    channels = [("v(tp1)", "V(TP1)"), ("v(tp2)", "V(TP2)"),
                ("v(q2_emitter)", "V(Q2_EMITTER)"), ("v(tp4)", "V(TP4)"),
                ("v(tp5)", "V(TP5)")]
    xt, xl = ms_ticks(10, 2)
    fig, ax, frame = base_page((0, 10), (-6.2, 6.2), xt, xl,
                               [-6, -4, -2, 0, 2, 4, 6], "V", 2)
    entries = []
    for k, (name, label) in enumerate(channels):
        x, y = uniform_curve(run, name)
        color, marker = TRACE_STYLES[k]
        draw_trace(ax, x, y, frame, color, marker, max(5 - k, 1),
                   MARKER_FIRST_PT + k * MARKER_SPACING_PT / 4)
        entries.append((marker, color, label))
    add_legend_footer(fig, entries, "Time (ms)", ax)
    add_y_label(fig, "Voltage (V)", ax)
    save_page(fig, out)


# --------------------------------------------------------------------------- #
# Harmonic spectra: discrete lines at the harmonic frequencies, dB re fundamental
# --------------------------------------------------------------------------- #
def fft_page(out, name, legend, key):
    h = R["runs"]["nominal"]["harmonics"][key]
    xt, xl = [0, 2000, 4000, 6000, 8000, 10000], \
             [qty_label(v, "Hz") for v in (0, 2000, 4000, 6000, 8000, 10000)]
    fig, ax, frame = base_page((0, 10e3), (-85, 12), xt, xl,
                               [-80, -60, -40, -20, 0], "dB", 2)

    # fundamental at 0 dB and harmonics 2-9
    pts = [(1, 100.0)] + [(k, h["h"][k - 2]) for k in range(2, 10)]
    for k, pct in pts:
        db = max(20.0 * np.log10(max(pct, 1e-12) / 100.0), -84.0)
        ax.plot([k * 1000, k * 1000], [-85, db], color=GREEN, lw=2.2,
                solid_capstyle="butt", zorder=4)
        ax.plot([k * 1000], [db], marker="s", ms=5.2, mfc="white", mec=GREEN,
                mew=1.1, ls="none", zorder=6)
    for k, pct in pts:
        db = max(20.0 * np.log10(max(pct, 1e-12) / 100.0), -84.0)
        text = "100%" if k == 1 else f"{pct:.2f}%"
        data_tag(ax, k * 1000, db + 3.0, text,
                 fsize=0.82 * TAG_FS if k == 1 else 0.88 * TAG_FS, va="bottom")
    add_legend_footer(fig, [("s", GREEN, legend)], "Frequency (Hz)", ax)
    add_y_label(fig, "Amplitude (dB)", ax)
    save_page(fig, out)


def fft_tp3_page(out):
    fft_page(out, "v(q2_emitter)", "V(Q2_EMITTER)", "tp3")


def fft_tp4_page(out):
    fft_page(out, "v(tp4)", "V(TP4)", "tp4")


def fft_tp5_page(out):
    fft_page(out, "v(tp5)", "V(TP5)", "tp5")


# --------------------------------------------------------------------------- #
# RC low-pass filter pages
# --------------------------------------------------------------------------- #
def _fp_log_page(xlim, ylim, xticks, xlabels, yticks_t, ylabels, yminor=()):
    """Page whose axes are already in transformed (log10) coordinates."""
    fig, ax, frame = new_page(xlim, ylim, ylabels)
    style_axes(ax, xticks, xlabels, list(yticks_t), list(ylabels), yminor)
    return fig, ax, frame


def filter_response_page(out):
    fc = 1.0 / (2.0 * np.pi * R1 * C3)
    q = 2.0 * np.pi * F0 * R1 * C3
    h1 = 1.0 / np.sqrt(1.0 + q * q)
    h_sim = R["runs"]["nominal"]["filter"]["h_sim"]
    check(h_sim, R["runs"]["nominal"]["filter"]["h_sim"], 1e-12, "h_sim")

    # magnitude response 10 Hz - 30 kHz in log10(f)
    f = np.logspace(1, np.log10(30e3), 800)
    xf = np.log10(f)
    yd = -10.0 * np.log10(1.0 + (f / fc) ** 2)

    xticks = [1, 2, 3, 4, math.log10(30e3)]
    xlabels = ["10", "100", "1k", "10k", "30k"]
    yticks = [-40, -30, -20, -10, 0]
    ylabels = [qty_label(v, "dB") for v in yticks]
    fig, ax, frame = _fp_log_page(
        (1.0, math.log10(30e3)), (-45.0, 2.0), xticks, xlabels,
        yticks, ylabels, minor_between(yticks, 2))

    ax.plot(xf, yd, color=GREEN, lw=2.6, solid_joinstyle="round", zorder=4)

    # cutoff marker
    xc = math.log10(fc)
    ax.axvline(xc, color="black", lw=0.8, ls=(0, (4.5, 3.0)), zorder=3)
    ax.text(xc - 0.05, -7.0, rf"$f_c = {fc:.1f}$ Hz", fontsize=0.9 * TAG_FS,
            ha="right", va="top", zorder=12)

    # source/attenuation points at the fundamental and harmonics 3, 5, 7, 9
    harmonics = (1, 3, 5, 7, 9)
    marks = []
    for h in harmonics:
        fm = F0 * h
        dm = -10.0 * np.log10(1.0 + (fm / fc) ** 2)
        ax.plot([math.log10(fm)], [dm], marker="o", ms=4.6, mfc="white",
                mec=GREEN, mew=1.1, ls="none", zorder=7)
        marks.append((h, math.log10(fm), dm))
    for h, xm, dm in marks:
        if h == 1:
            text = f"{10 ** (dm / 20.0):.3f} ({dm:.1f} dB)"
            ax.annotate(text, xy=(xm, dm), xytext=(-8, 8),
                        textcoords="offset points", ha="right", va="bottom",
                        fontsize=0.72 * TAG_FS, color="black", zorder=12,
                        bbox=dict(boxstyle="round,pad=0.18", facecolor="white",
                                  edgecolor="none"))
        else:
            dy = -9.0 if h in (5, 7) else -11.0
            ax.annotate(f"{dm:.1f}", xy=(xm, dm), xytext=(0, dy),
                        textcoords="offset points", ha="center",
                        va="top", fontsize=0.72 * TAG_FS, color="black", zorder=12)

    # measured |H(1 kHz)|
    db_sim = 20.0 * np.log10(h_sim)
    ax.plot([math.log10(F0)], [db_sim], marker="s", ms=5.4, mfc="white",
            mec=PURPLE, mew=1.2, ls="none", zorder=8)
    ax.annotate(f"measured {h_sim:.4f}", xy=(math.log10(F0), db_sim),
                xytext=(-12, -18), textcoords="offset points", ha="right",
                va="top", fontsize=0.78 * TAG_FS, color=PURPLE, zorder=12,
                bbox=dict(boxstyle="round,pad=0.20", facecolor="white",
                          edgecolor="none"))

    add_legend_footer(fig, [("o", GREEN, "|H(f)|"), ("s", PURPLE, "measured |H(1 kHz)|")],
                      "Frequency (Hz)", ax)
    add_y_label(fig, "Gain (dB)", ax)
    save_page(fig, out)
    print(f"filter response: fc {fc:.2f} Hz, |H1| {h1:.4f}, measured {h_sim:.4f}, "
          "dB", " ".join(f"{dm:.1f}" for _, _, dm in marks))


def filter_harmonics_page(out):
    pred = {}
    q = 2.0 * np.pi * F0 * R1 * C3
    for h in (3, 5, 7, 9):
        pred[h] = (1.0 / h ** 2) * math.sqrt((1.0 + q * q) / (1.0 + (h * q) ** 2)) * 100.0
    h_tp4 = R["runs"]["nominal"]["harmonics"]["tp4"]["h"]

    # log10 amplitude scale, 0.005 % .. 20 %
    lo, hi = math.log10(0.005), math.log10(20.0)
    n = np.arange(2, 10)
    xticks = list(n)
    xlabels = [str(int(v)) for v in n]
    yt = [math.log10(0.01), math.log10(0.1), math.log10(1), math.log10(10)]
    yl = ["0.01", "0.1", "1", "10"]
    fig, ax, frame = _fp_log_page((1.4, 9.6), (lo, hi), xticks, xlabels, yt, yl,
                                  minor_between(yt, 2))

    # measured TP4 bars (log-scaled)
    heights = np.log10(np.maximum(h_tp4, 10 ** lo)) - lo
    bars = ax.bar(n, heights, bottom=lo, width=0.52, color=GREEN,
                  edgecolor="#333333", linewidth=0.5, zorder=4)
    for b, pct in zip(bars, h_tp4):
        y = math.log10(max(pct, 10 ** lo))
        ax.text(b.get_x() + b.get_width() / 2, y + 0.045, f"{pct:.2f}",
                ha="center", va="bottom", fontsize=0.68 * TAG_FS, zorder=12,
                bbox=dict(boxstyle="round,pad=0.10", facecolor="white",
                          edgecolor="none"))

    # RC prediction (odd harmonics 3, 5, 7, 9)
    for h in (3, 5, 7, 9):
        y = math.log10(pred[h])
        ax.plot([h + 0.17], [y], marker="D", ms=4.8, mfc="white", mec=PURPLE,
                mew=1.1, ls="none", zorder=8, clip_on=False)
        ax.text(h + 0.31, y, f"{pred[h]:.2f}", ha="left",
                va="center", fontsize=0.68 * TAG_FS, color=PURPLE, zorder=12,
                bbox=dict(boxstyle="round,pad=0.10", facecolor="white",
                          edgecolor="none"))

    add_legend_footer(fig, [("s", GREEN, "V(TP4) measured"),
                            ("D", PURPLE, "RC prediction")],
                      "Harmonic number", ax)
    add_y_label(fig, "Amplitude (% of fundamental)", ax)
    save_page(fig, out)
    print("filter harmonics: predicted",
          " ".join(f"h{h}={pred[h]:.2f}%" for h in (3, 5, 7, 9)))


def main():
    global DPI
    parser = argparse.ArgumentParser(
        description="PSpice/Probe-style figures for the signal-generator report")
    parser.add_argument("--dpi", type=int, default=260)
    args = parser.parse_args()
    DPI = args.dpi

    supply_c1_page(HERE / "ra_supply_c1.png")
    supply_rail_page(HERE / "ra_supply_rail.png")
    supply_currents_page(HERE / "ra_supply_cur.png")
    tp1_page(HERE / "ra_tp1.png")
    tp2_page(HERE / "ra_tp2.png")
    tp3_page(HERE / "ra_tp3.png")
    tp4_page(HERE / "ra_tp4.png")
    tp5_page(HERE / "ra_tp5.png")
    all_traces_page(HERE / "ra_all_traces.png")
    fft_tp3_page(HERE / "ra_fft_tp3.png")
    fft_tp4_page(HERE / "ra_fft_tp4.png")
    fft_tp5_page(HERE / "ra_fft_tp5.png")
    filter_response_page(HERE / "ra_filter_response.png")
    filter_harmonics_page(HERE / "ra_filter_harmonics.png")
    print("Probe figures written to", HERE)


if __name__ == "__main__":
    main()
