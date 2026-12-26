#!/usr/bin/env python3
r"""Generate the report figures of the 555-timer alternative of the
Multi-Waveform Analog Signal Generator project directly from the LTspice
data in ../ltspice_data/4_alt_555.raw.

Run with the project's Python:

    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 make_graphs_alt_555.py

Outputs (same folder):
    supply_waveforms_alt_555.png       C1, the regulated rail and the regulator currents
    test_point_waveforms_alt_555.png   TP1-TP5 of the complete circuit
    oscillator_waveforms_alt_555.png   the 555 timing capacitor and the 555 output
    output_spectrum_alt_555.png        harmonics at TP3 (amplified triangle) and TP5 (output)

All four figures come from the single LTspice run 4_alt_555.raw
(.tran 0 500m 480m 10u uic, saved 480-500 ms, 3407 points).  The 555 timer
sets the frequency at 716.3 Hz, so every signal average is taken over a whole
number of 716.3 Hz periods; the supply averages use the whole saved 20 ms
(two 100 Hz ripple periods).

Every value printed by this script is also drawn on the figure it belongs to,
with a marker at the sample the value was read from.  The EXPECTED block below
holds the numbers typed into the report tables; the script asserts them, so a
figure and the report cannot drift apart.
"""

from __future__ import annotations

import struct
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FormatStrFormatter

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "ltspice_data"

# --------------------------------------------------------------------------
# House style: Times New Roman to match the report, thin frames, light grid
# --------------------------------------------------------------------------
plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 9,
    "axes.titlesize": 9,
    "axes.labelsize": 9,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.linewidth": 0.7,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0.6,
    "xtick.major.size": 3,
    "ytick.major.size": 3,
    "grid.linewidth": 0.4,
    "grid.alpha": 0.35,
    "lines.linewidth": 1.2,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.05,
})

# colour per test point, kept in step with the report's ctp definitions
C_TP1 = "#1F5FBF"
C_TP2 = "#D1342A"
C_TP3 = "#E08A00"
C_TP4 = "#7B3FB5"
C_TP5 = "#1E8E3E"
C_AUX = "#555555"

# --------------------------------------------------------------------------
# Values printed in the report (asserted below)
# --------------------------------------------------------------------------
EXPECTED = {
    # supply, whole saved 20 ms (two 100 Hz ripple periods)
    "c1_mean": 15.984, "c1_pp": 0.619,
    "rail_mean": 12.013, "rail_pp": 0.0165,
    "irs_mean": 33.09, "iz_mean": 7.19, "pz": 86.4,
    # signal chain, four whole 716.37 Hz periods (the plotted window)
    "tp1_pp": 11.8856, "tp1_mean": 6.046,
    "tp2_pp": 0.8110, "tp2_mean": 6.046,
    "tp3_pp": 8.8900, "tp3_mean": 6.014,
    "tp4_pp": 4.6195, "tp4_mean": 6.019,
    "tp5_pp": 4.5877, "tp5_mean": -0.005,
    # 555 astable
    "freq": 716.37, "period_ms": 1.3959,
    "t_high_ms": 0.7027, "t_low_ms": 0.6932, "duty": 50.34,
    "v_th_low": 4.004, "v_th_high": 8.012,
    "tp1_high": 11.951, "tp1_low": 0.066,
    # harmonics in %, 2nd to 9th (12-period FFT)
    "h_tp3": (4.56, 8.61, 1.82, 2.58, 0.85, 1.17, 0.41, 0.63),
    "h_tp5": (3.58, 6.71, 0.17, 2.51, 0.50, 0.89, 0.23, 0.19),
}


# --------------------------------------------------------------------------
# LTspice raw reader
# --------------------------------------------------------------------------
def read_ltspice_raw(path: Path) -> tuple[list[str], np.ndarray]:
    """Read an LTspice 26 transient .raw file ("real forward").

    Header text is UTF-16LE and ends at the ASCII marker "Binary:"; every
    recorded point is a little-endian float64 time followed by float32 values.
    """
    blob = path.read_bytes()
    marker = "Binary:\n".encode("utf-16-le")
    start = blob.find(marker)
    if start < 0:
        raise ValueError(f"{path.name}: no binary section")
    header = blob[:start].decode("utf-16-le")
    pos = start + len(marker)

    def field(name: str) -> str:
        for line in header.splitlines():
            if line.startswith(name):
                return line.split(":", 1)[1].strip()
        raise ValueError(f"{path.name}: missing {name}")

    n_vars = int(field("No. Variables"))
    n_pts = int(field("No. Points"))

    names: list[str] = []
    reading = False
    for line in header.splitlines():
        if line.strip() == "Variables:":
            reading = True
            continue
        if reading:
            parts = line.split()
            if len(parts) >= 3 and parts[0].isdigit():
                names.append(parts[1])

    data = np.empty((n_pts, n_vars))
    for i in range(n_pts):
        (t,) = struct.unpack_from("<d", blob, pos)
        pos += 8
        data[i, 0] = t
        data[i, 1:] = struct.unpack_from(f"<{n_vars - 1}f", blob, pos)
        pos += 4 * (n_vars - 1)
    return names, data


# --------------------------------------------------------------------------
# Marking helpers
# --------------------------------------------------------------------------
def mark_extrema(ax, t, y, colour, label, x_frac=0.045):
    """Mark the maximum and minimum of a trace and label their difference."""
    i_hi, i_lo = int(np.argmax(y)), int(np.argmin(y))
    for i in (i_hi, i_lo):
        ax.plot([t[i]], [y[i]], marker="o", ms=3.4, mfc="white", mec=colour,
                mew=0.9, zorder=6, clip_on=False)
    ax.annotate(
        "", xy=(x_frac, y[i_hi]), xytext=(x_frac, y[i_lo]),
        xycoords=("axes fraction", "data"), textcoords=("axes fraction", "data"),
        arrowprops=dict(arrowstyle="<->", lw=0.8, color="#333333",
                        shrinkA=1.5, shrinkB=1.5),
    )
    ax.text(x_frac + 0.022, 0.5 * (y[i_hi] + y[i_lo]), label,
            transform=ax.get_yaxis_transform(), va="center", ha="left",
            fontsize=7.6, bbox=dict(facecolor="white", edgecolor="none", pad=1.4))
    return y[i_hi], y[i_lo]


def mark_mean(ax, mean, label):
    """Dotted level line, with the value written in the right-hand margin."""
    ax.axhline(mean, color="#555555", lw=0.7, ls=(0, (2.4, 1.8)), zorder=2)
    ax.text(1.006, mean, label, transform=ax.get_yaxis_transform(),
            ha="left", va="center", fontsize=7.4, clip_on=False)


def check(name, value, tol):
    ref = EXPECTED[name]
    if abs(value - ref) > tol:
        raise AssertionError(f"{name}: figure has {value:.4f}, report says {ref}")
    return value


def rising_crossings(x: np.ndarray, y: np.ndarray, level: float) -> np.ndarray:
    s = y - level
    idx = np.where((s[:-1] < 0) & (s[1:] >= 0))[0]
    return np.array([x[i] - s[i] * (x[i + 1] - x[i]) / (s[i + 1] - s[i])
                     for i in idx])


def falling_crossings(x: np.ndarray, y: np.ndarray, level: float) -> np.ndarray:
    s = y - level
    idx = np.where((s[:-1] >= 0) & (s[1:] < 0))[0]
    return np.array([x[i] - s[i] * (x[i + 1] - x[i]) / (s[i + 1] - s[i])
                     for i in idx])


# --------------------------------------------------------------------------
# Shared setup: read the run, estimate frequency and the four-period window
# --------------------------------------------------------------------------
def load_run():
    names, raw = read_ltspice_raw(DATA / "4_alt_555.raw")

    def ch(name: str) -> np.ndarray:
        return raw[:, names.index(name)]

    t_all = ch("time")
    # dense uniform grid for period / harmonic analysis and the plotted slices
    tu = np.linspace(t_all[0], t_all[-1], 160_000, endpoint=False)

    def U(name: str) -> np.ndarray:
        return np.interp(tu, t_all, ch(name))

    v5 = U("V(tp5)")
    cr = rising_crossings(tu, v5, v5.mean())
    periods = np.diff(cr)
    T = periods.mean()
    f = 1.0 / T
    check("freq", f, 0.5)
    return names, raw, t_all, ch, tu, U, cr, T, f


# --------------------------------------------------------------------------
# Figure 1: supply - C1, the rail and the regulator currents (full 20 ms)
# --------------------------------------------------------------------------
def supply_figure():
    names, raw, t_all, ch, tu, U, cr, T, f = load_run()

    t = ch("time")
    v_c1 = ch("V(n003)")            # top of C1
    v_rail = ch("V(q3_collector)")  # the regulated +12 V rail node
    i_rs = -ch("I(RS1)") * 1e3      # into the rail, mA, positive
    i_z = -ch("I(Dz1)") * 1e3       # Zener branch, mA, positive

    # whole saved record is 20 ms = two full 100 Hz ripple periods
    def um(name: str) -> np.ndarray:
        return U(name)

    pp_c1 = check("c1_pp", v_c1.max() - v_c1.min(), 0.002)
    pp_rail = check("rail_pp", v_rail.max() - v_rail.min(), 0.0005)
    c1_mean = check("c1_mean", um("V(n003)").mean(), 0.003)
    rail_mean = check("rail_mean", um("V(q3_collector)").mean(), 0.003)
    irs_mean = check("irs_mean", um("I(RS1)").mean() * -1e3, 0.05)
    iz_mean = check("iz_mean", um("I(Dz1)").mean() * -1e3, 0.05)
    pz = check("pz", np.mean(um("V(q3_collector)") * (-um("I(Dz1)") * 1e3)), 0.5)

    ts = t * 1e3
    fig, (ax1, ax2, ax3) = plt.subplots(
        3, 1, figsize=(6.3, 5.4), sharex=True,
        gridspec_kw={"height_ratios": [1.0, 0.9, 0.9], "hspace": 0.46},
    )

    ax1.plot(ts, v_c1, color=C_TP1, lw=1.1)
    ax1.set_ylabel("Voltage (V)")
    ax1.set_ylim(v_c1.min() - 0.03, v_c1.max() + 0.05)
    ax1.grid(True, which="major")
    ax1.set_title(r"(a) voltage across the filter capacitor $C_1$", loc="left", pad=4)
    mark_extrema(ax1, ts, v_c1, C_TP1, rf"$\Delta V = {pp_c1:.3f}$ V$_{{pp}}$", 0.045)
    mark_mean(ax1, c1_mean, rf"mean {c1_mean:.2f} V")

    ax2.plot(ts, v_rail, color=C_TP5, lw=1.0)
    ax2.set_ylabel("Voltage (V)")
    ax2.set_ylim(v_rail.min() - 0.003, v_rail.max() + 0.004)
    lo = np.floor(v_rail.min() * 1000) / 1000
    hi = np.ceil(v_rail.max() * 1000) / 1000
    ax2.yaxis.set_major_locator(FixedLocator(np.arange(lo, hi + 1e-9, 0.005)))
    ax2.yaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    ax2.grid(True, which="major")
    ax2.set_title(r"(b) regulated $+12$ V rail", loc="left", pad=4)
    mark_extrema(ax2, ts, v_rail, C_TP5,
                 rf"$\Delta V = {pp_rail * 1e3:.1f}$ mV$_{{pp}}$", 0.045)
    mark_mean(ax2, rail_mean, rf"mean {rail_mean:.3f} V")

    ax3.plot(ts, i_rs, color=C_TP2, lw=0.9, label=r"$I_{R_S}$")
    ax3.plot(ts, i_z, color=C_AUX, lw=0.9, label=r"$I_Z$")
    ax3.set_ylabel("Current (mA)")
    ax3.set_xlabel("Time (ms)")
    ax3.set_xlim(0, 20)
    ax3.set_xticks(np.arange(0, 20.01, 2))
    ax3.set_ylim(0, max(i_rs.max(), i_z.max()) + 5.0)
    ax3.grid(True, which="major")
    ax3.legend(loc="center right", ncol=2, frameon=False)
    ax3.set_title(r"(c) series-resistor and Zener currents", loc="left", pad=4)
    mark_mean(ax3, irs_mean, rf"mean {irs_mean:.1f} mA")
    mark_mean(ax3, iz_mean, rf"mean {iz_mean:.1f} mA")
    ax3.text(1.006, 26.5, rf"$P_Z={pz:.0f}$ mW", transform=ax3.get_yaxis_transform(),
             ha="left", va="center", fontsize=7.4, clip_on=False)

    fig.savefig(HERE / "supply_waveforms_alt_555.png")
    plt.close(fig)
    print(f"supply: C1 {c1_mean:.3f} V, {pp_c1:.3f} Vpp; rail {rail_mean:.3f} V, "
          f"{pp_rail*1e3:.2f} mVpp; IRS {irs_mean:.2f} mA, IZ {iz_mean:.2f} mA, "
          f"PZ {pz:.1f} mW")


# --------------------------------------------------------------------------
# Figure 2: TP1-TP5 of the complete circuit (four periods)
# --------------------------------------------------------------------------
def test_point_figure():
    names, raw, t_all, ch, tu, U, cr, T, f = load_run()
    t0, t1 = cr[0], cr[4]
    span = t1 - t0
    n_samples = 8000
    tu_w = np.linspace(t0, t1, n_samples, endpoint=False)
    rel = (tu_w - t0) * 1e3
    check("period_ms", span * 1e3 / 4, 0.001)

    channels = [
        ("V(tp1)", "TP1: 555 square-wave output", C_TP1, (-0.6, 12.6),
         "tp1_pp", "tp1_mean"),
        ("V(tp2)", "TP2: triangle after the RC integrator", C_TP2,
         (5.55, 6.55), "tp2_pp", "tp2_mean"),
        ("V(q2_emitter)", r"TP3: amplified triangle after $Q_1$, $Q_2$", C_TP3,
         (0.6, 10.8), "tp3_pp", "tp3_mean"),
        ("V(tp4)", "TP4: shaped wave after the diode shaper", C_TP4,
         (3.2, 8.6), "tp4_pp", "tp4_mean"),
        ("V(tp5)", "TP5: output sine (ac coupled)", C_TP5,
         (-2.8, 2.5), "tp5_pp", "tp5_mean"),
    ]

    fig, axes = plt.subplots(
        5, 1, figsize=(6.3, 7.0), sharex=True,
        gridspec_kw={"hspace": 0.46},
    )
    for ax, (col, title, colour, ylim, key_pp, key_mean) in zip(axes, channels):
        y = np.interp(tu_w, tu, U(col))
        ax.plot(rel, y, color=colour, lw=1.1)
        ax.set_ylim(*ylim)
        ax.set_ylabel("Voltage (V)")
        ax.grid(True, which="major")
        ax.set_title(title, loc="left", pad=3)
        ax.tick_params(axis="y", labelsize=7.5)

        pp = check(key_pp, y.max() - y.min(), 0.002)
        mark_extrema(ax, rel, y, colour, rf"$V_{{pp}} = {pp:.3f}$ V" if pp < 10
                     else rf"$V_{{pp}} = {pp:.3f}$ V", 0.045)
        mean = check(key_mean, y.mean(), 0.002)
        mark_mean(ax, mean, rf"mean {mean:.3f} V")

    axes[-1].set_xlim(0, span * 1e3)
    axes[-1].set_xticks(np.arange(0, 5.51, 0.5))
    axes[-1].set_xlabel("Time (ms)")

    fig.savefig(HERE / "test_point_waveforms_alt_555.png")
    plt.close(fig)
    print("test points: 4 periods written")


# --------------------------------------------------------------------------
# Figure 3: the 555 astable - timing capacitor and output
# --------------------------------------------------------------------------
def oscillator_figure():
    names, raw, t_all, ch, tu, U, cr, T, f = load_run()
    t0, t1 = cr[0], cr[4]
    span = t1 - t0
    tu_w = np.linspace(t0, t1, 8000, endpoint=False)
    rel = (tu_w - t0) * 1e3
    v6 = np.interp(tu_w, tu, U("V(n006)"))
    tp1 = np.interp(tu_w, tu, U("V(tp1)"))
    rail = U("V(q3_collector)").mean()
    vth_lo, vth_hi = rail / 3, 2 * rail / 3

    # measured values
    f_m = f
    T_ms = T * 1e3
    check("freq", f_m, 0.5)
    check("period_ms", T_ms, 0.001)
    v_lo, v_hi = v6.min(), v6.max()
    check("v_th_low", v_lo, 0.002)
    check("v_th_high", v_hi, 0.002)

    mid = 0.5 * (tp1.max() + tp1.min())
    rc = rising_crossings(tu_w, tp1, mid)
    fc = falling_crossings(tu_w, tp1, mid)
    high_times = []
    for a in rc:
        nxt = fc[fc > a]
        if len(nxt):
            high_times.append(nxt[0] - a)
    high_times = np.array(high_times)
    t_high = high_times.mean() * 1e3
    t_low = T_ms - t_high
    duty = t_high / T_ms * 100
    check("t_high_ms", t_high, 0.002)
    check("t_low_ms", t_low, 0.002)
    check("duty", duty, 0.1)
    check("tp1_high", tp1.max(), 0.002)
    check("tp1_low", tp1.min(), 0.002)

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(6.3, 4.1), sharex=True, gridspec_kw={"hspace": 0.38},
    )

    ax1.plot(rel, v6, color=C_TP1, lw=1.1)
    ax1.axhline(v_lo, color="#555555", lw=0.7, ls=(0, (2.4, 1.8)), zorder=2)
    ax1.axhline(v_hi, color="#555555", lw=0.7, ls=(0, (2.4, 1.8)), zorder=2)
    ax1.text(1.006, v_lo, rf"{v_lo:.3f} V", transform=ax1.get_yaxis_transform(),
             ha="left", va="center", fontsize=7.4, clip_on=False)
    ax1.text(1.006, v_hi, rf"{v_hi:.3f} V", transform=ax1.get_yaxis_transform(),
             ha="left", va="center", fontsize=7.4, clip_on=False)
    ax1.set_ylabel("Voltage (V)")
    ax1.set_ylim(3.2, 9.0)
    ax1.grid(True, which="major")
    ax1.set_title(r"(a) timing capacitor voltage $V(\mathrm{n006})$", loc="left", pad=4)
    # mark one period between consecutive 6 V rising crossings
    cz = rising_crossings(tu_w, v6, v6.mean())
    if len(cz) >= 2:
        a, b = cz[0] - t0, cz[1] - t0
        ax1.plot([a * 1e3, b * 1e3], [v6.mean(), v6.mean()], "o", ms=3.2,
                 mfc="white", mec=C_TP1, mew=0.9, zorder=6)
        ax1.annotate("", xy=(a * 1e3, 3.55), xytext=(b * 1e3, 3.55),
                     arrowprops=dict(arrowstyle="<->", lw=0.8, color="#333333"))
        ax1.text(0.5 * (a + b) * 1e3, 3.68,
                 rf"$T={T_ms:.4f}$ ms, $f={f_m:.1f}$ Hz",
                 ha="center", va="bottom", fontsize=7.4,
                 bbox=dict(facecolor="white", edgecolor="none", pad=1.2))

    ax2.plot(rel, tp1, color=C_TP5, lw=1.1)
    i_hi, i_lo = int(np.argmax(tp1)), int(np.argmin(tp1))
    for i in (i_hi, i_lo):
        ax2.plot([rel[i]], [tp1[i]], marker="o", ms=3.4, mfc="white",
                 mec=C_TP5, mew=0.9, zorder=6)
    ax2.text(rel[i_hi] - 0.15, tp1[i_hi] - 0.4, f"{tp1[i_hi]:.2f} V",
             ha="right", va="top", fontsize=7.4)
    ax2.text(rel[i_lo] + 0.15, tp1[i_lo] + 0.3, f"{tp1[i_lo]:.3f} V",
             ha="left", va="bottom", fontsize=7.4)
    # high and low intervals on the first complete cycle
    if len(rc) >= 2 and len(fc) >= 2:
        r0 = rc[0] - t0
        f0 = fc[fc > rc[0]][0] - t0
        r1 = rc[1] - t0
        ax2.annotate("", xy=(r0 * 1e3, 6.6), xytext=(f0 * 1e3, 6.6),
                     arrowprops=dict(arrowstyle="<->", lw=0.8, color="#333333"))
        ax2.text(0.5 * (r0 + f0) * 1e3, 6.85, rf"$t_H={t_high:.3f}$ ms",
                 ha="center", va="bottom", fontsize=7.4,
                 bbox=dict(facecolor="white", edgecolor="none", pad=1.2))
        ax2.annotate("", xy=(f0 * 1e3, 5.3), xytext=(r1 * 1e3, 5.3),
                     arrowprops=dict(arrowstyle="<->", lw=0.8, color="#333333"))
        ax2.text(0.5 * (f0 + r1) * 1e3, 4.65, rf"$t_L={t_low:.3f}$ ms",
                 ha="center", va="top", fontsize=7.4,
                 bbox=dict(facecolor="white", edgecolor="none", pad=1.2))
    ax2.set_ylabel("Voltage (V)")
    ax2.set_ylim(-0.8, 13.0)
    ax2.grid(True, which="major")
    ax2.set_title(rf"(b) output of the 555 timer at TP1 ($D={duty:.2f}\,\%$)", loc="left", pad=4)
    ax2.set_xlim(0, span * 1e3)
    ax2.set_xticks(np.arange(0, 5.51, 0.5))
    ax2.set_xlabel("Time (ms)")

    fig.savefig(HERE / "oscillator_waveforms_alt_555.png")
    plt.close(fig)
    print(f"555: f {f_m:.2f} Hz, T {T_ms:.4f} ms, tH {t_high:.4f} ms, "
          f"tL {t_low:.4f} ms, duty {duty:.2f}%, thresholds {v_lo:.3f}/{v_hi:.3f} V")


# --------------------------------------------------------------------------
# Figure 4: spectrum at TP3 and TP5 (12 periods, fundamental 716.29 Hz)
# --------------------------------------------------------------------------
def harmonic_amplitudes(signal, t0, f0, N, n=65536):
    """FFT over N whole periods starting at t0, after uniform resampling."""
    span = N / f0
    tt = np.linspace(t0, t0 + span, n, endpoint=False)
    xu = np.interp(tt, tu_global, signal)
    spectrum = np.fft.rfft(xu - xu.mean()) * 2.0 / n
    b = int(round(f0 * span))
    fundamental = abs(spectrum[b])
    harmonics = np.array([abs(spectrum[b * h]) for h in range(2, 10)]) / fundamental * 100
    return harmonics


def spectrum_figure():
    global tu_global
    names, raw, t_all, ch, tu, U, cr, T, f = load_run()
    tu_global = tu
    t0 = cr[0]
    N = 12

    n = np.arange(2, 10)
    panels = [
        ("V(q2_emitter)", r"(a) amplified triangle at TP3", C_TP3, "h_tp3"),
        ("V(tp5)", r"(b) output sine at TP5", C_TP5, "h_tp5"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.9), sharey=True,
                             gridspec_kw={"wspace": 0.12})
    for ax, (col, title, colour, key) in zip(axes, panels):
        harm = harmonic_amplitudes(U(col), t0, f, N)
        for h, v, ref in zip(n, harm, EXPECTED[key]):
            if abs(v - ref) > 0.05:
                raise AssertionError(f"{key} h{h}: figure {v:.2f}, report {ref}")
        bars = ax.bar(n, harm, width=0.55, color=colour, edgecolor="#333333",
                      linewidth=0.4)
        for b, v in zip(bars, harm):
            ax.text(b.get_x() + b.get_width() / 2, v * 1.08, f"{v:.2f}",
                    ha="center", va="bottom", fontsize=6.6)

        ax.set_yscale("log")
        ax.set_ylim(0.08, 20)
        ax.set_xlim(1.4, 9.6)
        ax.set_xticks(n)
        ax.set_title(title, loc="left", pad=4)
        ax.set_xlabel("Harmonic number")
        ax.grid(True, which="major", axis="y")
        ax.grid(True, which="minor", axis="y", alpha=0.18)
        ax.set_axisbelow(True)
        print(f"{title}:", " ".join(f"h{h}={v:.2f}%" for h, v in zip(n, harm)))

    axes[0].set_ylabel("Amplitude (% of fundamental)")
    fig.savefig(HERE / "output_spectrum_alt_555.png")
    plt.close(fig)


if __name__ == "__main__":
    supply_figure()
    test_point_figure()
    oscillator_figure()
    spectrum_figure()
