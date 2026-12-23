#!/usr/bin/env python3
"""
plot_tuned.py - PSpice/Probe-style figures for the Experiment 10 report.

Three Probe pages are assembled from the ngspice raw files (through
simulate_tuned's results.json):

  tuned_response.png   nominal output V(6) against frequency with the peak
                       and the two -3 dB half-power points marked
  tuned_rt.png         Rt = 1 kOhm / 2.2 kOhm / 4.7 kOhm output responses,
                       showing that Rt controls the bandwidth
  tuned_c1.png         C1 = 100 pF / 120 pF / 150 pF output responses,
                       showing that C1 shifts the resonant frequency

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
LOCKED = "#0000ff"
TRACE_STYLES = ((GREEN, "s"), (PURPLE, "v"), ("#ff0000", "D"))

FREQ_LABELS = {10e3: "10K", 100e3: "100K", 1e6: "1M", 10e6: "10M",
               100e6: "100M", 1e9: "1G"}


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


def freq_text(hz):
    for scale, unit in ((1e9, "GHz"), (1e6, "MHz"), (1e3, "kHz"), (1.0, "Hz")):
        if abs(hz) >= scale * 0.9995:
            return f"{hz / scale:.4g} {unit}"
    return f"{hz:.4g} Hz"


def save_page(fig, path):
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)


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

    xlim, ylim = (10e3, 1e9), (0.0, 110.0)
    y_majors = major_ticks(0, 100, 20)
    y_labels = [qty_label(y, "V") for y in y_majors]
    y_minors = minor_between(y_majors, 4)
    xticks = sorted(FREQ_LABELS)
    xlabels = [FREQ_LABELS[x] for x in xticks]

    fig, ax, fr0 = new_page(xlim, ylim, y_labels)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LogXFrame(xlim[0], xlim[1], ylim[0], ylim[1], fr0.w, fr0.h)

    draw_trace(ax, f, v, frame, GREEN, "s", 4, MARKER_FIRST_PT)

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
    sat = _curve_sat(frame, dense_curve(f, v, frame))
    avoid = []
    coord_tag(ax, frame, f0, pk, f"({freq_text(f0)}, {pk:.2f} V)",
              sat, prop, tag_size, marker_r=3.25, avoid_rects=avoid)
    for fx in (f1, f2):
        coord_tag(ax, frame, fx, target,
                  f"({freq_text(fx)}, {target:.2f} V)",
                  sat, prop, tag_size, marker_r=2.75, avoid_rects=avoid)

    add_note_at(ax, f"BW = {bw / 1e3:.1f} kHz,  Q = {q:.2f}",
                frame, dense_curve(f, v, frame), avoid, (0.72, 0.66),
                note_fontsize(prop), prop)

    add_legend_footer(fig, [("s", GREEN, "V(6)")], "Frequency (Hz)", ax)
    add_y_label(fig, "Output voltage (V)", ax)
    save_page(fig, out)


# --------------------------------------------------------------------------- #
# Rt variation
# --------------------------------------------------------------------------- #
def rt_page(out):
    keys = ["rt_1k", "nominal", "rt_4k7"]
    labels = ["Rt = 1 k\u03a9", "Rt = 2.2 k\u03a9", "Rt = 4.7 k\u03a9"]
    xlim, ylim = (100e3, 10e6), (0.0, 200.0)
    y_majors = major_ticks(0, 200, 50)
    y_labels = [qty_label(y, "V") for y in y_majors]
    y_minors = minor_between(y_majors, 5)
    xticks = [100e3, 1e6, 10e6]
    xlabels = ["100K", "1M", "10M"]

    fig, ax, fr0 = new_page(xlim, ylim, y_labels)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LogXFrame(xlim[0], xlim[1], ylim[0], ylim[1], fr0.w, fr0.h)

    prop = note_prop()
    tag_size = note_fontsize(prop)
    curves = []
    for k, key in enumerate(keys):
        a = R[key]["ac"]
        f = np.asarray(a["f"])
        v = np.asarray(a["vout"])
        m = (f >= xlim[0]) & (f <= xlim[1])
        curves.append((f[m], v[m], a, k))

    for f, v, a, k in curves:
        color, marker = TRACE_STYLES[k]
        draw_trace(ax, f, v, frame, color, marker, max(4 - k, 1),
                   MARKER_FIRST_PT + k * MARKER_SPACING_PT / 3)

    # Mark the half-power pair and the bandwidth of each curve.
    for f, v, a, k in curves:
        color, _ = TRACE_STYLES[k]
        pk, f1, f2, bw = a["vout_peak"], a["f1"], a["f2"], a["bw"]
        target = pk / np.sqrt(2)
        ax.plot([f1, f2], [target, target], linestyle="none", marker="o",
                markersize=5.0, markerfacecolor=color, markeredgecolor="black",
                markeredgewidth=0.9, zorder=9)
        ax.annotate("", xy=(f1, target), xytext=(f2, target),
                    arrowprops=dict(arrowstyle="<->", color=color, lw=1.0,
                                    shrinkA=0, shrinkB=0), zorder=7)
        txt = f"BW = {bw / 1e3:.1f} kHz"
        xmid = np.sqrt(f1 * f2)
        ax.text(xmid, target * 0.86, txt, ha="center", va="center",
                fontproperties=prop, fontsize=0.8 * tag_size, color=color,
                zorder=12,
                bbox=dict(boxstyle="round,pad=0.25", facecolor="white",
                          edgecolor=NOTE_EDGE, linewidth=0.8))
        ax.plot([a["f0"]], [pk], linestyle="none", marker="o", markersize=5.5,
                markerfacecolor="black", markeredgecolor="black",
                markeredgewidth=1.0, zorder=8)

    pts = [dense_curve(f, v, frame) for f, v, _, _ in curves]
    every = (np.concatenate([q[0] for q in pts]),
             np.concatenate([q[1] for q in pts]))
    add_note_at(ax, "All curves peak at f0 = 1.000 MHz",
                frame, every, [], (0.27, 0.88),
                note_fontsize(prop), prop)

    entries = [(TRACE_STYLES[k][1], TRACE_STYLES[k][0], labels[k])
               for k in range(len(keys))]
    add_family_footer(fig, entries, "Frequency (Hz)", ax)
    add_y_label(fig, "Output voltage (V)", ax)
    save_page(fig, out)


# --------------------------------------------------------------------------- #
# C1 variation
# --------------------------------------------------------------------------- #
def c1_page(out):
    keys = ["c1_100p", "nominal", "c1_150p"]
    labels = ["C1 = 100 pF", "C1 = 120 pF", "C1 = 150 pF"]
    xlim, ylim = (800e3, 1.25e6), (0.0, 115.0)
    y_majors = major_ticks(0, 100, 20)
    y_labels = [qty_label(y, "V") for y in y_majors]
    y_minors = minor_between(y_majors, 4)
    xticks = [800e3, 900e3, 1e6, 1.1e6, 1.2e6]
    xlabels = ["800K", "900K", "1M", "1.1M", "1.2M"]

    fig, ax, fr0 = new_page(xlim, ylim, y_labels)
    ax.set_xscale("log")
    ax.set_xlim(*xlim)
    style_axes(ax, xticks, xlabels, y_majors, y_labels, y_minors)
    frame = LogXFrame(xlim[0], xlim[1], ylim[0], ylim[1], fr0.w, fr0.h)

    prop = note_prop()
    tag_size = note_fontsize(prop)
    curves = []
    for k, key in enumerate(keys):
        a = R[key]["ac"]
        f = np.asarray(a["f"])
        v = np.asarray(a["vout"])
        m = (f >= xlim[0]) & (f <= xlim[1])
        curves.append((f[m], v[m], a, k))

    for f, v, a, k in curves:
        color, marker = TRACE_STYLES[k]
        draw_trace(ax, f, v, frame, color, marker, max(4 - k, 1),
                   MARKER_FIRST_PT + k * MARKER_SPACING_PT / 3)

    sat_pts = []
    for f, v, a, k in curves:
        sat_pts.append(dense_curve(f, v, frame))
    sat = _curve_sat(frame, (np.concatenate([p[0] for p in sat_pts]),
                             np.concatenate([p[1] for p in sat_pts])))
    avoid = []
    # Place the peak read-outs left-to-right in frequency order.
    for f, v, a, k in sorted(curves, key=lambda item: item[2]["f0"]):
        color, _ = TRACE_STYLES[k]
        f0, pk = a["f0"], a["vout_peak"]
        ax.plot([f0], [pk], linestyle="none", marker="o", markersize=6.0,
                markerfacecolor="black", markeredgecolor="black", zorder=8)
        coord_tag(ax, frame, f0, pk, f"({freq_text(f0)}, {pk:.2f} V)",
                  sat, prop, tag_size, color=color, marker_r=3.0,
                  avoid_rects=avoid, avoid_curves=True)

    entries = [(TRACE_STYLES[k][1], TRACE_STYLES[k][0], labels[k])
               for k in range(len(keys))]
    add_family_footer(fig, entries, "Frequency (Hz)", ax)
    add_y_label(fig, "Output voltage (V)", ax)
    save_page(fig, out)


def main():
    global DPI
    parser = argparse.ArgumentParser(
        description="PSpice/Probe-style figures for the tuned-amplifier report")
    parser.add_argument("--dpi", type=int, default=260)
    args = parser.parse_args()
    DPI = args.dpi

    nominal_page(HERE / "tuned_response.png")
    rt_page(HERE / "tuned_rt.png")
    c1_page(HERE / "tuned_c1.png")
    print("figures written to", HERE)


if __name__ == "__main__":
    main()
