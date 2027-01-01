#!/usr/bin/env python3
"""Plot the C3 parameter-variation waveforms in LTspice style (ltspice_theme).

Reads the design run and the two C3-variation runs and writes
graphs_final/c3_variation.png: two stacked panes (filter output TP4 and final
output TP5) with the three C3 values overlaid over two periods (2 ms), with
the Vpp values of Table 8 marked.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import measure_ranges as m  # noqa: E402
import ltspice_theme as lt   # noqa: E402

RUNS = [
    ("330 nF", "variation/full_alt_1kHz_C3_330n.raw", lt.GREEN, "#007800"),
    ("470 nF", "full_alt_1kHz.raw", lt.BLUE, "#0000a0"),
    ("680 nF", "variation/full_alt_1kHz_C3_680n.raw", lt.RED, "#a00000"),
]


def load(path):
    names, data = m.read_raw(HERE / path)
    t = data[:, 0]
    return t, {n: data[:, names.index(n)] for n in
               ("V(sin_wave)", "V(amplified_sin_wave)")}


def main():
    lt.apply()
    fig, axs = lt.figure(2)
    t_ref = None
    for label, path, colour, dark in RUNS:
        t, sig = load(path)
        if t_ref is None:
            t_ref = t
        win = t <= 2.0e-3 + 1e-12
        tu = np.linspace(0.0, 2.0e-3, 1000, endpoint=False)
        tp4 = np.interp(tu, t[win], sig["V(sin_wave)"][win])
        tp5 = np.interp(tu, t[win], sig["V(amplified_sin_wave)"][win])
        axs[0].plot(tu, tp4, color=colour, label=f"$C_3$ = {label}")
        axs[1].plot(tu, tp5, color=colour, label=f"$C_3$ = {label}")
        # Vpp over the first four periods (report window) for annotation
        mres = m.measure(HERE / path, 1000.0)
        vpp4 = mres["signal"]["tp4"]["pp"]
        vpp5 = mres["signal"]["out"]["pp"]
        # mark the positive peak in the plotted 2 ms window
        i4, i5 = int(np.argmax(tp4)), int(np.argmax(tp5))
        axs[0].plot(tu[i4], tp4[i4], "o", ms=5, mfc="white", mec=dark, mew=1.6, zorder=5)
        axs[1].plot(tu[i5], tp5[i5], "o", ms=5, mfc="white", mec=dark, mew=1.6, zorder=5)
        axs[0].annotate(f"Vpp = {vpp4:.3f} V", (tu[i4], tp4[i4]),
                        xytext=(8, -2), textcoords="offset points",
                        color=dark, fontsize=10, fontweight="bold",
                        bbox=dict(facecolor="white", edgecolor=dark, pad=1.5))
        axs[1].annotate(f"Vpp = {vpp5:.3f} V", (tu[i5], tp5[i5]),
                        xytext=(8, -2), textcoords="offset points",
                        color=dark, fontsize=10, fontweight="bold",
                        bbox=dict(facecolor="white", edgecolor=dark, pad=1.5))

    lt.finish(fig, xunit="s", yunit="V", active=1)
    axs[0].text(0.008, 0.93, "V(sin_wave)  (filter output, TP4)", transform=axs[0].transAxes,
                fontsize=10, fontweight="bold", color="black")
    axs[1].text(0.008, 0.93, "V(amplified_sin_wave)  (output, TP5)", transform=axs[1].transAxes,
                fontsize=10, fontweight="bold", color="black")
    out = HERE / "graphs_final" / "c3_variation.png"
    fig.savefig(out)
    print("wrote", out)


if __name__ == "__main__":
    main()
