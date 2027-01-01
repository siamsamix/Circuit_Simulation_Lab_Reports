#!/usr/bin/env python3
"""Measure the three frequency-range LTspice runs of the ganged Cint/C3 fix.

Usage (project Python):
    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 measure_ranges.py

Reads full_alt_100Hz.raw, full_alt_1kHz.raw and full_alt_10kHz.raw from this
folder and prints (and writes results.txt / results.json) the quantities that
belong in the report: TP1-TP5 peak-to-peak, mean and harmonic distortion
(2nd-9th), the Q1/Q2/Q4/Q5 operating points, stage gains and the supply
quantities.

Signal quantities use the first four periods of the signal (0-4/f0) of the
saved record, exactly as the full_alt report.  Supply quantities use the
whole record of the 100 Hz and 1 kHz runs (40 ms = 4 ripple periods and
10 ms = 1 ripple period); the 10 kHz run saves only 4 ms, so its supply is
not re-reported (the supply circuit is identical in all three ranges).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

NODES = {
    "rail": "V(+12vrail)", "c1": "V(n003)",
    "tp1": "V(tp1)", "tp2": "V(triangular_wave)",
    "q1b": "V(n009)", "q1c": "V(n007)", "q1e": "V(n010)",
    "q2b": "V(n008)", "tp3": "V(tp3)", "pre_filter": "V(amplified_triangular_wave)",
    "tp4": "V(sin_wave)",
    "q4b": "V(n015)", "q4c": "V(n012)", "q4e": "V(n016)",
    "q5b": "V(n013)", "q5e": "V(n014)", "out": "V(amplified_sin_wave)",
}
RUNS = [("full_alt_100Hz", 100.0), ("full_alt_1kHz", 1000.0), ("full_alt_10kHz", 10000.0)]


def read_raw(path: Path):
    """LTspice 26 transient .raw: UTF-16LE header to "Binary:\\n", real forward records."""
    blob = path.read_bytes()
    marker = "Binary:\n".encode("utf-16-le")
    start = blob.find(marker)
    if start < 0:
        raise ValueError(f"{path}: no binary section")
    header = blob[:start].decode("utf-16-le")
    pos = start + len(marker)
    n_vars = int(next(l.split(":", 1)[1] for l in header.splitlines() if l.startswith("No. Variables")))
    n_pts = int(next(l.split(":", 1)[1] for l in header.splitlines() if l.startswith("No. Points")))
    names = []
    reading = False
    for line in header.splitlines():
        if line.strip() == "Variables:":
            reading = True
            continue
        if reading:
            parts = line.split()
            if len(parts) >= 3 and parts[0].isdigit():
                names.append(parts[1])
    rec = np.dtype([("t", "<f8"), ("v", "<f4", (n_vars - 1,))])
    data = np.frombuffer(blob, dtype=rec, count=n_pts, offset=pos)
    out = np.empty((n_pts, n_vars))
    out[:, 0] = data["t"]
    out[:, 1:] = data["v"]
    return names, out


def spectrum(x):
    n = len(x)
    return np.fft.rfft(x - x.mean()) * 2.0 / n


def kbin(f, span):
    k = f * span
    if abs(k - round(k)) > 1e-6:
        raise ValueError(f"{f:g} Hz is not a bin of a {span*1e3:g} ms record")
    return int(round(k))


def harmonics(x, span, f0, nh=9):
    s = spectrum(x)
    fund = abs(s[kbin(f0, span)])
    return np.array([abs(s[kbin(h * f0, span)]) / fund * 100.0 for h in range(2, nh + 1)])


def gain(a, b, span, f0):
    r = spectrum(a)[kbin(f0, span)] / spectrum(b)[kbin(f0, span)]
    return abs(r), float(np.degrees(np.angle(r)))


def measure(path: Path, f0: float):
    names, data = read_raw(path)
    col = lambda n: data[:, names.index(n)]
    t = data[:, 0]
    t0 = t[0]
    span_rec = float(t[-1] - t[0])

    # signal window: four periods if they fit in the saved record
    span_sig = 4.0 / f0 if 4.0 / f0 <= span_rec * (1 + 1e-9) else span_rec
    n_sig = int(round(1000 * span_sig / 1e-3))
    tu = np.linspace(0.0, span_sig, n_sig, endpoint=False)
    w = t <= t0 + span_sig + 1e-15
    s4 = lambda n: np.interp(tu, t[w] - t0, col(n)[w])
    n4 = lambda key: s4(NODES[key])

    res = {"f0": f0, "points": int(len(t)), "saved_ms": round(span_rec * 1e3, 3),
           "signal_span_ms": round(span_sig * 1e3, 4), "signal": {}, "dc": {}, "gain": {}}
    for key in ("tp1", "tp2", "tp3", "tp4", "out"):
        x = n4(key)
        h = harmonics(x, span_sig, f0)
        res["signal"][key] = {
            "pp": float(x.max() - x.min()), "mean": float(x.mean()),
            "h": [float(v) for v in h], "thd": float(np.sqrt(np.sum(h * h))),
        }
    for q, (b, e, c) in {"q1": ("q1b", "q1e", "q1c"), "q4": ("q4b", "q4e", "q4c")}.items():
        ic = s4(f"Ic({q.upper()})") * 1e3
        d = {"vb": float(n4(b).mean()), "ve": float(n4(e).mean()),
             "vc": float(n4(c).mean()),
             "ic_ma": float(ic.mean()), "ic_min": float(ic.min()), "ic_max": float(ic.max())}
        d["vbe"] = d["vb"] - d["ve"]
        res["dc"][q] = d
    for q, (b, e) in {"q2": ("q2b", "tp3"), "q5": ("q5b", "q5e")}.items():
        ie = -s4(f"Ie({q.upper()})") * 1e3
        res["dc"][q] = {"vb": float(n4(b).mean()), "ve": float(n4(e).mean()),
                        "ie_ma": float(ie.mean())}
    res["gain"]["q1_ce"] = gain(n4("q1c"), n4("q1b"), span_sig, f0)[0]
    res["gain"]["rc_filter"] = gain(n4("tp4"), n4("pre_filter"), span_sig, f0)[0]
    res["gain"]["q4_ce"] = gain(n4("q4c"), n4("q4b"), span_sig, f0)[0]
    res["gain"]["q5_cc"] = gain(n4("q5e"), n4("q5b"), span_sig, f0)[0]

    # supply: only when the saved record is an integer number of 100 Hz periods
    n_rip = span_rec / 0.010
    if abs(n_rip - round(n_rip)) < 1e-6:
        tu10 = np.linspace(t0, t[-1], 10000, endpoint=False)
        u = lambda n: np.interp(tu10, t, col(n))
        rail, c1 = u(NODES["rail"]), u(NODES["c1"])
        irs = -u("I(RS1)") * 1e3
        iz = -u("I(Dz1)") * 1e3
        res["supply"] = {"rail_mean": float(rail.mean()), "rail_pp_mv": float((rail.max() - rail.min()) * 1e3),
                         "c1_mean": float(c1.mean()), "c1_pp": float(c1.max() - c1.min()),
                         "irs_ma": float(irs.mean()), "iz_ma": float(iz.mean()),
                         "pz_mw": float(np.mean(rail * iz)), "chain_ma": float((irs - iz).mean())}
    return res


def main():
    out = {}
    for name, f0 in RUNS:
        r = measure(HERE / f"{name}.raw", f0)
        out[name] = r
        s = r["signal"]
        print(f"\n== {name}  (f0 = {f0:g} Hz, saved {r['saved_ms']:g} ms, {r['points']} pts) ==")
        for key, label in (("tp1", "TP1"), ("tp2", "TP2"), ("tp3", "TP3"), ("tp4", "TP4"), ("out", "TP5")):
            x = s[key]
            print(f"  {label}: {x['pp']:.4f} Vpp, mean {x['mean']:.4f} V, THD {x['thd']:.3f} %  "
                  f"h2-9: " + " ".join(f"{v:.2f}" for v in x["h"]))
        d = r["dc"]
        print(f"  Q1: VB {d['q1']['vb']:.4f} VE {d['q1']['ve']:.4f} VC {d['q1']['vc']:.4f} IC {d['q1']['ic_ma']:.3f} mA")
        print(f"  Q4: VB {d['q4']['vb']:.4f} VE {d['q4']['ve']:.4f} VC {d['q4']['vc']:.4f} IC {d['q4']['ic_ma']:.3f} mA "
              f"(min {d['q4']['ic_min']:.3f}, max {d['q4']['ic_max']:.3f})")
        g = r["gain"]
        print(f"  gains: |Av1| {g['q1_ce']:.2f}  |H| {g['rc_filter']:.4f}  |Av4| {g['q4_ce']:.2f}  |Av5| {g['q5_cc']:.4f}")
        if "supply" in r:
            sp = r["supply"]
            print(f"  supply: rail {sp['rail_mean']:.4f} V / {sp['rail_pp_mv']:.1f} mVpp; C1 {sp['c1_mean']:.3f} V / "
                  f"{sp['c1_pp']:.3f} Vpp; IRS {sp['irs_ma']:.2f} mA; IZ {sp['iz_ma']:.2f} mA; PZ {sp['pz_mw']:.1f} mW")
    (HERE / "results.json").write_text(json.dumps(out, indent=1))
    print(f"\nwrote {HERE / 'results.json'}")


if __name__ == "__main__":
    main()
