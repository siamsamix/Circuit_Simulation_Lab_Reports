#!/usr/bin/env python3
r"""Figures of the full_alt theory book.

    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 make_book_figures.py

Reads the saved report run (../../ltspice_data/full_alt.raw), the what-if
results (../code/variants.json) and the start-up envelope (../data/
startup_envelope.csv) and writes the PNGs into ../figures/.  The four report
graphs are reused unchanged from ../../graphs_full_alt/.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from fa_measure import SAVED_NODES
from fa_raw import Run, harmonics, kbin, spectrum

HERE = Path(__file__).resolve().parent
BOOK = HERE.parent
RAW = BOOK.parent / "ltspice_data" / "full_alt.raw"
FIG = BOOK / "figures"
FIG.mkdir(exist_ok=True)

# ----------------------------------------------------------------------
# Style: the book palette, "Quantity (unit)" axis labels
# ----------------------------------------------------------------------
INK, ACCENT, RUST, MOSS = "#132433", "#0B4F6C", "#A63A2B", "#2F5D3A"
ORANGE, PURPLE, SLATE, SAND = "#C77D1A", "#6B4C9A", "#5A6672", "#F5F2E9"
plt.rcParams.update({
    "font.size": 9, "font.family": "DejaVu Sans", "axes.titlesize": 9.5,
    "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 8, "ytick.labelsize": 8,
    "axes.edgecolor": INK, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": INK, "ytick.color": INK, "axes.grid": True,
    "grid.color": "#C9D1D8", "grid.linewidth": 0.5, "grid.alpha": 0.8,
    "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 1.3, "legend.frameon": False, "figure.dpi": 200,
    "savefig.dpi": 200, "savefig.bbox": "tight", "savefig.pad_inches": 0.08,
})
PALETTE = [ACCENT, RUST, MOSS, ORANGE, PURPLE, SLATE]

run = Run.from_file(RAW, SAVED_NODES)
t10 = run.tu10 * 1e3                       # ms, whole record
t4 = run.tu_sig * 1e3                      # ms, four periods
V = json.loads((HERE / "variants.json").read_text())


def save(fig, name):
    fig.savefig(FIG / name)
    plt.close(fig)
    print("wrote", name)


def panel_label(ax, s):
    ax.text(0.0, 1.025, s, transform=ax.transAxes, fontsize=9.5, fontweight="bold", color=ACCENT, va="bottom")


# ----------------------------------------------------------------------
# 1. dc levels and swings down the chain
# ----------------------------------------------------------------------
def fig_chain_levels():
    nodes = [("tp1", "TP1\nsquare"), ("tp2", "TP2\ntriangle"), ("q1b", "Q1\nbase"),
             ("q1c", "Q1\ncollector"), ("tp3", "TP3\nampl. tri."), ("tp4", "TP4\nfiltered"),
             ("q4b", "Q4\nbase"), ("q4c", "Q4\ncollector"), ("out", "TP5\noutput")]
    fig, ax = plt.subplots(figsize=(7.0, 3.5))
    rail = float(run.n10("rail").mean())
    for i, (k, lab) in enumerate(nodes):
        x = run.n4(k)
        col = ACCENT if k in ("tp1", "tp2", "tp3", "tp4", "out") else SLATE
        ax.vlines(i, x.min(), x.max(), color=col, lw=5 if k in ("tp3", "out", "q4c", "q1c") else 9, alpha=0.85)
        ax.plot(i, x.mean(), "o", color=RUST, ms=5, zorder=5)
        mean = 0.0 if abs(x.mean()) < 5e-3 else x.mean()
        # neighbours with tall bars get labels that point away from each other
        ha, dx, dy = {"q1c": ("right", -5, 6), "tp3": ("left", 5, 6)}.get(k, ("center", 0, 8))
        if k == "q4c":
            ax.annotate(f"{mean:.2f} V dc, {x.max()-x.min():.3f} V$_{{pp}}$", (i, x.min()), textcoords="offset points",
                        xytext=(0, -12), ha="center", va="top", fontsize=7, color=INK)
        else:
            ax.annotate(f"{mean:.2f} V dc, {x.max()-x.min():.3f} V$_{{pp}}$", (i, x.max()), textcoords="offset points",
                        xytext=(dx, dy), ha=ha, va="bottom", fontsize=7, color=INK)
    ax.axhline(rail, color=RUST, lw=0.9, ls="--")
    ax.text(-0.5, rail + 0.15, f"rail {rail:.3f} V", ha="left", va="bottom", fontsize=7.5, color=RUST)
    ax.axhline(0, color=INK, lw=0.8)
    ax.set_xticks(range(len(nodes)))
    ax.set_xticklabels([lab for _, lab in nodes], fontsize=7.5)
    ax.set_xlim(-0.6, len(nodes) - 0.4)
    ax.set_ylim(-5.6, 14.6)
    ax.set_ylabel("Voltage (V)")
    ax.set_title("dc level (dot) and peak-to-peak swing (bar) at every node of the report run", fontsize=9)
    save(fig, "chain_levels.png")


# ----------------------------------------------------------------------
# 2. The supply over one ripple period
# ----------------------------------------------------------------------
def fig_supply():
    i5, i6 = run.u10("I(D5)") * 1e3, run.u10("I(D6)") * 1e3
    irec = i5 + i6
    on = irec > 0.01 * irec.max()
    c1, rail = run.n10("c1"), run.n10("rail")
    irs, iz = -run.u10("I(RS1)") * 1e3, -run.u10("I(Dz1)") * 1e3
    fig, axs = plt.subplots(3, 1, figsize=(6.6, 5.6), sharex=True,
                            gridspec_kw={"height_ratios": [1.1, 1, 1.1], "hspace": 0.16})
    for ax in axs:
        ax.axvspan(t10[on][0], t10[on][-1], color=SAND, zorder=0)
    axs[0].plot(t10, c1, color=ACCENT)
    axs[0].set_ylabel("Voltage across $C_1$ (V)")
    axs[0].set_ylim(15.6, 16.45)
    axs[0].annotate(f"mean {c1.mean():.3f} V\nripple {1e3*(c1.max()-c1.min()):.0f} mV$_{{pp}}$",
                    (0.6, 16.36), fontsize=7.5, color=ACCENT, va="top")
    axs[1].plot(t10, (rail - 12.0) * 1e3, color=RUST)
    axs[1].set_ylabel("Rail above 12 V (mV)")
    axs[1].set_ylim(340, 420)
    axs[1].annotate(f"mean 12.386 V\nripple {1e3*(rail.max()-rail.min()):.1f} mV$_{{pp}}$",
                    (0.6, 412), fontsize=7.5, color=RUST, va="top")
    axs[2].plot(t10, irs, color=MOSS, label="series resistor $R_{S1}$")
    axs[2].plot(t10, iz, color=PURPLE, label="Zener $D_{Z1}$")
    axs[2].set_ylabel("Current (mA)")
    axs[2].set_ylim(0, 40)
    axs[2].legend(loc="upper center", ncol=2, bbox_to_anchor=(0.62, 1.0))
    ax2 = axs[2].twinx()
    ax2.plot(t10, irec, color=ORANGE, lw=1.0, label="rectifier current $D_5+D_6$")
    ax2.set_ylabel("Rectifier current (mA)", color=ORANGE)
    ax2.tick_params(axis="y", colors=ORANGE)
    ax2.set_ylim(0, 1100)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    ax2.spines["right"].set_color(ORANGE)
    axs[2].set_xlim(0, 10)
    axs[2].set_xlabel("Time (ms)")
    axs[2].annotate(f"diodes conduct for {1e2*np.mean(on):.1f} % of the period,\npeak {irec.max():.0f} mA, mean {irec.mean():.1f} mA",
                    (5.5, 2.0), fontsize=7.5, color=ORANGE, va="bottom")
    panel_label(axs[0], "(a)"); panel_label(axs[1], "(b)"); panel_label(axs[2], "(c)")
    save(fig, "supply_window.png")


# ----------------------------------------------------------------------
# 3. Graphical analysis of the Zener regulator
# ----------------------------------------------------------------------
VT, BV, NBV, RS_, IBV = 0.025865, 12.0, 5.0, 0.5, 1e-3
def vz(iz):            # BZX84C12L model in breakdown, iz in A
    return BV + NBV * VT * np.log(iz / IBV) + RS_ * iz


def fig_zener():
    s = V["base_settled"]["measure"]["supply"]
    i_ua = np.logspace(np.log10(0.3e-3), np.log10(60e-3), 400)   # A
    i_ma = i_ua * 1e3
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(6.8, 3.0), gridspec_kw={"width_ratios": [1.5, 1]})
    ax.plot(vz(i_ua), i_ma, color=ACCENT, lw=1.6, label="Zener characteristic (model)")
    chain = s["chain_mean"] * 1e-3
    for vc, col, lab in ((s["c1"]["min"], SLATE, "$C_1$ at its minimum"), (s["c1"]["mean"], INK, "$C_1$ at its mean"),
                         (s["c1"]["max"], ORANGE, "$C_1$ at its maximum")):
        il = np.linspace(0, 60e-3, 300)
        ax.plot(vc - 120.0 * (il + chain), il * 1e3, color=col, lw=0.9, ls="--", label=lab)
    ax.plot(s["rail"]["mean"], s["iz_mean"], "o", color=RUST, ms=6, zorder=5)
    ax.annotate(f"operating point\n{s['rail']['mean']:.3f} V, {s['iz_mean']:.2f} mA", (s["rail"]["mean"], s["iz_mean"]),
                textcoords="offset points", xytext=(-95, 12), fontsize=7.5, color=RUST,
                arrowprops=dict(arrowstyle="-", color=RUST, lw=0.6))
    ax.set_xlim(11.0, 13.4)
    ax.set_ylim(0, 60)
    ax.set_xlabel("Voltage across the Zener (V)")
    ax.set_ylabel("Zener current $I_Z$ (mA)")
    ax.legend(loc="upper left", fontsize=6.8)
    ax.set_title("Load lines from $C_1$ through $R_{S1}$ = 120 $\\Omega$", fontsize=8.5)
    rz = NBV * VT / i_ua + RS_
    ax2.loglog(i_ma, rz, color=MOSS)
    ax2.plot(s["iz_mean"], NBV * VT / (s["iz_mean"] * 1e-3) + RS_, "o", color=RUST, ms=5)
    ax2.annotate(f"{NBV*VT/(s['iz_mean']*1e-3)+RS_:.1f} $\\Omega$ at {s['iz_mean']:.1f} mA",
                 (s["iz_mean"], NBV * VT / (s["iz_mean"] * 1e-3) + RS_), textcoords="offset points",
                 xytext=(-10, 10), fontsize=7, color=RUST, ha="right")
    ax2.axvline(5, color=SLATE, lw=0.8, ls=":")
    ax2.text(5.3, 120, "5 mA\ntest current", fontsize=6.5, color=SLATE)
    ax2.set_xlabel("Zener current $I_Z$ (mA)")
    ax2.set_ylabel("Dynamic resistance $r_z$ ($\\Omega$)")
    ax2.set_title("The knee: $r_z$ rises as $I_Z$ falls", fontsize=8.5)
    save(fig, "zener_graph.png")


# ----------------------------------------------------------------------
# 4. The integrator: exponential against linear
# ----------------------------------------------------------------------
def fig_integrator():
    tp1, tp2 = run.n4("tp1"), run.n4("tp2")
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(6.6, 4.0), sharex=True, gridspec_kw={"height_ratios": [1.2, 1], "hspace": 0.3})
    ax.plot(t4, tp1, color=SLATE, label="TP1, square wave (left axis)")
    ax.set_ylabel("TP1 voltage (V)")
    ax.set_ylim(-6.2, 11)
    axb = ax.twinx()
    axb.plot(t4, tp2, color=ACCENT, label="TP2, triangle (right axis)")
    axb.set_ylabel("TP2 voltage (V)", color=ACCENT)
    axb.tick_params(axis="y", colors=ACCENT)
    axb.set_ylim(-0.6, 1.1)
    axb.grid(False)
    axb.spines["right"].set_visible(True)
    axb.spines["right"].set_color(ACCENT)
    h, = ax.plot([], [], color=SLATE); t, = axb.plot([], [], color=ACCENT)
    ax.legend([h, t], ["TP1, square wave (left axis)", "TP2, triangle (right axis)"], loc="upper right")
    ax.set_title("$R_{int}C_{int}$ = 5.1 ms against a half-period of 0.5 ms: the capacitor moves almost linearly", fontsize=9, pad=8)
    # deviation from the straight chord of each half-period (the triangle turns every 0.5 ms)
    dev = np.empty_like(tp2)
    for k in range(8):
        seg = (t4 >= 0.5 * k) & (t4 <= 0.5 * (k + 1))
        a, b = tp2[seg][0], tp2[seg][-1]
        dev[seg] = tp2[seg] - (a + (b - a) * (t4[seg] - 0.5 * k) / 0.5)
    dev[np.abs(((t4 + 0.25) % 0.5) - 0.25) < 0.004] = np.nan   # the pulse edges themselves
    ax2.plot(t4, dev * 1e3, color=RUST)
    ax2.axhline(0, color=INK, lw=0.7)
    ax2.set_xlabel("Time (ms)")
    ax2.set_ylabel("TP2 minus its chord (mV)")
    ax2.set_xlim(0, 4)
    pp = tp2.max() - tp2.min()
    dmax = np.nanmax(np.abs(dev))
    ax2.set_ylim(-3 * dmax * 1e3, 3 * dmax * 1e3)
    ax2.set_title(f"Deviation from a straight line: at most {dmax*1e3:.1f} mV, that is {100*dmax/pp:.1f} % of the {pp:.4f} V$_{{pp}}$ swing", fontsize=8.5)
    save(fig, "integrator.png")


# ----------------------------------------------------------------------
# 5. Triangle, filtered wave and a pure sine
# ----------------------------------------------------------------------
def fig_triangle_sine():
    tp3, tp4 = run.n4("tp3"), run.n4("tp4")
    w = t4 <= 2.0
    n3 = (tp3 - tp3.mean()) / np.max(np.abs(tp3 - tp3.mean()))
    n4 = (tp4 - tp4.mean()) / np.max(np.abs(tp4 - tp4.mean()))
    # the fundamental of the filtered wave, fitted over the four periods (a sine and a cosine)
    ph = 2 * np.pi * 1e3 * run.tu_sig
    M = np.column_stack([np.sin(ph), np.cos(ph)])
    (a, b), *_ = np.linalg.lstsq(M, n4, rcond=None)
    s = a * np.sin(ph) + b * np.cos(ph)
    res = n4 - s
    pk = np.hypot(a, b)
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(6.6, 4.1), sharex=True, gridspec_kw={"height_ratios": [1.3, 1], "hspace": 0.3})
    ax.plot(t4[w], n3[w], color=SLATE, label="triangle at TP3, normalised")
    ax.plot(t4[w], n4[w], color=ACCENT, lw=2.2, label="filtered wave at TP4, normalised")
    ax.plot(t4[w], s[w] / pk, color=RUST, lw=1.0, ls=(0, (3, 2)), zorder=5,
            label="pure sine (the fundamental of TP4)")
    ax.set_ylabel("Voltage (normalised)")
    ax.set_ylim(-1.15, 1.15)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, fontsize=7.0, handlelength=1.8,
              columnspacing=1.2, borderaxespad=0.1)
    ax.set_title("One RC section turns the triangle into a near-sine", fontsize=9, pad=20)
    ax2.plot(t4, res / pk * 1e3, color=RUST)
    ax2.axhline(0, color=INK, lw=0.7)
    ax2.set_ylabel("TP4 minus its sine (per mille)")
    ax2.set_xlabel("Time (ms)")
    ax2.set_xlim(0, 4)
    h3 = V['base_report']['measure']['signal']['tp4']['h'][1]
    ax2.set_title(f"TP4 minus its own fundamental: at most {100*np.max(np.abs(res))/pk:.1f} % of it; the third harmonic alone is {h3:.2f} %", fontsize=8, pad=6)
    save(fig, "triangle_vs_sine.png")


# ----------------------------------------------------------------------
# 6. The low-pass filter: response and harmonic ladder
# ----------------------------------------------------------------------
R1, C3 = 2e3, 470e-9
FC = 1 / (2 * np.pi * R1 * C3)


def fig_filter():
    f = np.logspace(0, 5, 600)
    x = 2 * np.pi * f * R1 * C3
    H = 1 / np.sqrt(1 + x * x)
    # with the loading of Q4 (5.2 kOhm in parallel with C3) and Csh
    w = 2 * np.pi * f
    zin4 = 5.2e3
    zc = zin4 / (1 + 1j * w * C3 * zin4)                 # C3 in parallel with the input of Q4
    Hl = np.abs(zc / (R1 + 1 / (1j * w * 10e-6) + zc))   # through the coupling capacitor Csh
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(6.8, 3.0), gridspec_kw={"width_ratios": [1.25, 1]})
    ax.semilogx(f, H, color=ACCENT, label="ideal $R_1$, $C_3$")
    ax.semilogx(f, Hl, color=ACCENT, lw=0.9, ls="--", label="with the loading of $Q_4$")
    ax.axvline(FC, color=SLATE, lw=0.8, ls=":")
    ax.text(FC * 1.08, 0.93, f"$f_c$ = {FC:.0f} Hz", fontsize=7.5, color=SLATE)
    hn_all = []
    for n in (1, 3, 5, 7, 9):
        fn = n * 1e3
        hn = 1 / np.sqrt(1 + (2 * np.pi * fn * R1 * C3) ** 2)
        hn_all.append(hn)
        ax.plot(fn, hn, "o", color=RUST, ms=4)
    ax.text(0.97, 0.95, "at the harmonics of 1 kHz:\n" + "\n".join(f"{l}   {h:.3f}" for l, h in zip(("1st", "3rd", "5th", "7th", "9th"), hn_all)),
            transform=ax.transAxes, fontsize=6.8, color=RUST, ha="right", va="top")
    ax.set_ylim(0, 1.02)
    ax.set_xlim(10, 1e5)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Magnitude $|H|$")
    ax.legend(loc="lower left", fontsize=7)
    ax.set_title("Response of $R_1C_3$ (2 k$\\Omega$, 470 nF)", fontsize=8.5)
    n = np.array([1, 3, 5, 7, 9])
    tri = 100 / n ** 2
    xx = 2 * np.pi * 1e3 * R1 * C3
    pred = tri * np.sqrt((1 + xx * xx) / (1 + (n * xx) ** 2))
    sig = V["base_report"]["measure"]["signal"]
    meas = np.array([100.0, sig["tp4"]["h"][1], sig["tp4"]["h"][3], sig["tp4"]["h"][5], sig["tp4"]["h"][7]])
    meas3 = np.array([100.0, sig["tp3"]["h"][1], sig["tp3"]["h"][3], sig["tp3"]["h"][5], sig["tp3"]["h"][7]])
    k = np.arange(len(n))
    ax2.bar(k - 0.27, meas3, width=0.25, color=SLATE, label="triangle at TP3")
    ax2.plot(k, pred, "_", color=RUST, ms=16, mew=2.2, label="Eq. prediction")
    ax2.bar(k + 0.27, meas, width=0.25, color=ACCENT, label="measured at TP4")
    for kk, p, m, g in zip(k[1:], pred[1:], meas[1:], meas3[1:]):
        ax2.text(kk + 0.27, m + 3, f"{m:.2f}", ha="center", va="bottom", fontsize=6.5, color=ACCENT)
        ax2.text(kk - 0.27, max(g, p) + 3, f"{p:.2f}", ha="center", va="bottom", fontsize=6.5, color=RUST)
    ax2.set_xticks(k)
    ax2.set_xticklabels(["1st", "3rd", "5th", "7th", "9th"])
    ax2.set_ylim(0, 160)
    ax2.set_ylabel("Amplitude (% of fundamental)", fontsize=8)
    ax2.legend(fontsize=6.8, loc="upper right")
    ax2.set_title("Harmonics before (grey) and after (blue) the filter", fontsize=8.5)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.suptitle("One RC section: the fundamental loses a factor 6, the $n$th harmonic a factor $6n$, so $1/n^2$ becomes $1/n^3$", fontsize=9, y=0.995)
    save(fig, "filter_bode.png")


# ----------------------------------------------------------------------
# 7. Load lines and the real trajectories of Q1 and Q4
# ----------------------------------------------------------------------
def fig_loadlines():
    rail = float(run.n10("rail").mean())
    fig, axs = plt.subplots(1, 2, figsize=(6.8, 3.2))
    for ax, (q, c, e, rc, re_un, re_tot, rload, title) in zip(axs, (
            ("Q1", "q1c", "q1e", 2.7e3, 150, 580, 2.05e3, "Q1: plenty of headroom"),
            ("Q4", "q4c", "q4e", 1.0e3, 150, 580, 0.90e3, "Q4: the top of the swing reaches cutoff"))):
        vce = run.n4(c) - run.n4(e)
        ic = run.u4(f"Ic({q})") * 1e3
        vq, iq = float(vce.mean()), float(ic.mean())
        v = np.linspace(0, rail, 300)
        ax.plot(v, (rail - v) / (rc + re_tot) * 1e3, color=SLATE, lw=0.9, ls=":", label="dc load line")
        rac = rload + re_un
        v2 = np.linspace(vq - (iq * 1e-3) * rac, vq + (iq * 1e-3) * rac, 50)
        ax.plot(v2, iq - (v2 - vq) / rac * 1e3, color=RUST, lw=0.9, ls="--", label="ac load line")
        ax.plot(vce, ic, color=ACCENT, lw=1.0, alpha=0.9, label="simulated trajectory (4 periods)")
        ax.plot(vq, iq, "o", color=RUST, ms=5, zorder=5)
        ax.annotate(f"Q: {vq:.2f} V, {iq:.2f} mA", (vq, iq), textcoords="offset points", xytext=(6, 8), fontsize=7, color=RUST)
        ax.set_xlim(0, rail + 0.4)
        ax.set_ylim(-0.4, 5.6)
        ax.set_xlabel("$V_{CE}$ (V)")
        ax.set_ylabel("$I_C$ (mA)")
        ax.set_title(title, fontsize=8.5)
        ax.legend(fontsize=6.5, loc="upper right")
        if q == "Q4":
            ax.axhline(0, color=INK, lw=0.7)
            ax.annotate("cutoff: $I_C$ falls to\n0.05 mA at the peak", (vce[np.argmin(ic)], ic.min()),
                        textcoords="offset points", xytext=(-100, 22), fontsize=6.8, color=ACCENT,
                        arrowprops=dict(arrowstyle="->", color=ACCENT, lw=0.6))
    save(fig, "loadlines.png")


# ----------------------------------------------------------------------
# 8. Why Q4 distorts: the emitter-current budget
# ----------------------------------------------------------------------
def fig_q4_clip():
    vb, ve, vc = run.n4("tp4"), run.n4("q4e"), run.n4("q4c")
    ic = run.u4("Ic(Q4)") * 1e3
    ie = -run.u4("Ie(Q4)") * 1e3
    w = t4 <= 2.0
    rail = float(run.n10("rail").mean())
    fig, axs = plt.subplots(3, 1, figsize=(6.6, 5.6), sharex=True, gridspec_kw={"hspace": 0.42})
    axs[0].plot(t4[w], vb[w] - vb.mean(), color=ACCENT, label="Q4 base (TP4), dc removed")
    axs[0].plot(t4[w], ve[w] - ve.mean(), color=MOSS, label="Q4 emitter, dc removed")
    ie_dc = -run.u4("Ie(Q4)") * 1e3
    drop = float((ie_dc.mean() * 1e-3) * 150)
    axs[0].axhline(-drop, color=MOSS, lw=0.7, ls=":")
    axs[0].set_title(f"(a) Base and emitter of $Q_4$, dc removed: the emitter flattens where $Q_4$ cuts off, at $-I_E R_{{E5}}$ = $-{drop:.2f}$ V",
                     fontsize=7.8, loc="left")
    axs[0].legend(loc="upper right", fontsize=7)
    axs[0].set_ylabel("Voltage (V)")
    axs[0].set_ylim(-0.62, 0.62)
    off = ie < 0.3
    for a in axs:
        for seg in np.split(t4[w][off[w]], np.where(np.diff(np.where(off[w])[0]) > 1)[0] + 1) if off[w].any() else []:
            a.axvspan(seg[0], seg[-1], color=SAND, zorder=0)
    axs[1].plot(t4[w], ie[w], color=MOSS, label="$I_E$")
    axs[1].plot(t4[w], ic[w], color=RUST, label="$I_C$")
    axs[1].axhline(0, color=INK, lw=0.7)
    axs[1].set_ylim(-0.4, 5.2)
    axs[1].set_ylabel("Current (mA)")
    axs[1].legend(loc="upper right", fontsize=7)
    axs[1].set_title(f"(b) Emitter and collector current: $I_C$ falls to {ic.min():.2f} mA in the shaded intervals", fontsize=7.8, loc="left")
    axs[2].plot(t4[w], vc[w], color=ACCENT)
    axs[2].axhline(rail, color=RUST, lw=0.9, ls="--")
    axs[2].text(0.02, rail - 0.1, f"rail {rail:.3f} V", fontsize=7, color=RUST, va="top")
    axs[2].set_ylabel("Q4 collector voltage (V)")
    axs[2].set_ylim(7.6, 12.6)
    axs[2].set_xlabel("Time (ms)")
    axs[2].set_xlim(0, 2)
    axs[2].set_title("(c) Collector voltage: flattened at the rail in the same intervals", fontsize=7.8, loc="left")
    save(fig, "q4_clip.png")


# ----------------------------------------------------------------------
# 9. Start-up: the coupling capacitors charge in sequence
# ----------------------------------------------------------------------
def fig_settling():
    rows = list(csv.DictReader((BOOK / "data" / "startup_envelope.csv").open()))
    t = np.array([float(r["t_ms"]) for r in rows])
    series = [("q1c", "Q1 collector", SLATE), ("q2b", "Q2 base", ACCENT), ("q4b", "Q4 base", MOSS),
              ("q4c", "Q4 collector", RUST), ("tp4", "TP4 (filter node)", ORANGE), ("out", "TP5 (output)", PURPLE)]
    fig, ax = plt.subplots(figsize=(6.6, 3.5))
    for k, lab, col in series:
        y = np.array([float(r[f"{k}_mean"]) for r in rows])
        # a 5-point running median removes the spikes of bins that straddle a pulse edge
        y = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(y, 2, mode="edge"), 5), axis=1)
        ax.plot(t, y, color=col, lw=1.1, label=lab)
        ax.axhline(y[-1], color=col, lw=0.6, ls=":")
    ax.axvspan(490, 500, color=SAND, zorder=0)
    ax.annotate("window saved by\nthe report's run", (495, 12.45), textcoords="offset points",
                xytext=(0, 0), fontsize=7, color=INK, ha="right", va="top")
    ax.set_xscale("log")
    ax.set_xlim(3, 1600)
    ax.set_xticks([5, 10, 20, 50, 100, 200, 500, 1000])
    ax.set_xticklabels(["5", "10", "20", "50", "100", "200", "500", "1000"])
    ax.set_xlabel("Time since the start with uic (ms, logarithmic)")
    ax.set_ylabel("dc level (1 ms mean) (V)")
    ax.set_ylim(0, 12.5)
    ax.legend(loc="lower right", fontsize=6.8, ncol=3, frameon=True, facecolor="white", edgecolor="none", framealpha=0.9)
    ax.set_title("Start-up with every capacitor at 0 V: the stages settle one after another", fontsize=9)
    save(fig, "settling.png")


# ----------------------------------------------------------------------
# 10. What-if: distortion of selected variants
# ----------------------------------------------------------------------
def fig_whatif():
    order = [("amp_5", "5 V$_{pp}$ input"), ("re5_220_rc2_1k5", "$R_{E5}$ 220 $\\Omega$, $R_{C2}$ 1.5 k$\\Omega$"),
             ("re5_220", "$R_{E5}$ 220 $\\Omega$"), ("no_zener", "no Zener (rail 14.5 V)"),
             ("base_settled", "as built (settled)"), ("rc2_1k5", "$R_{C2}$ 1.5 k$\\Omega$"),
             ("rc2_2k2", "$R_{C2}$ 2.2 k$\\Omega$"), ("duty40", "40 % duty cycle"),
             ("edges_10u", "10 $\\mu$s edges"), ("re5_100", "$R_{E5}$ 100 $\\Omega$"),
             ("r1_1k", "$R_1$ 1 k$\\Omega$ (Q4 clips)"), ("amp_20", "20 V$_{pp}$ input (Q1 clips)")]
    thd = [V[n]["measure"]["signal"]["out"]["thd"] for n, _ in order]
    pp = [V[n]["measure"]["signal"]["out"]["pp"] for n, _ in order]
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    y = np.arange(len(order))
    cols = [MOSS if n in ("amp_5", "re5_220_rc2_1k5", "re5_220") else (RUST if n in ("r1_1k", "amp_20", "re5_100") else ACCENT) for n, _ in order]
    ax.barh(y, thd, color=cols, height=0.62)
    for yy, th, p in zip(y, thd, pp):
        ax.text(th + 0.3, yy, f"{th:.1f} %   ({p:.2f} V$_{{pp}}$)", va="center", fontsize=7)
    ax.set_yticks(y)
    ax.set_yticklabels([l for _, l in order], fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 32)
    ax.set_xlabel("Distortion of the output at TP5, harmonics 2nd to 9th (% of the fundamental)")
    ax.grid(axis="y", visible=False)
    ax.set_title("What changes the distortion (each row is one change, all other values as built)", fontsize=9)
    save(fig, "whatif_thd.png")


# ----------------------------------------------------------------------
# 11. Frequency response of the whole generator
# ----------------------------------------------------------------------
def fig_frequency():
    order = [("f200", 200), ("f500", 500), ("base_settled", 1000), ("f2k", 2000), ("f5k", 5000)]
    f = [o[1] for o in order]
    pp = [V[n]["measure"]["signal"]["out"]["pp"] for n, _ in order]
    thd = [V[n]["measure"]["signal"]["out"]["thd"] for n, _ in order]
    tp2 = [V[n]["measure"]["signal"]["tp2"]["pp"] for n, _ in order]
    fig, ax = plt.subplots(figsize=(6.0, 3.0))
    ax.loglog(f, pp, "o-", color=ACCENT, label="output at TP5")
    ax.loglog(f, tp2, "s--", color=SLATE, label="triangle at TP2")
    ax.set_xlabel("Frequency of the square-wave source (Hz)")
    ax.set_ylabel("Peak-to-peak voltage (V)")
    ax.set_xticks(f)
    ax.set_xticklabels([str(x) for x in f])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_ylim(0.05, 12)
    ax2 = ax.twinx()
    ax2.semilogx(f, thd, "^:", color=RUST, label="distortion at TP5")
    ax2.set_ylabel("Distortion (%)", color=RUST)
    ax2.tick_params(axis="y", colors=RUST)
    ax2.set_ylim(0, 60)
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    ax2.spines["right"].set_color(RUST)
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="lower left", fontsize=7.5)
    ax.set_xticks(f)
    ax.set_xticklabels([str(x) for x in f])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_title("The generator is designed for one frequency: both stages scale with $1/f$", fontsize=9, pad=10)
    save(fig, "frequency.png")


if __name__ == "__main__":
    fig_chain_levels()
    fig_supply()
    fig_zener()
    fig_integrator()
    fig_triangle_sine()
    fig_filter()
    fig_loadlines()
    fig_q4_clip()
    fig_settling()
    fig_whatif()
    fig_frequency()
