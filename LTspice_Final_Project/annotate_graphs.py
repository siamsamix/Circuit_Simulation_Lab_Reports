#!/usr/bin/env python3
"""Overlay the reported data points on the two supplied LTspice graphs.

The graphs in graphs_final/ were exported from LTspice.  This script reads the
same 1 kHz simulation (.raw), calibrates each pane of the PNG (trace colour ->
pixel y versus the raw waveform value), then draws for each peak/trough sample
that defines a quoted Vpp value an LTspice-style annotation: a "time,value"
text label in the trace colour with an arrow pointing at the exact point, plus
a plain Vpp/mean text in the corner of the pane.

Unmarked originals are kept in graphs_final/orig/ and always used as the
input, so the script can be re-run at any time.

Run (project Python, Pillow required):
    "/mnt/G/Circuit Simulation Laboratory/spice/bin/python3" annotate_graphs.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import measure_ranges as m  # noqa: E402

ORIG = HERE / "graphs_final" / "orig"
FONT = "/usr/share/fonts/liberation/LiberationSerif-Bold.ttf"
FSIZE = 19          # point-label font in image pixels
BSIZE = 18          # Vpp/mean text size

# darker versions of the LTspice trace colours for readable annotation text
DARK = {
    (255, 0, 255): (150, 0, 150),
    (0, 175, 175): (0, 100, 100),
    (0, 255, 0): (0, 120, 0),
    (0, 0, 255): (0, 0, 160),
    (255, 0, 0): (160, 0, 0),
    (128, 128, 128): (80, 80, 80),
    (0, 128, 0): (0, 70, 0),
    (128, 0, 128): (90, 0, 90),
}


def fmt_t(tms):
    s = f"{tms:.3f}".rstrip("0").rstrip(".")
    return s + "ms"


def fmt_v(v):
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s


def load_raw():
    names, data = m.read_raw(HERE / "full_alt_1kHz.raw")
    t = data[:, 0]
    col = lambda n: data[:, names.index(n)]
    return t, col


def detect_frame(imgfile, color):
    """Plot-frame bounds (c0, c1, r0, r1) of a single-pane LTspice export."""
    arr = np.asarray(Image.open(ORIG / imgfile.name).convert("RGB")).astype(int)
    h, w, _ = arr.shape
    dark = np.all(arr < 80, axis=2)
    trace = np.all(np.abs(arr - np.array(color)) <= 40, axis=2)
    # top/bottom border: rows that are mostly a continuous dark line
    rows = np.where(dark.sum(axis=1) > 0.7 * w)[0]
    r0, r1 = int(rows.min()), int(rows.max())
    # left/right border: columns dark (or covered by the trace) for the full height
    band = slice(int(h * 0.1), int(h * 0.9))
    solid = (dark | trace)[band, :].sum(axis=0) > 0.9 * (band.stop - band.start)
    cols = np.where(solid)[0]
    c0, c1 = int(cols.min()), int(cols.max())
    return c0, c1, r0, r1


def fit_pane(img, color, r0, r1, t, sig, c0=61, c1=None, xshift=0.0):
    if c1 is None:
        c1 = img.shape[1] - 18
    pane = img[r0:r1 + 1, c0:c1 + 1].astype(int)
    mask = np.all(np.abs(pane - np.array(color)) <= 40, axis=2)
    ys = np.array([np.mean(np.where(mask[:, j])[0]) + r0 if mask[:, j].any() else np.nan
                   for j in range(pane.shape[1])])
    xs = np.arange(len(ys))
    tq = xs / (len(ys) - 1) * (t[-1] - t[0])
    v = np.interp(tq - xshift, t, sig)
    ok = ~np.isnan(ys)
    a, b = np.polyfit(v[ok], ys[ok], 1)
    return a, b, c0, c1, mask, r0, r1


def snap_y(mask, r0, x, y_pred, c0=61):
    j = int(round(x)) - c0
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
        return not (self.x1 <= other.x0 or other.x1 <= self.x0 or
                    self.y1 <= other.y0 or other.y1 <= self.y0)


def trace_count(mask, box, r0, c0=61):
    x0 = max(0, box.x0 - c0); x1 = min(mask.shape[1], box.x1 - c0)
    y0 = max(0, box.y0 - r0); y1 = min(mask.shape[0], box.y1 - r0)
    if x1 <= x0 or y1 <= y0:
        return 0
    return int(mask[y0:y1, x0:x1].sum())


def draw_arrow(draw, x0, y0, x1, y1, color, width=1, head=7):
    """Thin line from (x0,y0) to (x1,y1) with a small filled arrowhead at the end."""
    draw.line([(x0, y0), (x1, y1)], fill=color, width=width)
    dx, dy = x1 - x0, y1 - y0
    n = max((dx * dx + dy * dy) ** 0.5, 1e-6)
    ux, uy = dx / n, dy / n
    px, py = -uy, ux
    bx, by = x1 - head * ux, y1 - head * uy
    pts = [(x1, y1), (bx + head * 0.45 * px, by + head * 0.45 * py),
           (bx - head * 0.45 * px, by - head * 0.45 * py)]
    draw.polygon(pts, fill=color)


def candidate_positions(pane, w, h, nx=26, ny=8, pad=4):
    L, T, R, B = pane
    x_hi, y_hi = R - pad - w, B - pad - h
    xs = np.linspace(L + pad, x_hi, nx) if x_hi > L + pad else [L + pad]
    ys = np.linspace(T + pad, y_hi, ny) if y_hi > T + pad else [T + pad]
    return [(int(round(x)), int(round(y))) for y in ys for x in xs]


def label_candidates(x, y, w, h, pane, min_gap=6, pad=2):
    """Box positions around (x, y), ordered by distance from the point.

    The box is anchored at a small gap in every direction and pushed outwards
    in rings until the pane edge.  Unlike candidate_positions(), this keeps
    each label next to its own sample instead of hunting for empty space.
    """
    L, T, R, B = pane
    wp, hp = int(round(w)), int(round(h))
    radii = [min_gap, min_gap + 2, 9, 12, 16, 21, 27, 34, 43, 53, 65, 79, 96, 116, 140]
    out = []
    for i in range(24):
        ang = math.radians(i * 15)
        ux, uy = math.cos(ang), math.sin(ang)
        for r in radii:
            d = r + 0.5 * (wp * abs(ux) + hp * abs(uy))
            tx = int(round(x + ux * d - wp / 2))
            ty = int(round(y + uy * d - hp / 2))
            if tx < L + pad or ty < T + pad or tx + wp > R - pad or ty + hp > B - pad:
                continue
            box = Box(tx, ty, tx + wp, ty + hp)
            dx = max(box.x0 - x, 0.0, x - box.x1)
            dy = max(box.y0 - y, 0.0, y - box.y1)
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < min_gap - 1e-6:
                continue
            out.append((dist, box))
    out.sort(key=lambda p: p[0])
    return out


def annotate(imgfile, panes, t, col, fsize=FSIZE, bsize=BSIZE):
    """panes: list of dicts with color/rows/sig/yscale/markers/badge."""
    src = ORIG / imgfile.name
    im = Image.open(src).convert("RGB")
    arr = np.asarray(im)
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT, fsize)
    bfont = ImageFont.truetype(FONT, bsize)

    for p in panes:
        color = p["color"]
        dk = DARK[color]
        r0, r1 = p["rows"]
        c0 = p.get("c0", 61)
        c1 = p.get("c1")
        xshift = p.get("xshift_ms", 0.0) * 1e-3
        a, b, c0, c1, mask, r0, r1 = fit_pane(arr, color, r0, r1, t, col(p["sig"]),
                                              c0=c0, c1=c1, xshift=xshift)
        L, T, R, B = c0, r0, c1, r1
        placed = []

        # ---- point labels: "time,value" with an arrow to the sample --------
        for tms, val, unit in p["markers"]:
            x = c0 + (tms + p.get("xshift_ms", 0.0)) / 10.0 * (c1 - c0)
            y = snap_y(mask, r0, x, a * val * p.get("yscale", 1.0) + b, c0=c0)
            text = f"{fmt_t(tms)},{fmt_v(val)}{unit}"
            tw = draw.textlength(text, font=font)
            th = fsize + 4
            best, bestscore = None, None
            for dist, box in label_candidates(x, y, tw, th, (L, T, R, B)):
                if any(box.overlap(ob) for ob in placed):
                    continue
                # distance dominates; trace overlap only breaks ties
                sc = dist + 0.01 * trace_count(mask, box, r0, c0)
                if bestscore is None or sc < bestscore:
                    best, bestscore = box, sc
            if best is None:
                # very crowded pane: fall back to a wider search
                for tx, ty in candidate_positions((L, T, R, B), tw, th):
                    box = Box(tx, ty, tx + int(round(tw)), ty + int(round(th)))
                    if box.x0 - 4 <= x <= box.x1 + 4 and box.y0 - 4 <= y <= box.y1 + 4:
                        continue
                    if any(box.overlap(ob) for ob in placed):
                        continue
                    cx, cy = (box.x0 + box.x1) / 2, (box.y0 + box.y1) / 2
                    dist = ((cx - x) ** 2 + (cy - y) ** 2) ** 0.5
                    sc = dist + 0.01 * trace_count(mask, box, r0, c0)
                    if bestscore is None or sc < bestscore:
                        best, bestscore = box, sc
            placed.append(best)
            draw.rectangle([best.x0, best.y0, best.x1, best.y1], fill=(255, 255, 255))
            draw.text((best.x0, best.y0), text, fill=dk, font=font)
            cx = (best.x0 + best.x1) / 2
            cy = (best.y0 + best.y1) / 2
            dx, dy = x - cx, y - cy
            hw, hh = (best.x1 - best.x0) / 2, (best.y1 - best.y0) / 2
            if dx == 0 and dy == 0:
                sx, sy = cx, cy
            else:
                tt = min(hw / abs(dx) if dx else 1e9, hh / abs(dy) if dy else 1e9)
                sx, sy = cx + dx * tt, cy + dy * tt
            n = max((x - sx) ** 2 + (y - sy) ** 2, 1e-6) ** 0.5
            ex, ey = x - 2 * (x - sx) / n, y - 2 * (y - sy) / n
            draw_arrow(draw, sx, sy, ex, ey, dk)

        # ---- Vpp / mean text (plain text, white backing, no border) --------
        btext = p["badge"]
        bw = draw.textlength(btext, font=bfont) + 2
        bh = bsize + 4
        best, bestscore = None, None
        for tx, ty in candidate_positions((L, T, R, B), bw, bh, nx=8, ny=5):
            box = Box(tx, ty, tx + int(round(bw)), ty + int(round(bh)))
            if any(box.overlap(ob) for ob in placed):
                continue
            sc = 5 * trace_count(mask, box, r0, c0)
            if bestscore is None or sc < bestscore:
                best, bestscore = box, sc
        if best is None:
            tx, ty = int(L + 8), int(B - bh - 6)
            best = Box(tx, ty, tx + int(round(bw)), ty + int(round(bh)))
        draw.rectangle([best.x0, best.y0, best.x1, best.y1], fill=(255, 255, 255))
        draw.text((best.x0, best.y0), btext, fill=dk, font=bfont)

    out = HERE / "graphs_final" / imgfile.name
    im.save(out)
    print("wrote", out)


def main():
    ORIG.mkdir(parents=True, exist_ok=True)
    for name in ("waveforms_1kHz.png", "supply_waveforms.png",
                 "C3_330nF.png", "C3_470nF.png", "C3_680nF.png"):
        src = HERE / "graphs_final" / name
        if not (ORIG / name).exists():
            (ORIG / name).write_bytes(src.read_bytes())
    t, col = load_raw()

    wf_panes = [
        dict(color=(255, 0, 0), rows=(18, 140), sig="V(+12vrail)",
             markers=[(8.706, 12.39258, "V"), (4.316, 12.37985, "V")],
             badge="Vpp = 12.7 mV, mean = 12.388 V"),
        dict(color=(0, 175, 175), rows=(163, 285), sig="V(tp1)",
             markers=[(0.250, 5.000000, "V"), (0.750, -5.000000, "V")],
             badge="Vpp = 10.000 V"),
        dict(color=(255, 0, 255), rows=(308, 430), sig="V(triangular_wave)",
             markers=[(0.500, 0.244888, "V"), (3.000, -0.244849, "V")],
             badge="Vpp = 0.4897 V"),
        dict(color=(0, 128, 0), rows=(453, 575), sig="V(amplified_triangular_wave)",
             markers=[(0.000, 2.960536, "V"), (3.500, -2.924080, "V")],
             badge="Vpp = 5.885 V"),
        dict(color=(128, 0, 128), rows=(598, 720), sig="V(sin_wave)",
             markers=[(0.197, 0.411173, "V"), (3.696, -0.385216, "V")],
             badge="Vpp = 0.796 V, mean = 0.014 V"),
        dict(color=(0, 0, 255), rows=(743, 868), sig="V(amplified_sin_wave)",
             markers=[(3.695, 2.076276, "V"), (0.196, -2.148472, "V")],
             badge="Vpp = 4.225 V, mean = 0.004 V"),
    ]
    annotate(HERE / "graphs_final" / "waveforms_1kHz.png", wf_panes, t, col)

    supp_panes = [
        dict(color=(0, 255, 0), rows=(18, 212), sig="V(+12vrail)",
             markers=[(8.706, 12.39258, "V"), (4.316, 12.37985, "V")],
             badge="Vpp = 12.7 mV, mean = 12.388 V"),
        dict(color=(0, 0, 255), rows=(234, 429), sig="V(n003)",
             markers=[(5.197, 16.29166, "V"), (4.146, 15.72496, "V")],
             badge="Vpp = 0.567 V, mean = 16.011 V"),
        dict(color=(255, 0, 0), rows=(451, 648), sig="I(RS1)", yscale=1e-3,
             markers=[(4.137, -27.87213, "mA"), (5.196, -32.56806, "mA")],
             badge="mean = -30.2 mA"),
        dict(color=(0, 175, 175), rows=(669, 869), sig="I(Dz1)", yscale=1e-3,
             markers=[(4.316, -17.62063, "mA"), (8.715, -19.31615, "mA")],
             badge="mean = -18.7 mA, PZ = 231 mW"),
    ]
    annotate(HERE / "graphs_final" / "supply_waveforms.png", supp_panes, t, col)

    # ---------------- split single-pane exports of the same run ------------
    split_graphs = [
        ("V(tp1).png", dict(color=(0, 175, 175), sig="V(tp1)",
             markers=[(0.250, 5.000000, "V"), (0.750, -5.000000, "V")],
             badge="Vpp = 10.000 V")),
        ("V(triangular_wave).png", dict(color=(255, 0, 255), sig="V(triangular_wave)",
             markers=[(0.500, 0.244888, "V"), (3.000, -0.244849, "V")],
             badge="Vpp = 0.4897 V")),
        ("V(amplified_triangular_wave).png", dict(color=(0, 128, 0),
             sig="V(amplified_triangular_wave)",
             markers=[(0.000, 2.960536, "V"), (3.500, -2.924080, "V")],
             badge="Vpp = 5.885 V")),
        ("V(sin_wave).png", dict(color=(128, 0, 128), sig="V(sin_wave)",
             markers=[(0.197, 0.411173, "V"), (3.696, -0.385216, "V")],
             badge="Vpp = 0.796 V, mean = 0.014 V")),
        ("V(amplified_sin_wave).png", dict(color=(0, 0, 255), sig="V(amplified_sin_wave)",
             markers=[(3.695, 2.076276, "V"), (0.196, -2.148472, "V")],
             badge="Vpp = 4.225 V, mean = 0.004 V")),
        ("12Vrail.png", dict(color=(0, 128, 0), sig="V(+12vrail)",
             markers=[(8.706, 12.39258, "V"), (4.316, 12.37985, "V")],
             badge="Vpp = 12.7 mV, mean = 12.388 V")),
        ("V(n003).png", dict(color=(0, 0, 255), sig="V(n003)",
             markers=[(5.197, 16.29166, "V"), (4.146, 15.72496, "V")],
             badge="Vpp = 0.567 V, mean = 16.011 V")),
        ("I(RS1).png", dict(color=(255, 0, 0), sig="I(RS1)", yscale=1e-3,
             markers=[(4.137, -27.87213, "mA"), (5.196, -32.56806, "mA")],
             badge="mean = -30.2 mA")),
        ("I(Dz1).png", dict(color=(0, 175, 175), sig="I(Dz1)", yscale=1e-3,
             markers=[(4.316, -17.62063, "mA"), (8.715, -19.31615, "mA")],
             badge="mean = -18.7 mA, PZ = 231 mW")),
    ]
    for fname, pdict in split_graphs:
        imfile = HERE / "graphs_final" / fname
        c0, c1, r0, r1 = detect_frame(imfile, pdict["color"])
        pdict.update(rows=(r0, r1), c0=c0, c1=c1)
        annotate(imfile, [pdict], t, col, fsize=26, bsize=24)

    # ---------------- C3 variation graphs (single panes) -------------------
    c3_sets = [
        ("C3_330nF.png", "variation/full_alt_1kHz_C3_330n.raw",
         [(0.675, 2.516469, "V"), (0.177, -2.922647, "V")], "C3 = 330 nF, Vpp = 5.439 V"),
        ("C3_470nF.png", "full_alt_1kHz.raw",
         [(3.695, 2.076276, "V"), (0.196, -2.148472, "V")], "C3 = 470 nF, Vpp = 4.225 V"),
        ("C3_680nF.png", "variation/full_alt_1kHz_C3_680n.raw",
         [(3.706, 1.487967, "V"), (0.207, -1.508353, "V")], "C3 = 680 nF, Vpp = 2.996 V"),
    ]
    for fname, rawpath, markers, badge in c3_sets:
        names, data = m.read_raw(HERE / rawpath)
        tt = data[:, 0]
        cc = lambda n, names=names, data=data: data[:, names.index(n)]
        rows = (18, 799) if fname == "C3_330nF.png" else (18, 868)
        panes = [dict(color=(0, 0, 255), rows=rows, sig="V(amplified_sin_wave)",
                      c0=42, xshift_ms=0.0025, markers=markers, badge=badge)]
        annotate(HERE / "graphs_final" / fname, panes, tt, cc)


if __name__ == "__main__":
    main()
