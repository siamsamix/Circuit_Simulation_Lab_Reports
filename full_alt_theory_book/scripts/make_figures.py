#!/usr/bin/env python3
"""Custom teaching figures for the full_alt theory book.

Reads Project/ltspice_data/full_alt.raw and writes PNGs into ../figures.
Run with the project Python:
    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 make_figures.py
"""
from __future__ import annotations

import struct
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RAW = ROOT.parent / "Project" / "ltspice_data" / "full_alt.raw"
FIG = ROOT / "figures"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 9.5,
    "axes.titlesize": 10,
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "axes.linewidth": 0.8,
    "xtick.major.width": 0.7,
    "ytick.major.width": 0.7,
    "xtick.major.size": 3.2,
    "ytick.major.size": 3.2,
    "grid.linewidth": 0.45,
    "grid.alpha": 0.32,
    "lines.linewidth": 1.35,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.06,
})

BLUE = "#1F5FBF"
RED = "#D1342A"
ORANGE = "#E08A00"
PURPLE = "#7B3FB5"
GREEN = "#1E8E3E"
GRAY = "#555555"
GRID = "#CCCCCC"


def read_raw(path: Path):
    blob = path.read_bytes()
    marker = "Binary:\n".encode("utf-16-le")
    start = blob.find(marker)
    header = blob[:start].decode("utf-16-le")
    pos = start + len(marker)
    n_vars = int([l for l in header.splitlines() if l.startswith("No. Variables")][0].split(":")[1])
    n_pts = int([l for l in header.splitlines() if l.startswith("No. Points")][0].split(":")[1])
    names = []
    reading = False
    for line in header.splitlines():
        if line.strip() == "Variables:":
            reading = True
            continue
        if reading:
            p = line.split()
            if len(p) >= 3 and p[0].isdigit():
                names.append(p[1])
    data = np.empty((n_pts, n_vars))
    for i in range(n_pts):
        (t,) = struct.unpack_from("<d", blob, pos)
        pos += 8
        data[i, 0] = t
        data[i, 1:] = struct.unpack_from(f"<{n_vars - 1}f", blob, pos)
        pos += 4 * (n_vars - 1)
    return names, data


def style(ax, grid=True):
    if grid:
        ax.grid(True, which="major")
    ax.set_axisbelow(True)


# ---------------------------------------------------------------------------
# 1. Supply detail: one half-winding, C1 and conduction interval
# ---------------------------------------------------------------------------
def fig_supply_detail(names, data):
    t = data[:, 0] * 1e3
    ch = lambda n: data[:, names.index(n)]
    vsec = ch("V(n008)")
    vc1 = ch("V(n003)")
    d6 = ch("I(D6)") * 1e3

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.6, 4.2), sharex=True,
                                   gridspec_kw={"hspace": 0.18, "height_ratios": [2, 1]})
    idx = np.where(d6 > 1)[0]
    for ax in (ax1, ax2):
        ax.axvspan(t[idx[0]], t[idx[-1]], color=ORANGE, alpha=0.13, lw=0)
    ax1.plot(t, vsec, color=GRAY, lw=1.0, label=r"secondary half-winding $v_{n008}$")
    ax1.plot(t, vc1, color=ORANGE, lw=1.5, label=r"filter capacitor $V_{C1}=V_{n003}$")
    ax1.axhline(vsec.max(), color=GRAY, ls=":", lw=0.8)
    ax1.text(0.15, vsec.max() + 0.25, rf"$V_m = {vsec.max():.2f}$ V", color=GRAY, fontsize=8)
    ihi, ilo = np.argmax(vc1), np.argmin(vc1)
    ax1.plot([t[ihi]], [vc1[ihi]], "o", mfc="white", mec=ORANGE, ms=4)
    ax1.plot([t[ilo]], [vc1[ilo]], "o", mfc="white", mec=ORANGE, ms=4)
    ax1.annotate(rf"$V_{{r(pp)}}={np.ptp(vc1):.3f}$ V", xy=(t[ilo], vc1[ilo]),
                 xytext=(1.0, 15.0), fontsize=8,
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    ax1.text(4.55, 15.05, "diode conducts\n(1.35 ms)", fontsize=7.7, color="#7a4a00")
    ax1.set_ylabel("Voltage (V)")
    ax1.set_ylim(14.8, 17.7)
    ax1.legend(loc="lower right", frameon=False, ncol=1)
    ax1.set_title("One half-winding, capacitor charge and discharge (one 100 Hz ripple period)", loc="left", pad=4)
    style(ax1)

    ax2.plot(t, d6, color=RED, lw=1.1, label=r"$I_{D6}$ (mA)")
    ax2.axhline(0, color="black", lw=0.5)
    ax2.set_ylabel("Diode current (mA)")
    ax2.set_xlabel("Time (ms)")
    ax2.set_xlim(0, 10)
    ax2.legend(loc="upper right", frameon=False)
    style(ax2)
    fig.savefig(FIG / "fig_supply_detail.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 2. RC integrator: exact exponential versus ideal straight ramp
# ---------------------------------------------------------------------------
def fig_integrator_wave():
    Vth = 5.0 * 5200.0 / (510.0 + 5200.0)
    tau = (510.0 * 5200.0 / (510.0 + 5200.0)) * 10e-6
    T = 1e-3
    h = T / 2
    x = np.exp(-h / tau)
    Vp = Vth * (1 - x) / (1 + x)
    t = np.linspace(0, 2 * T, 4000)
    t_in = t * 1e3
    sq = np.where((t % T) < h, 1.0, -1.0) * 5.0
    # piecewise exact periodic solution
    v = np.empty_like(t)
    t0 = 0.0
    v0 = -Vp
    for i, tt in enumerate(t):
        k = int(np.floor(tt / h))
        phase = tt - k * h
        target = Vth if k % 2 == 0 else -Vth
        start = -Vp if k % 2 == 0 else Vp
        v[i] = target - (target - start) * np.exp(-phase / tau)
    # ideal straight line between -Vp and +Vp over each half period
    k = np.floor(t / h).astype(int)
    phase = t - k * h
    v_ideal = np.where(k % 2 == 0, -Vp + 2 * Vp * phase / h, Vp - 2 * Vp * phase / h)
    err_mv = (v - v_ideal) * 1e3

    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(6.6, 5.3), sharex=True,
                                        gridspec_kw={"hspace": 0.16, "height_ratios": [1.0, 1.8, 1.0]})
    ax1.plot(t_in, sq, color=BLUE, lw=1.2)
    ax1.set_ylim(-6.1, 6.1)
    ax1.set_ylabel("Input (V)")
    ax1.set_title(r"Square wave $\to$ RC integrator: $V_{th}=4.55$ V, $R_{th}=464\ \Omega$, $\tau=4.64$ ms",
                  loc="left", pad=4)
    style(ax1)
    ax2.plot(t_in, v_ideal * 1e3, color=GRAY, lw=0.9, ls="--",
             label=r"straight-line (ideal) ramp")
    ax2.plot(t_in, v * 1e3, color=RED, lw=1.5,
             label=r"exact exponential, $v_{TP2}$")
    ax2.set_ylabel("Output (mV)")
    ax2.legend(loc="upper right", frameon=False, ncol=2)
    ax2.annotate(rf"$V_{{pp}}={2*Vp:.3f}$ V", xy=(0.00025, Vp * 1e3),
                 xytext=(0.00048, 175), fontsize=8,
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    style(ax2)
    ax3.plot(t_in, err_mv, color=PURPLE, lw=1.3)
    ax3.axhline(0, color="black", lw=0.5)
    ax3.set_ylabel("Error (mV)")
    ax3.set_xlabel("Time (ms)")
    ax3.set_title(r"Exponential minus straight line: midpoint bow $\approx 6.9$ mV $\approx 1.4\%$ of $V_{pp}$",
                  loc="left", pad=4, fontsize=9)
    style(ax3)
    ax3.set_xlim(0, 2)
    fig.savefig(FIG / "fig_integrator_wave.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 3. Integrator amplitude versus frequency
# ---------------------------------------------------------------------------
def fig_integrator_freq():
    f = np.logspace(1.8, 4.2, 400)
    A = 5.0
    Rint = 510.0
    C = 10e-6
    Vpp = A / (2 * f * Rint * C)
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    ax.loglog(f, Vpp, color=RED, lw=1.6)
    ax.axvline(1000, color=GRAY, ls=":", lw=0.9)
    ax.plot([1000], [0.4902], "o", mfc="white", mec=RED, ms=5.5, zorder=5)
    ax.annotate(r"$f=1$ kHz: $V_{pp}=0.490$ V" "\n" r"($T/2\tau=0.108$, $\delta\approx1.4\%$)",
                xy=(1000, 0.4902), xytext=(1250, 0.85), fontsize=8.3,
                arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel(r"Triangle $V_{pp}$ (V)")
    ax.set_title(r"Ideal integrator output is proportional to $1/f$: $V_{pp}=A/(2fR_{int}C)$", loc="left", pad=4)
    ax.grid(True, which="both", alpha=0.25)
    fig.savefig(FIG / "fig_integrator_freq.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 4. RC low-pass filter Bode plot
# ---------------------------------------------------------------------------
def fig_bode_rc():
    R1 = 2e3
    C3 = 470e-9
    fc = 1 / (2 * np.pi * R1 * C3)
    f = np.logspace(1, 5, 800)
    H = 1 / (1 + 1j * f / fc)
    mag_db = 20 * np.log10(np.abs(H))
    phase = np.degrees(np.angle(H))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.5, 4.8), sharex=True,
                                   gridspec_kw={"hspace": 0.12})
    ax1.semilogx(f, mag_db, color=PURPLE, lw=1.6)
    ax1.axvline(fc, color=GRAY, ls=":", lw=0.9)
    ax1.axhline(-3.01, color=GRAY, ls=":", lw=0.9)
    ax1.plot([fc], [-3.0103], "o", mfc="white", mec=PURPLE, ms=5)
    ax1.annotate(rf"$f_c={fc:.1f}$ Hz, $-3$ dB", xy=(fc, -3.01), xytext=(260, -0.2),
                 fontsize=8.2, arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    # harmonics
    for n, col in zip([1, 3, 5, 7, 9], [RED, ORANGE, GREEN, BLUE, GRAY]):
        ff = n * 1000.0
        h = 1 / (1 + 1j * ff / fc)
        ax1.plot([ff], [20 * np.log10(abs(h))], "o", mfc="white", mec=col, ms=4.5, zorder=5)
        ax2.plot([ff], [np.degrees(np.angle(h))], "o", mfc="white", mec=col, ms=4.5, zorder=5)
        if n == 1:
            ax1.annotate(f"$f_0$: {20*np.log10(abs(h)):.1f} dB, {np.degrees(np.angle(h)):.1f} deg",
                         xy=(ff, 20 * np.log10(abs(h))), xytext=(ff * 1.35, 20 * np.log10(abs(h)) + 3.0),
                         fontsize=7.8, color=col, arrowprops=dict(arrowstyle="->", lw=0.6, color=col))
    ax1.set_ylabel("Magnitude (dB)")
    ax1.set_ylim(-48, 3)
    ax1.set_title(r"First-order RC low-pass filter: $R_1=2$ k$\Omega$, $C_3=470$ nF, $f_c=169.3$ Hz",
                  loc="left", pad=4)
    style(ax1)
    ax2.semilogx(f, phase, color=PURPLE, lw=1.6)
    ax2.axvline(fc, color=GRAY, ls=":", lw=0.9)
    ax2.axhline(-45, color=GRAY, ls=":", lw=0.9)
    ax2.set_ylim(-95, 5)
    ax2.set_ylabel(r"Phase $\varphi$ (deg)")
    ax2.set_xlabel("Frequency (Hz)")
    ax2.set_xlim(10, 1e5)
    style(ax2)
    fig.savefig(FIG / "fig_bode_rc.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 5. Triangle-to-sine: Fourier synthesis with and without the RC filter
# ---------------------------------------------------------------------------
def fig_triangle_sine():
    R1, C3 = 2e3, 470e-9
    wRC = 2 * np.pi * 1000 * R1 * C3
    T = 1e-3
    t = np.linspace(0, T, 2000, endpoint=False)
    w = 2 * np.pi / T
    N = 61
    tri = np.zeros_like(t)
    filt = np.zeros_like(t)
    for k in range(N):
        n = 2 * k + 1
        sign = (-1) ** k
        tri += sign * (1 / n ** 2) * np.sin(n * w * t)
        H = 1 / (1 + 1j * n * wRC)
        filt += sign * (1 / n ** 2) * np.real(H * np.exp(1j * n * w * t)) * 0 + sign * (1 / n ** 2) * np.abs(H) * np.sin(n * w * t + np.angle(H))
    # align both to their fundamental amplitude so the eye compares shape, not size
    H1 = 1 / (1 + 1j * wRC)
    tri_n = tri
    filt_n = filt / abs(H1)

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.5, 4.9), gridspec_kw={"hspace": 0.36, "height_ratios": [1.5, 1]})
    ax1.plot(t * 1e3, tri_n, color=ORANGE, lw=1.5, label="ideal triangle, fundamental normalised")
    ax1.plot(t * 1e3, filt_n, color=PURPLE, lw=1.7, label="after RC filter, fundamental normalised")
    ax1.plot(t * 1e3, np.sin(w * t + np.angle(H1)), color=GRAY, lw=0.9, ls="--", label="pure sine reference")
    ax1.set_xlabel("Time (ms)")
    ax1.set_ylabel("Normalised amplitude")
    ax1.set_xlim(0, 1)
    ax1.legend(loc="upper right", frameon=False, fontsize=7.8, ncol=1)
    ax1.set_title("Filtering the triangle: the $1/n^2$ series becomes $1/n^3$", loc="left", pad=4)
    style(ax1)

    n = np.arange(1, 10, 2)
    ideal = 1 / n ** 2 * 100
    filtered = ideal * np.abs(1 / (1 + 1j * n * wRC)) / abs(1 / (1 + 1j * wRC))
    x = np.arange(len(n))
    ax2.bar(x - 0.19, ideal, width=0.36, color=ORANGE, label="triangle harmonics (%)", edgecolor="#333", lw=0.4)
    ax2.bar(x + 0.19, filtered, width=0.36, color=PURPLE, label="after RC filter (%)", edgecolor="#333", lw=0.4)
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{v}th" for v in n])
    ax2.set_ylabel("Harmonic (% of fundamental)")
    ax2.set_yscale("log")
    ax2.set_ylim(0.05, 45)
    ax2.legend(loc="upper right", frameon=False, fontsize=7.8)
    style(ax2)
    for i, (a, b) in enumerate(zip(ideal, filtered)):
        if i > 0:
            ax2.text(i - 0.19, a * 1.08, f"{a:.2f}", ha="center", fontsize=6.8)
            ax2.text(i + 0.19, b * 1.08, f"{b:.2f}", ha="center", fontsize=6.8)
    fig.savefig(FIG / "fig_triangle_sine.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 6. Q4 headroom and cutoff compression (from raw data)
# ---------------------------------------------------------------------------
def fig_q4_headroom(names, data):
    t = data[:, 0] * 1e3
    win = (t >= 0) & (t <= 4.0)
    ch = lambda n: data[:, names.index(n)]
    t4 = t[win]
    vc4 = ch("V(n012)")[win]
    ic4 = ch("Ic(Q4)")[win] * 1e3
    rail = ch("V(+12vrail)")[win].mean()
    mean_c = vc4.mean()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.6, 4.5), sharex=True,
                                   gridspec_kw={"hspace": 0.14})
    ax1.plot(t4, vc4, color=BLUE, lw=1.4)
    ax1.axhline(rail, color=RED, ls="--", lw=1.0, label=rf"rail $\approx{rail:.2f}$ V")
    ax1.axhline(mean_c, color=GRAY, ls=":", lw=0.9, label=rf"mean $V_{{C4}}\approx{mean_c:.2f}$ V")
    ihi, ilo = np.argmax(vc4), np.argmin(vc4)
    ax1.plot([t4[ihi]], [vc4[ihi]], "o", mfc="white", mec=BLUE, ms=4)
    ax1.plot([t4[ilo]], [vc4[ilo]], "o", mfc="white", mec=BLUE, ms=4)
    ax1.annotate(rf"top {vc4[ihi]:.2f} V (compressed)", xy=(t4[ihi], vc4[ihi]),
                 xytext=(1.15, 11.25), fontsize=7.8,
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    ax1.annotate(rf"bottom {vc4[ilo]:.2f} V", xy=(t4[ilo], vc4[ilo]),
                 xytext=(1.8, 7.35), fontsize=7.8,
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    ax1.set_ylabel(r"$V_{C4}$ (V)")
    ax1.set_ylim(7.2, 12.9)
    ax1.legend(loc="lower right", frameon=False, fontsize=7.8)
    ax1.set_title(r"$Q_4$ near-cutoff compression: collector rests only $2.24$ V below the rail",
                  loc="left", pad=4)
    style(ax1)

    ax2.plot(t4, ic4, color=ORANGE, lw=1.4)
    ax2.axhline(0, color="black", lw=0.5)
    imin, imax = np.argmin(ic4), np.argmax(ic4)
    ax2.plot([t4[imin]], [ic4[imin]], "o", mfc="white", mec=ORANGE, ms=4)
    ax2.annotate(rf"$I_C$ falls to {ic4[imin]:.2f} mA", xy=(t4[imin], ic4[imin]),
                 xytext=(1.35, 0.7), fontsize=7.8,
                 arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    ax2.set_ylabel(r"$I_C(Q_4)$ (mA)")
    ax2.set_xlabel("Time (ms)")
    ax2.set_xlim(0, 4)
    style(ax2)
    fig.savefig(FIG / "fig_q4_headroom.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 7. BJT transfer characteristic from the transient data (Q1 and Q4)
# ---------------------------------------------------------------------------
def fig_bjt_transfer(names, data):
    t = data[:, 0] * 1e3
    win = (t >= 0) & (t <= 4.0)
    ch = lambda n: data[:, names.index(n)]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.0), sharey=True)
    specs = [
        ("Q1", ch("V(n006)")[win] - ch("V(n009)")[win], ch("Ic(Q1)")[win] * 1e3, BLUE, 1.45),
        ("Q4", ch("V(n015)")[win] - ch("V(n016)")[win], ch("Ic(Q4)")[win] * 1e3, ORANGE, 1.8),
    ]
    for ax, (name, vbe, ic, col, _) in zip(axes, specs):
        ax.plot(vbe, ic, color=col, lw=1.3)
        ax.set_xlabel(r"$v_{BE}$ (V)")
        ax.set_title(f"{name}: $i_C$ vs $v_{{BE}}$ from the transient run", loc="left", pad=4, fontsize=9.2)
        ax.axhline(ic.mean(), color=GRAY, ls=":", lw=0.7)
        style(ax)
    axes[0].set_ylabel(r"$i_C$ (mA)")
    axes[0].set_ylim(0, 5.2)
    axes[0].set_xlim(0.58, 0.72)
    axes[1].set_xlim(0.58, 0.72)
    fig.savefig(FIG / "fig_bjt_transfer.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 8. Zener operating point: characteristic and source line
# ---------------------------------------------------------------------------
def fig_zener_op():
    VT = 25.85e-3
    BV = 12.0
    NBV = 5.0
    RS_model = 0.5
    iz = np.linspace(0.5e-3, 40e-3, 500)
    vz = BV + NBV * VT * np.log(iz / 1e-3) + RS_model * iz
    RS = 120.0
    Vin = 16.012
    i_avail = (Vin - vz) / RS
    IL = 11.79e-3
    # solve i_avail = iz + IL
    k = np.argmin(np.abs(i_avail - (iz + IL)))
    fig, ax = plt.subplots(figsize=(6.3, 3.6))
    ax.plot(vz, (iz + IL) * 1e3, color=BLUE, lw=1.7,
            label=r"total current drawn $I_Z+I_L$ (Zener + 11.8 mA load)")
    ax.plot(vz, i_avail * 1e3, color=RED, lw=1.3, ls="--",
            label=r"available current $(V_{C1}-V)/R_S$")
    ax.plot([vz[k]], [(iz[k] + IL) * 1e3], "o", mfc="white", mec=BLUE, ms=6, zorder=5)
    ax.annotate(rf"Q: $V_Z={vz[k]:.3f}$ V" "\n" rf"$I_Z={iz[k]*1e3:.1f}$ mA, $I_L=11.8$ mA",
                xy=(vz[k], (iz[k] + IL) * 1e3), xytext=(12.03, 37), fontsize=8.2,
                arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    ax.set_xlabel("Rail voltage (V)")
    ax.set_ylabel("Current (mA)")
    ax.set_xlim(11.98, 12.9)
    ax.set_ylim(0, 42)
    ax.legend(loc="upper right", frameon=False, fontsize=7.6)
    ax.set_title(r"Zener operating point: available current equals Zener plus load current",
                 loc="left", pad=4, fontsize=9.2)
    style(ax)
    fig.savefig(FIG / "fig_zener_op.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 9. Distortion summary
# ---------------------------------------------------------------------------
def fig_distortion_summary():
    labels = ["TP2\n(ideal triangle)", "TP3\ntriangle", "TP4\nafter RC filter", "TP5\noutput"]
    thd = [12.04, 11.54, 3.69, 6.70]
    h2 = [0.01, 1.18, 0.49, 4.27]
    h3 = [11.11, 10.62, 3.56, 5.02]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.6, 3.1), gridspec_kw={"wspace": 0.35})
    bars = ax1.bar(range(4), thd, color=[ORANGE, ORANGE, PURPLE, GREEN], edgecolor="#333", lw=0.5, width=0.62)
    for b, v in zip(bars, thd):
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.3, f"{v:.2f}", ha="center", fontsize=8)
    ax1.set_xticks(range(4)); ax1.set_xticklabels(labels, fontsize=7.4)
    ax1.set_ylabel("THD, 2nd to 9th (%)")
    ax1.set_ylim(0, 14)
    ax1.set_title("Total distortion along the chain", loc="left", pad=4, fontsize=9.2)
    style(ax1)
    x = np.arange(3)
    ax2.bar(x - 0.22, [1.18, 0.49, 4.27], width=0.44, color=RED, label="2nd", edgecolor="#333", lw=0.4)
    ax2.bar(x + 0.22, [10.62, 3.56, 5.02], width=0.44, color=BLUE, label="3rd", edgecolor="#333", lw=0.4)
    ax2.set_xticks(x); ax2.set_xticklabels(["TP3", "TP4", "TP5"])
    ax2.set_ylabel("Harmonic (%)")
    ax2.legend(frameon=False, fontsize=7.6)
    ax2.set_title("Who adds which harmonic", loc="left", pad=4, fontsize=9.2)
    style(ax2)
    fig.savefig(FIG / "fig_distortion_summary.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 10. High-pass coupling/bypass responses
# ---------------------------------------------------------------------------
def fig_highpass():
    fc_list = [
        (10.4, r"$C_E$ bypass (10.4 Hz)", RED),
        (7.5, r"$C_{sh}$ coupling (~7.5 Hz)", ORANGE),
        (2.8, r"$C_4$ coupling (2.8 Hz)", PURPLE),
        (1.6, r"$C_7$, $C_{sh1}$ (1.6 Hz)", BLUE),
    ]
    f = np.logspace(-1, 4, 800)
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    for fc, lab, col in fc_list:
        H = (f / fc) / np.sqrt(1 + (f / fc) ** 2)
        ax.semilogx(f, 20 * np.log10(H), color=col, lw=1.4, label=lab)
    ax.axvline(1000, color=GRAY, ls=":", lw=0.9)
    ax.text(1100, -13, "1 kHz signal band", color=GRAY, fontsize=8)
    ax.set_xlim(0.1, 1e4); ax.set_ylim(-30, 1)
    ax.set_xlabel("Frequency (Hz)")
    ax.set_ylabel("Gain (dB)")
    ax.set_title("Coupling and bypass capacitors behave as high-pass filters; all are far below 1 kHz",
                 loc="left", pad=4, fontsize=9.2)
    ax.legend(loc="lower right", frameon=False, fontsize=7.6)
    style(ax)
    fig.savefig(FIG / "fig_highpass.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 11. Stage amplitude levels, theory vs simulation
# ---------------------------------------------------------------------------
def fig_stage_levels():
    stages = ["TP1", "TP2", "TP3", "TP4", "TP5"]
    theory = [10.00, 0.490, 6.11, 0.827, 4.50]
    sim = [10.000, 0.4898, 6.009, 0.799, 4.087]
    x = np.arange(len(stages))
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    ax.bar(x - 0.19, theory, width=0.38, color=BLUE, edgecolor="#333", lw=0.4, label="theoretical")
    ax.bar(x + 0.19, sim, width=0.38, color=GREEN, edgecolor="#333", lw=0.4, label="simulated")
    ax.set_yscale("log")
    ax.set_ylim(0.3, 20)
    ax.set_xticks(x); ax.set_xticklabels(stages)
    ax.set_ylabel("Peak-to-peak amplitude (V, log)")
    ax.set_title("Signal amplitude budget along the chain (theory vs simulation)", loc="left", pad=4, fontsize=9.4)
    ax.legend(frameon=False, fontsize=8)
    for i, (t, s) in enumerate(zip(theory, sim)):
        ax.text(i - 0.19, t * 1.07, f"{t:.3g}", ha="center", fontsize=7.2)
        ax.text(i + 0.19, s * 1.07, f"{s:.3g}", ha="center", fontsize=7.2)
    style(ax)
    fig.savefig(FIG / "fig_stage_levels.png")
    plt.close(fig)


# ---------------------------------------------------------------------------
# 12. Q4 collector-emitter trajectory in the IC-VCE plane
# ---------------------------------------------------------------------------
def fig_q4_trajectory(names, data):
    t = data[:, 0] * 1e3
    win = (t >= 0) & (t <= 4.0)
    ch = lambda n: data[:, names.index(n)]
    vce = ch("V(n012)")[win] - ch("V(n016)")[win]
    ic = ch("Ic(Q4)")[win] * 1e3
    fig, ax = plt.subplots(figsize=(6.2, 3.6))
    ax.plot(vce, ic, color=ORANGE, lw=1.2, alpha=0.95)
    ax.plot([vce.mean()], [ic.mean()], "o", mfc="white", mec=ORANGE, ms=6)
    ax.annotate(rf"Q point ({vce.mean():.2f} V, {ic.mean():.2f} mA)",
                xy=(vce.mean(), ic.mean()), xytext=(4.0, 3.7), fontsize=8,
                arrowprops=dict(arrowstyle="->", lw=0.7, color=GRAY))
    ax.axhline(0, color="black", lw=0.5)
    ax.set_xlabel(r"$v_{CE}(Q_4)$ (V)")
    ax.set_ylabel(r"$i_C(Q_4)$ (mA)")
    ax.set_xlim(0, 12.6); ax.set_ylim(-0.3, 5.2)
    ax.set_title(r"$Q_4$ large-signal trajectory: the top of the excursion bends toward cutoff",
                 loc="left", pad=4, fontsize=9.3)
    style(ax)
    fig.savefig(FIG / "fig_q4_trajectory.png")
    plt.close(fig)


def main():
    FIG.mkdir(exist_ok=True)
    names, data = read_raw(RAW)
    fig_supply_detail(names, data)
    fig_integrator_wave()
    fig_integrator_freq()
    fig_bode_rc()
    fig_triangle_sine()
    fig_q4_headroom(names, data)
    fig_bjt_transfer(names, data)
    fig_zener_op()
    fig_distortion_summary()
    fig_highpass()
    fig_stage_levels()
    fig_q4_trajectory(names, data)
    print("figures written to", FIG)


if __name__ == "__main__":
    main()
