#!/usr/bin/env python3
"""Overlay the reported data points on the two supplied LTspice graphs.

The graphs in graphs_final/ were exported from LTspice.  This script reads the
same 1 kHz simulation (.raw), calibrates each pane of the PNG (trace colour ->
pixel y versus the raw waveform value), then draws hollow markers on the
peak/trough samples that define the Vpp values quoted in Table 6 and writes
"(time, value)" labels plus a Vpp/mean badge on each pane.

Run (project Python, Pillow required):
    "/mnt/G/Circuit Simulation Laboratory/spice/bin/python3" annotate_graphs.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import measure_ranges as m  # noqa: E402

ORIG = HERE / "graphs_final" / "orig"
FONT = "/usr/share/fonts/liberation/LiberationSerif-Bold.ttf"
FSIZE = 19          # label font in image pixels (readable at \\textwidth)
RAD = 6             # marker radius in pixels

# darkened versions of the LTspice trace colours for labels/marker outlines
DARK = {
    (255, 0, 255): (150, 0, 150),
    (0, 175, 175): (0, 100, 100),
    (0, 255, 0): (0, 120, 0),
    (0, 0, 255): (0, 0, 160),
    (255, 0, 0): (160, 0, 0),
}


def load_raw():
    names, data = m.read_raw(HERE / "full_alt_1kHz.raw")
    t = data[:, 0]
    col = lambda n: data[:, names.index(n)]
    return t, col


def fit_pane(img, color, r0, r1, t, sig, c0=61, c1=None):
    """Linear map pixel-y = a*value + b for one pane by matching the trace."""
    if c1 is None:
        c1 = img.shape[1] - 18
    pane = img[r0:r1 + 1, c0:c1 + 1].astype(int)
    mask = np.all(np.abs(pane - np.array(color)) <= 40, axis=2)
    ys = np.array([np.mean(np.where(mask[:, j])[0]) + r0 if mask[:, j].any() else np.nan
                   for j in range(pane.shape[1])])
    xs = np.arange(len(ys))
    tq = xs / (len(ys) - 1) * (t[-1] - t[0])
    v = np.interp(tq, t, sig)
    ok = ~np.isnan(ys)
    a, b = np.polyfit(v[ok], ys[ok], 1)
    return a, b, c0, c1, mask, r0, r1


def snap_y(mask, r0, x, y_pred, half=3):
    """Snap the marker to the nearest trace pixel at column x if one is close."""
    j = int(round(x)) - 61
    if not (0 <= j < mask.shape[1]):
        return y_pred
    col = np.where(mask[:, j])[0] + r0
    if len(col) == 0:
        return y_pred
    near = col[np.abs(col - y_pred) <= 12]
    if len(near) == 0:
        return y_pred
    return float(np.mean(near))


class Box:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1

    def overlap(self, other):
        return not (self.x1 <= other.x0 or other.x0 >= self.x1 or
                    self.y1 <= other.y0 or other.y0 >= self.y1)

    def area_overlap(self, other):
        w = min(self.x1, other.x1) - max(self.x0, other.x0)
        h = min(self.y1, other.y1) - max(self.y0, other.y0)
        return max(w, 0) * max(h, 0)


def trace_count(mask, box, r0):
    """Number of trace-coloured pixels inside a box (pane-local mask)."""
    x0 = max(0, box.x0 - 61); x1 = min(mask.shape[1], box.x1 - 61)
    y0 = max(0, box.y0 - r0); y1 = min(mask.shape[0], box.y1 - r0)
    if x1 <= x0 or y1 <= y0:
        return 0
    return int(mask[y0:y1, x0:x1].sum())


def best_box(cands, pane, mask, r0, placed, pad=3):
    """Choose the candidate box with least trace/other-box overlap."""
    best, bestscore = None, None
    L, T, R, B = pane
    for (x0, y0, w, h) in cands:
        x0 = int(round(min(max(x0, L + pad), R - pad - w)))
        y0 = int(round(min(max(y0, T + pad), B - pad - h)))
        box = Box(x0, y0, x0 + int(round(w)), y0 + int(round(h)))
        score = 6 * trace_count(mask, box, r0)
        for ob in placed:
            if box.overlap(ob):
                score += 10000 + 10 * box.area_overlap(ob)
        if bestscore is None or score < bestscore:
            best, bestscore = box, score
    return best


def annotate(imgfile, panes, t, col):
    """panes: list of dicts with color, rows, sig, yscale, markers, badge."""
    src = ORIG / imgfile.name
    im = Image.open(src).convert("RGB")
    arr = np.asarray(im)
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT, FSIZE)
    pad = 4

    for p in panes:
        color = p["color"]
        dk = DARK[color]
        r0, r1 = p["rows"]
        a, b, c0, c1, mask, r0, r1 = fit_pane(arr, color, r0, r1, t, col(p["sig"]))
        placed = []
        top, bot = r0, r1
        pane_rect = (c0, top, c1, bot)

        # ---- text boxes: coordinate labels ---------------------------------
        labels = []
        for item in p["markers"]:
            tms, val, text = item[:3]
            side = item[3] if len(item) > 3 else None
            x = c0 + tms / 10.0 * (c1 - c0)
            y = snap_y(mask, r0, x, a * val * p.get("yscale", 1.0) + b)
            tw = draw.textlength(text, font=font)
            th = FSIZE + 4
            bw_, bh_ = tw + 2 * pad, th + 2 * pad
            opts = {
                "right": (x + 12, y - bh_ / 2),
                "left": (x - 12 - bw_, y - bh_ / 2),
                "below": (x - bw_ / 2, y + 12),
                "above": (x - bw_ / 2, y - 12 - bh_),
            }
            if side is None:
                cands = [(ox, oy, bw_, bh_) for ox, oy in opts.values()]
            else:
                cands = [(opts[side][0], opts[side][1], bw_, bh_)]
            box = best_box(cands, pane_rect, mask, r0, placed)
            placed.append(box)
            labels.append((x, y, text, box))

        # ---- Vpp / mean badge ---------------------------------------------
        btext = p["badge"]
        bw = draw.textlength(btext, font=font) + 2 * pad
        bh = FSIZE + 4 + 2 * pad
        L, T, R, B = pane_rect
        bcands = []
        for mx, my in [(6, 6), (R - L - bw - 6, 6), (6, B - T - bh - 6),
                       (R - L - bw - 6, B - T - bh - 6),
                       ((R - L - bw) / 2, 5)]:
            bcands.append((L + mx, T + my, bw, bh))
        bbox = best_box(bcands, pane_rect, mask, r0, placed)
        placed.append(bbox)

        # ---- draw ---------------------------------------------------------
        for _, _, text, box in labels:
            draw.rectangle([box.x0, box.y0, box.x1, box.y1], fill=(255, 255, 255), outline=dk, width=1)
            draw.text((box.x0 + pad, box.y0 + pad), text, fill=dk, font=font)
        draw.rectangle([bbox.x0, bbox.y0, bbox.x1, bbox.y1], fill=(255, 255, 255), outline=dk, width=1)
        draw.text((bbox.x0 + pad, bbox.y0 + pad), btext, fill=dk, font=font)
        for x, y, _, _ in labels:
            draw.ellipse([x - RAD, y - RAD, x + RAD, y + RAD], fill=(255, 255, 255),
                         outline=dk, width=2)

    out = HERE / "graphs_final" / imgfile.name
    im.save(out)
    print("wrote", out)


def main():
    ORIG.mkdir(parents=True, exist_ok=True)
    for name in ("waveforms_1kHz.png", "supply_waveforms.png"):
        src = HERE / "graphs_final" / name
        if not (ORIG / name).exists():
            (ORIG / name).write_bytes(src.read_bytes())
    t, col = load_raw()

    # ---------------- waveforms_1kHz.png -----------------------------------
    # frames: cols 61..1886; panes rows (top, bottom)
    wf_panes = [
        dict(color=(255, 0, 255), rows=(18, 155), sig="V(+12vrail)",
             markers=[(8.706, 12.39258, "(8.706 ms, 12.3926 V)"),
                      (4.316, 12.37985, "(4.316 ms, 12.3799 V)")],
             badge="Vpp = 12.7 mV, mean = 12.388 V"),
        dict(color=(0, 175, 175), rows=(178, 315), sig="V(triangular_wave)",
             markers=[(0.500, 0.244888, "(0.500 ms, 0.2449 V)"),
                      (3.000, -0.244849, "(3.000 ms, -0.2448 V)")],
             badge="Vpp = 0.4897 V"),
        dict(color=(0, 255, 0), rows=(338, 475), sig="V(amplified_triangular_wave)",
             markers=[(0.000, 2.960536, "(0.000 ms, 2.9605 V)"),
                      (3.500, -2.924080, "(3.500 ms, -2.9241 V)")],
             badge="Vpp = 5.885 V"),
        dict(color=(0, 0, 255), rows=(498, 635), sig="V(sin_wave)",
             markers=[(0.197, 0.411173, "(0.197 ms, 0.4112 V)"),
                      (3.696, -0.385216, "(3.696 ms, -0.3852 V)")],
             badge="Vpp = 0.796 V, mean = 0.014 V"),
        dict(color=(255, 0, 0), rows=(658, 799), sig="V(amplified_sin_wave)",
             markers=[(3.695, 2.076276, "(3.695 ms, 2.0763 V)"),
                      (0.196, -2.148471, "(0.196 ms, -2.1485 V)")],
             badge="Vpp = 4.225 V, mean = 0.004 V"),
    ]
    annotate(HERE / "graphs_final" / "waveforms_1kHz.png", wf_panes, t, col)

    # ---------------- supply_waveforms.png --------------------------------
    supp_panes = [
        dict(color=(0, 255, 0), rows=(18, 212), sig="V(+12vrail)",
             markers=[(8.706, 12.39258, "(8.706 ms, 12.3926 V)"),
                      (4.316, 12.37985, "(4.316 ms, 12.3799 V)")],
             badge="Vpp = 12.7 mV, mean = 12.388 V"),
        dict(color=(0, 0, 255), rows=(234, 429), sig="V(n003)",
             markers=[(5.197, 16.29166, "(5.197 ms, 16.2917 V)"),
                      (4.146, 15.72496, "(4.146 ms, 15.7250 V)")],
             badge="Vpp = 0.567 V, mean = 16.011 V"),
        dict(color=(255, 0, 0), rows=(451, 648), sig="I(RS1)", yscale=1e-3,
             markers=[(4.137, -27.87213, "(4.137 ms, -27.872 mA)"),
                      (5.196, -32.56806, "(5.196 ms, -32.568 mA)")],
             badge="mean = -30.2 mA"),
        dict(color=(0, 175, 175), rows=(669, 869), sig="I(Dz1)", yscale=1e-3,
             markers=[(4.316, -17.62063, "(4.316 ms, -17.621 mA)"),
                      (8.715, -19.31615, "(8.715 ms, -19.316 mA)")],
             badge="mean = -18.7 mA, PZ = 231 mW"),
    ]
    annotate(HERE / "graphs_final" / "supply_waveforms.png", supp_panes, t, col)


if __name__ == "__main__":
    main()
