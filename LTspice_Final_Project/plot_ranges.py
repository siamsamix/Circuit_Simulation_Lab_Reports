#!/usr/bin/env python3
"""Quick visual check of the three range runs: TP4 (filtered) and TP5 (output)
over four signal periods, one row per range.

Usage:
    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 plot_ranges.py
Writes ranges_overview.png next to this script.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from measure_ranges import NODES, RUNS, read_raw

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 9, "axes.labelsize": 9, "axes.titlesize": 9, "savefig.dpi": 200,
                     "savefig.bbox": "tight"})

fig, axes = plt.subplots(len(RUNS), 2, figsize=(8.5, 6.4))
for row, (name, f0) in enumerate(RUNS):
    names, data = read_raw(HERE / f"{name}.raw")
    t = data[:, 0] - data[0, 0]
    span = 4.0 / f0
    w = t <= span * (1 + 1e-9) + 1e-15
    tu = np.linspace(0, span, int(round(1000 * span / 1e-3)), endpoint=False)
    for col, (key, label) in enumerate((("tp4", "TP4 filtered"), ("out", "TP5 output"))):
        y = np.interp(tu, t[w], data[w, names.index(NODES[key])])
        ax = axes[row, col]
        ax.plot(tu * 1e3, y)
        ax.grid(True, linewidth=0.4, alpha=0.35)
        ax.set_title(f"{label}  ({f0:g} Hz range)")
        ax.set_xlabel("Time (ms)")
        ax.set_xlim(0, span * 1e3)
        ax.xaxis.set_major_locator(MaxNLocator(5))
        if col == 0:
            ax.set_ylabel("Voltage (V)")
fig.suptitle("Frequency-range fix: four signal periods at each range (Cint and C3 switched together)", y=1.0)
fig.tight_layout()
fig.savefig(HERE / "ranges_overview.png")
print("wrote", HERE / "ranges_overview.png")
