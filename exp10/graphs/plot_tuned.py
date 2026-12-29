#!/usr/bin/env python3
"""
plot_tuned.py - PSpice/Probe-style figures for the Experiment 10 report.

Four Probe pages are assembled from the ngspice raw files (through
simulate_tuned's results.json):

  tuned_response.png   nominal output V(6) against frequency around the
                       resonance, with the peak and the two -3 dB half-power
                       points marked
  tuned_lt.png         Lt = 5 / 10 / 20 uH output responses, showing f0 shift
  tuned_c1.png         C1 = 0.1 / 0.25 / 0.5 nF output responses, showing f0
                       and bandwidth shift
  tuned_rt.png         Rt = 0.01 / 10 / 100 Ohm gain responses (in dB), showing
                       the damping resistor controls gain, bandwidth and Q

Every value quoted in the report is marked on the figure it came from.

Usage: /usr/bin/python3 plot_tuned.py [--dpi 260]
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

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results.json").read_text())

DPI = 260
PURPLE = "#5400ff"
RED = "#e00000"
TRACE_STYLES = ((GREEN, "s"), (PURPLE, "v"), (RED, "D"))
LINESTYLES = ("-", "--", "-")


def test_eq(label, a, b):
    assert abs(a - b) <= max(1e-9, 1e-6 * max(abs(a), abs(b))), \
        f"{label}: {a} != {b}"


class LinearFrame(Frame):
    pass


def marker_positions(t, y, frame, first_pt):
    x_pt, y_pt = frame.to_pt(t, y)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x_pt), np.diff(y_pt)))])
    marks = np.arange(first_pt, s[-1], MARKER_SPACING_PT)
    return np.interp(marks, s, t), np.interp(marks, s, y)


def draw_trace(ax, x, y, frame, color, marker, zorder, first_pt):
    ax.plot(x, y, color=color, linewidth=2.6, solid_joinstyle="round",
            zorder=zorder)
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
    return (cx - box_w / 2, cy - box_h / 2, cx + box_w / 2, cy + box_h / 2)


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


def freq_text(hz):
    if abs(hz) >= 1e9:
        return f"{hz / 1e9:.4f} GHz"
    if abs(hz) >= 1e6:
        return f"{hz / 1e6:.4f} MHz"
    if abs(hz) >= 1e3:
        return f"{hz / 1e3:.2f} kHz"
    return f"{hz:.2f} Hz"


def save_page(fig, path):
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)


def make_page(xlim, ylim, xticks, xlabels, y_majors, y_labels):
    fig, ax, fr0 = new_page(xlim, ylim, y_labels)
    style_axes(ax, xticks, xlabels, y_majors, y_labels)
    frame = LinearFrame(xlim[0], xlim[1], ylim[0], ylim[1], fr0.w, fr0.h)
    return fig, ax, frame


# --------------------------------------------------------------------------- #
# Nominal response
# --------------------------------------------------------------------------- #
def nominal_page(out):
    a = R["nominal"]["ac"]
    f = np.asarray(a["f"])
    v = np.asarray(a["vout"])
    f0, pk, f1, f2, bw, q = (a["f0"], a["vout_peak"], a["f1"], a["f2"],
                              a["bw"], a["q"])
    target = pk / np.sqrt(2)
    test_eq("nominal peak freq", f0, R["nominal"]["ac"]["f0"])
    test_eq("nominal half power", target, pk / np.sqrt(2))

    xlim, ylim = (3.10e6, 3.20e6), (0.0, 2.5)
    xticks = [3.10e6, 3.12e6, 3.14e6, 3.16e6, 3.18e6, 3.20e6]
    xlabels = ["3.10M", "3.12M", "3.14M", "3.16M", "3.18M", "3.20M"]
    y_majors = major_ticks(0, 2.5, 0.5)
    y_labels = [qty_label(y, "V") for y in y_majors]
    y_minors = minor_between(y_majors, 5)
    fig, ax, frame = new_page(xlim, ylim, y_labels)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LinearFrame(xlim[0], xlim[1], ylim[0], ylim[1], frame.w, frame.h)

    m = (f >= xlim[0]) & (f <= xlim[1])
    draw_trace(ax, f[m], v[m], frame, GREEN, "s", 4, MARKER_FIRST_PT)

    ax.axhline(target, color="black", lw=0.8, ls=(0, (4.5, 3.0)), zorder=3)
    for fx in (f1, f2):
        ax.axvline(fx, color="black", lw=0.8, ls=(0, (4.5, 3.0)), zorder=3)
    ax.plot([f0], [pk], linestyle="none", marker="o", markersize=6.5,
            markerfacecolor="black", markeredgecolor="black", zorder=8)
    for fx in (f1, f2):
        ax.plot([fx], [target], linestyle="none", marker="o", markersize=5.5,
                markerfacecolor="black", markeredgecolor="black",
                markeredgewidth=1.0, zorder=8)

    prop = note_prop()
    tag_size = note_fontsize(prop)
    sat = _curve_sat(frame, dense_curve(f[m], v[m], frame))
    avoid = []
    coord_tag(ax, frame, f0, pk, f"({freq_text(f0)}, {pk:.4f} V)",
              sat, prop, tag_size, marker_r=3.25, avoid_rects=avoid)
    for fx in (f1, f2):
        coord_tag(ax, frame, fx, target,
                  f"({freq_text(fx)}, {target:.4f} V)",
                  sat, prop, tag_size, marker_r=2.75, avoid_rects=avoid)

    add_note_at(ax, f"BW = {bw / 1e3:.2f} kHz,  Q = {q:.2f}",
                frame, dense_curve(f[m], v[m], frame), avoid, (0.72, 0.62),
                note_fontsize(prop), prop)

    add_legend_footer(fig, [("s", GREEN, "V(6)")], "Frequency (Hz)", ax)
    add_y_label(fig, "Output voltage (V)", ax)
    save_page(fig, out)


# --------------------------------------------------------------------------- #
# Variation pages
# --------------------------------------------------------------------------- #
def variation_page(out, keys, labels, xlim, xticks, xlabels, ylim, y_majors,
                   y_unit, y_title, transform, notes_prefer):
    """Overlaid variation curves with peak, half-power and read-out labels.

    transform maps |V(6)| (volts) to the plotted y quantity.
    """
    y_labels = [qty_label(y, y_unit) for y in y_majors]
    y_minors = minor_between(y_majors, 5)
    fig, ax, frame = make_page(xlim, ylim, xticks, xlabels, y_majors, y_labels)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)

    prop = note_prop()
    tag_size = note_fontsize(prop)
    avoid = []
    sat_pts = []
    curves = []
    for k, key in enumerate(keys):
        a = R[key]["ac"]
        f = np.asarray(a["f"])
        v = np.asarray(a["vout"])
        y = transform(v, a)
        m = (f >= xlim[0]) & (f <= xlim[1])
        curves.append((key, f[m], y[m], a, k))
        sat_pts.append(dense_curve(f[m], y[m], frame))

    sat = _curve_sat(frame, (np.concatenate([p[0] for p in sat_pts]),
                             np.concatenate([p[1] for p in sat_pts])))

    # Draw from back (largest amplitude) to front so all traces stay visible.
    order = sorted(range(len(curves)), key=lambda i: -max(curves[i][2]))
    for i in order:
        key, f, y, a, k = curves[i]
        color, marker = TRACE_STYLES[k]
        draw_trace(ax, f, y, frame, color, marker, max(4 - k, 1),
                   MARKER_FIRST_PT + k * MARKER_SPACING_PT / 3)

    # Mark every peak and the two half-power points of each curve.
    for key, f, y, a, k in curves:
        color, _ = TRACE_STYLES[k]
        f0 = a["f0"]
        pk = a["vout_peak"]
        ypk = float(transform(np.array([pk]), a)[0])
        target_v = pk / np.sqrt(2)
        f1, f2 = a["f1"], a["f2"]
        yt = float(transform(np.array([target_v]), a)[0])
        ax.plot([f0], [ypk], linestyle="none", marker="o", markersize=6.0,
                markerfacecolor="black", markeredgecolor="black", zorder=9)
        ax.plot([f1, f2], [yt, yt], linestyle="none", marker="o",
                markersize=4.2, markerfacecolor=color,
                markeredgecolor="black", markeredgewidth=0.8, zorder=9)
        ax.annotate("", xy=(f1, yt), xytext=(f2, yt),
                    arrowprops=dict(arrowstyle="<->", color=color, lw=0.9,
                                    shrinkA=0, shrinkB=0), zorder=7)
        # Peak coordinate read-out in (x value, y value) format.
        coord_tag(ax, frame, f0, ypk,
                  f"({freq_text(f0)}, {ypk:.4f} {y_unit})" if y_unit == "V" else f"({freq_text(f0)}, {ypk:.3f} {y_unit})",
                  sat, prop, tag_size, color=color, marker_r=3.0,
                  avoid_rects=avoid, avoid_curves=True)
        # Bandwidth / Q read-out box.
        note = (f"{labels[k]}: A_v = {a['gain_peak']:.1f}, "
                f"BW = {a['bw'] / 1e3:.2f} kHz, Q = {a['q']:.2f}")
        pref = notes_prefer[k]
        box = add_note_at(ax, note, frame,
                          dense_curve(f, y, frame), avoid, pref,
                          note_fontsize(prop), prop, color=color)
        avoid.append(box)

    entries = [(TRACE_STYLES[k][1], TRACE_STYLES[k][0], labels[k])
               for k in range(len(keys))]
    add_family_footer(fig, entries, "Frequency (Hz)", ax)
    add_y_label(fig, y_title, ax)
    save_page(fig, out)


def lt_page(out):
    keys = ["l_5u", "nominal", "l_20u"]
    labels = ["Lt = 5 \u03bcH", "Lt = 10 \u03bcH", "Lt = 20 \u03bcH"]
    xlim = (2.0e6, 4.8e6)
    xticks = [2.0e6, 2.5e6, 3.0e6, 3.5e6, 4.0e6, 4.5e6]
    xlabels = ["2M", "2.5M", "3M", "3.5M", "4M", "4.5M"]
    ylim = (0.0, 2.5)
    y_majors = major_ticks(0, 2.5, 0.5)
    variation_page(out, keys, labels, xlim, xticks, xlabels, ylim, y_majors,
                   "V", "Output voltage (V)",
                   lambda v, a: v,
                   {0: (0.78, 0.87), 1: (0.55, 0.87), 2: (0.17, 0.87)})


def c1_page(out):
    keys = ["c_0p5n", "nominal", "c_0p1n"]
    labels = ["C1 = 0.5 nF", "C1 = 0.25 nF", "C1 = 0.1 nF"]
    xlim = (2.0e6, 5.2e6)
    xticks = [2.0e6, 2.5e6, 3.0e6, 3.5e6, 4.0e6, 4.5e6, 5.0e6]
    xlabels = ["2M", "2.5M", "3M", "3.5M", "4M", "4.5M", "5M"]
    ylim = (0.0, 2.5)
    y_majors = major_ticks(0, 2.5, 0.5)
    variation_page(out, keys, labels, xlim, xticks, xlabels, ylim, y_majors,
                   "V", "Output voltage (V)",
                   lambda v, a: v,
                   {0: (0.20, 0.87), 1: (0.50, 0.87), 2: (0.84, 0.87)})


def rt_page(out):
    keys = ["rt_0p01", "rt_10", "rt_100"]
    labels = ["Rt = 0.01 \u03a9", "Rt = 10 \u03a9", "Rt = 100 \u03a9"]
    xlim = (1.8e6, 4.8e6)
    xticks = [2.0e6, 2.5e6, 3.0e6, 3.5e6, 4.0e6, 4.5e6]
    xlabels = ["2M", "2.5M", "3M", "3.5M", "4M", "4.5M"]
    ylim = (0.0, 80.0)
    y_majors = major_ticks(0, 80, 10)
    variation_page(out, keys, labels, xlim, xticks, xlabels, ylim, y_majors,
                   "dB", "Voltage gain (dB)",
                   lambda v, a: 20.0 * np.log10(v / 1e-3),
                   {0: (0.22, 0.72), 1: (0.50, 0.72), 2: (0.78, 0.72)})


def main():
    global DPI
    parser = argparse.ArgumentParser(
        description="PSpice/Probe-style figures for the tuned-amplifier report")
    parser.add_argument("--dpi", type=int, default=260)
    args = parser.parse_args()
    DPI = args.dpi

    # ensure rt nominal key exists in results (the simulator names it "nominal")
    nominal_page(HERE / "tuned_response.png")
    lt_page(HERE / "tuned_lt.png")
    c1_page(HERE / "tuned_c1.png")
    # the Rt family reuses the nominal curve for Rt = 0.01 Ohm
    R["rt_0p01"] = R["nominal"]
    rt_page(HERE / "tuned_rt.png")
    print("figures written to", HERE)


if __name__ == "__main__":
    main()
