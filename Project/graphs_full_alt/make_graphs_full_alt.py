#!/usr/bin/env python3
r"""Generate the report figures of the RC-low-pass-filter alternative of the
Multi-Waveform Analog Signal Generator project directly from the LTspice
data in ../ltspice_data/full_alt.raw.

Run with the project's Python:

    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 make_graphs_full_alt.py

Outputs (same folder):
    supply_waveforms_full_alt.png     C1, the regulated rail and the regulator currents
    test_point_waveforms_full_alt.png TP1-TP5 of the complete circuit
    output_spectrum_full_alt.png      harmonics at TP3 (triangle), TP4 (filtered) and TP5 (output)
    filter_response_full_alt.png      RC low-pass response and the predicted vs measured
                                      harmonic amplitudes of the filtered triangle

All four figures come from the single LTspice run full_alt.raw
(.tran 0 500m 490m uic, saved 490-500 ms, 512 points, the last 10 ms).
The record is exactly ten periods of the 1 kHz signal and one period of the
100 Hz supply ripple: the supply averages use the whole 10 ms record, while
the signal averages, the waveforms and the spectra use the first four 1 kHz
periods (0-4 ms), like the design report.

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

# RC low-pass filter of the complete circuit: R1 = 2 kOhm, C3 = 470 nF
R1 = 2.0e3
C3 = 470e-9
F0 = 1000.0

# --------------------------------------------------------------------------
# Values printed in the report (asserted below)
# --------------------------------------------------------------------------
EXPECTED = {
    # supply, whole saved record (one 100 Hz ripple period)
    "c1_mean": 16.012, "c1_pp": 0.566,
    "rail_mean": 12.386, "rail_pp": 0.0317,
    "irs_mean": 30.22, "iz_mean": 18.42, "pz": 228.2,
    # signal chain, first four 1 kHz periods (the plotted window)
    "tp1_pp": 10.000,
    "tp2_pp": 0.4898,
    "tp3_pp": 6.009, "tp3_mean": 6.239,
    "tp4_pp": 0.799, "tp4_mean": 4.005,
    "tp5_pp": 4.087, "tp5_mean": 6.393,
    # harmonics in %, 2nd to 9th (four-period FFT)
    "h_tp3": (1.18, 10.62, 0.30, 3.75, 0.12, 1.89, 0.06, 1.13),
    "h_tp4": (0.49, 3.56, 0.03, 0.76, 0.01, 0.29, 0.02, 0.15),
    "h_tp5": (4.27, 5.02, 0.68, 0.90, 0.06, 0.30, 0.02, 0.16),
    # RC filter theory: magnitude at the fundamental, predicted harmonics (%)
    "rc_h1": 0.1669,
    "rc_pred": (3.75, 0.81, 0.30, 0.14),
    # measured fundamental attenuation |H(1 kHz)| = V1(TP4)/V1(TP3)
    "h_sim": 0.164,
}


# --------------------------------------------------------------------------
# LTspice raw reader
# --------------------------------------------------------------------------
def read_ltspice_raw(path: Path) -> tuple[list[str], np.ndarray]:
    """Read an LTspice 26 transient .raw file ("real forward").

    Header text is UTF-16LE and ends at the UTF-16LE marker "Binary:\\n";
    every recorded point is a little-endian float64 time followed by float32
    values.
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


# --------------------------------------------------------------------------
# Shared setup: read the run and build the four-period (0-4 ms) window
# --------------------------------------------------------------------------
def load_run():
    names, raw = read_ltspice_raw(DATA / "full_alt.raw")

    def ch(name: str) -> np.ndarray:
        return raw[:, names.index(name)]

    t_all = ch("time")
    win = (t_all >= 0) & (t_all <= 4e-3)
    t4 = t_all[win] - t_all[win][0]
    tu4 = np.linspace(0.0, 4e-3, 4000, endpoint=False)

    def U(col: str, mask=None, t=None, tu=None) -> np.ndarray:
        """Uniform 4000-point resample of a trace over the window."""
        if mask is None:
            return np.interp(tu4, t4, ch(col)[win])
        return np.interp(tu, t, ch(col)[mask])

    return names, raw, t_all, win, t4, tu4, ch, U


# --------------------------------------------------------------------------
# Figure 1: supply - C1, the rail and the regulator currents (full 10 ms)
# --------------------------------------------------------------------------
def supply_figure():
    names, raw, t_all, win, t4, tu4, ch, U = load_run()

    t = ch("time")
    v_c1 = ch("V(n003)")            # top of C1
    v_rail = ch("V(+12vrail)")      # the regulated +12 V rail node
    i_rs = -ch("I(RS1)") * 1e3      # into the rail, mA, positive
    i_z = -ch("I(Dz1)") * 1e3       # Zener branch, mA, positive

    # the whole saved record is 10 ms = one full 100 Hz ripple period, so
    # the whole record gives the ripple extremes; averages use a uniform grid
    # over exactly that period, because LTspice samples densely near edges
    ts = t * 1e3
    tu = np.linspace(t[0], t[-1], 4000, endpoint=False)

    def um(y: np.ndarray) -> np.ndarray:
        return np.interp(tu, t, y)

    pp_c1 = check("c1_pp", v_c1.max() - v_c1.min(), 0.002)
    pp_rail = check("rail_pp", v_rail.max() - v_rail.min(), 0.0005)
    c1_mean = check("c1_mean", um(v_c1).mean(), 0.003)
    rail_mean = check("rail_mean", um(v_rail).mean(), 0.003)
    irs_mean = check("irs_mean", um(i_rs).mean(), 0.05)
    iz_mean = check("iz_mean", um(i_z).mean(), 0.05)
    pz = check("pz", np.mean(um(v_rail) * (-um(ch("I(Dz1)")) * 1e3)), 0.5)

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
    lo = np.floor(v_rail.min() / 0.005) * 0.005
    hi = np.ceil(v_rail.max() / 0.005) * 0.005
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
    ax3.set_xlim(0, 10)
    ax3.set_xticks(np.arange(0, 10.01, 1))
    ax3.set_ylim(0, max(i_rs.max(), i_z.max()) + 4.0)
    ax3.grid(True, which="major")
    ax3.legend(loc="lower right", ncol=2, frameon=False)
    ax3.set_title(r"(c) series-resistor and Zener currents", loc="left", pad=4)
    mark_mean(ax3, irs_mean, rf"mean {irs_mean:.1f} mA")
    mark_mean(ax3, iz_mean, rf"mean {iz_mean:.1f} mA")
    ax3.text(1.006, irs_mean - 8.7, rf"$P_Z={pz:.0f}$ mW",
             transform=ax3.get_yaxis_transform(), ha="left", va="center",
             fontsize=7.4, clip_on=False)

    fig.savefig(HERE / "supply_waveforms_full_alt.png")
    plt.close(fig)
    print(f"supply: C1 {c1_mean:.3f} V, {pp_c1:.3f} Vpp; rail {rail_mean:.3f} V, "
          f"{pp_rail*1e3:.2f} mVpp; IRS {irs_mean:.2f} mA, IZ {iz_mean:.2f} mA, "
          f"PZ {pz:.1f} mW")


# --------------------------------------------------------------------------
# Figure 2: TP1-TP5 of the complete circuit (four periods, 0-4 ms)
# --------------------------------------------------------------------------
def test_point_figure():
    names, raw, t_all, win, t4, tu4, ch, U = load_run()
    rel = tu4 * 1e3

    channels = [
        ("V(tp1)", "TP1: square-wave source", C_TP1, (-6.1, 6.1),
         "tp1_pp", None),
        ("V(triangular_wave)", "TP2: triangle after the RC integrator", C_TP2,
         (-0.34, 0.34), "tp2_pp", None),
        ("V(tp3)", r"TP3: amplified triangle after $Q_1$, $Q_2$", C_TP3,
         (2.7, 9.6), "tp3_pp", "tp3_mean"),
        ("V(sin_wave)", "TP4: sine after the RC low-pass filter", C_TP4,
         (3.25, 4.75), "tp4_pp", "tp4_mean"),
        ("V(amplified_sin_wave)", r"TP5: output sine after $Q_4$, $Q_5$", C_TP5,
         (3.7, 8.9), "tp5_pp", "tp5_mean"),
    ]

    fig, axes = plt.subplots(
        5, 1, figsize=(6.3, 6.9), sharex=True,
        gridspec_kw={"hspace": 0.46},
    )
    for ax, (col, title, colour, ylim, key_pp, key_mean) in zip(axes, channels):
        y = U(col)
        ax.plot(rel, y, color=colour, lw=1.1)
        ax.set_ylim(*ylim)
        ax.set_ylabel("Voltage (V)")
        ax.grid(True, which="major")
        ax.set_title(title, loc="left", pad=3)
        ax.tick_params(axis="y", labelsize=7.5)

        pp = check(key_pp, y.max() - y.min(), 0.003)
        mark_extrema(ax, rel, y, colour, rf"$V_{{pp}} = {pp:.4g}$ V", 0.045)
        if key_mean:
            mean = check(key_mean, y.mean(), 0.002)
            mark_mean(ax, mean, rf"mean {mean:.3f} V")

    axes[-1].set_xlim(0, 4)
    axes[-1].set_xticks(np.arange(0, 4.01, 0.5))
    axes[-1].set_xlabel("Time (ms)")

    fig.savefig(HERE / "test_point_waveforms_full_alt.png")
    plt.close(fig)
    print("test points: 4 ms written")


# --------------------------------------------------------------------------
# Figure 3: spectrum at TP3, TP4 and TP5 (four 1 ms periods)
# --------------------------------------------------------------------------
def harmonic_amplitudes(signal: np.ndarray, t: np.ndarray, f0: float,
                        span: float, n_samples: int = 4000) -> np.ndarray:
    """FFT the signal over `span` seconds, after uniform resampling."""
    tu = np.linspace(0.0, span, n_samples, endpoint=False)
    xu = np.interp(tu, t, signal)
    spectrum = np.fft.rfft(xu - xu.mean()) * 2.0 / n_samples
    bin_f0 = int(round(f0 * span))
    fundamental = abs(spectrum[bin_f0])
    return np.array([abs(spectrum[bin_f0 * h]) for h in range(2, 10)]) / fundamental * 100


def spectrum_figure():
    names, raw, t_all, win, t4, tu4, ch, U = load_run()

    n = np.arange(2, 10)
    panels = [
        ("V(tp3)", r"(a) triangle at TP3", C_TP3, "h_tp3"),
        ("V(sin_wave)", r"(b) filtered wave at TP4", C_TP4, "h_tp4"),
        ("V(amplified_sin_wave)", r"(c) output sine at TP5", C_TP5, "h_tp5"),
    ]

    fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.9), sharey=True,
                             gridspec_kw={"wspace": 0.12})
    for ax, (col, title, colour, key) in zip(axes, panels):
        harm = harmonic_amplitudes(ch(col)[win], t4, F0, 4e-3)
        for h, v, ref in zip(n, harm, EXPECTED[key]):
            if abs(v - ref) > 0.05:
                raise AssertionError(f"{key} h{h}: figure {v:.2f}, report {ref}")
        bars = ax.bar(n, harm, width=0.60, color=colour, edgecolor="#333333",
                      linewidth=0.4)
        for b, v in zip(bars, harm):
            ax.text(b.get_x() + b.get_width() / 2, v * 1.08, f"{v:.2f}",
                    ha="center", va="bottom", fontsize=6.3)

        ax.set_yscale("log")
        ax.set_ylim(1.2e-2, 30)
        ax.set_xlim(1.4, 9.6)
        ax.set_xticks(n)
        ax.set_title(title, loc="left", pad=4)
        ax.set_xlabel("Harmonic number")
        ax.grid(True, which="major", axis="y")
        ax.grid(True, which="minor", axis="y", alpha=0.18)
        ax.set_axisbelow(True)
        print(f"{title}:", " ".join(f"h{h}={v:.2f}%" for h, v in zip(n, harm)))

    axes[0].set_ylabel("Amplitude (% of fundamental)")
    fig.savefig(HERE / "output_spectrum_full_alt.png")
    plt.close(fig)


# --------------------------------------------------------------------------
# Figure 4: RC low-pass response and predicted / measured harmonic spectrum
# --------------------------------------------------------------------------
def filter_response_figure():
    names, raw, t_all, win, t4, tu4, ch, U = load_run()

    fc = 1.0 / (2.0 * np.pi * R1 * C3)
    q = 2.0 * np.pi * F0 * R1 * C3
    h1 = 1.0 / np.sqrt(1.0 + q * q)
    check("rc_h1", h1, 0.0002)
    pred = []
    for h in (3, 5, 7, 9):
        ratio = np.sqrt((1 + q * q) / (1 + (h * q) ** 2))
        pred.append((100.0 / h ** 2) * ratio)
    for v, ref in zip(pred, EXPECTED["rc_pred"]):
        if abs(v - ref) > 0.02:
            raise AssertionError(f"rc_pred: figure {v:.2f}, report {ref}")

    # measured attenuation: ratio of the fundamentals at TP4 and TP3
    def fundamental(col: str) -> float:
        tt = np.linspace(0.0, 4e-3, 4000, endpoint=False)
        xu = np.interp(tt, t4, ch(col)[win])
        spec = np.fft.rfft(xu - xu.mean()) * 2.0 / 4000
        return abs(spec[4])

    h_sim = fundamental("V(sin_wave)") / fundamental("V(tp3)")
    check("h_sim", h_sim, 0.001)
    h_sim_db = 20.0 * np.log10(h_sim)

    # (a) magnitude response 10 Hz - 30 kHz
    f = np.logspace(1, np.log10(30e3), 600)
    mag_db = -10.0 * np.log10(1.0 + (f / fc) ** 2)

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(6.3, 2.9), gridspec_kw={"wspace": 0.30, "width_ratios": [1.15, 1.0]},
    )
    ax1.semilogx(f, mag_db, color=C_TP1, lw=1.2)
    ax1.axvline(fc, color=C_AUX, lw=0.7, ls=(0, (2.4, 1.8)), zorder=2)
    ax1.text(fc * 0.80, -5.0, rf"$f_c={fc:.1f}$ Hz", fontsize=7.2,
             ha="right", va="top")
    mark_f = [F0 * h for h in (1, 3, 5, 7, 9)]
    mark_db = [-10.0 * np.log10(1.0 + (ff / fc) ** 2) for ff in mark_f]
    ax1.plot(mark_f, mark_db, "o", ms=4.0, mfc="white", mec=C_TP1, mew=1.0, zorder=6)
    for ff, dd, h in zip(mark_f, mark_db, (1, 3, 5, 7, 9)):
        ax1.annotate(f"{dd:.1f}", xy=(ff, dd), xytext=(0, -11),
                     textcoords="offset points", ha="center", va="top", fontsize=6.5)
    ax1.plot([F0], [h_sim_db], marker="s", ms=4.2, mfc="white", mec=C_TP4, mew=1.1,
             zorder=7)
    ax1.annotate(rf"measured {h_sim:.3f}", xy=(F0, h_sim_db), xytext=(13, 3),
                 textcoords="offset points", ha="left", va="center", fontsize=6.3,
                 color=C_TP4, bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    ax1.set_xlim(10, 30e3)
    ax1.set_ylim(-45, 2)
    ax1.set_yticks(np.arange(-40, 1, 10))
    ax1.set_xlabel("Frequency (Hz)")
    ax1.set_ylabel("Gain (dB)")
    ax1.grid(True, which="major")
    ax1.set_title(r"(a) RC low-pass magnitude, $R_1C_3=940\,\mu$s", loc="left", pad=4)

    # (b) harmonics: ideal triangle, RC prediction, measured TP4
    n = np.arange(2, 10)
    ideal = np.array([100.0 / h ** 2 if h % 2 else 0.0 for h in n])
    pred_all = np.zeros(8)
    for h, v in zip((3, 5, 7, 9), pred):
        pred_all[h - 2] = v
    harm = harmonic_amplitudes(ch("V(sin_wave)")[win], t4, F0, 4e-3)
    for h, v, ref in zip(n, harm, EXPECTED["h_tp4"]):
        if abs(v - ref) > 0.05:
            raise AssertionError(f"h_tp4 h{h}: figure {v:.2f}, report {ref}")

    bars = ax2.bar(n - 0.17, harm, width=0.5, color=C_TP4, edgecolor="#333333",
                   linewidth=0.4, alpha=0.88, label="TP4 measured")
    for b, v in zip(bars, harm):
        ax2.text(b.get_x() + b.get_width() / 2, v * 1.10, f"{v:.2f}",
                 ha="center", va="bottom", fontsize=6.3)
    odd = (3, 5, 7, 9)
    for h, v in zip(odd, pred):
        ax2.plot([h + 0.18], [v], marker="D", ms=4.2, mfc="white", mec=C_TP3, mew=1.1,
                 zorder=7, clip_on=False)
    ax2.plot([], [], marker="D", ms=4.2, mfc="white", mec=C_TP3, mew=1.1,
             ls="none", label="RC filter prediction")
    for h, v in zip(odd, pred):
        ax2.text(h + 0.18, v * 0.84, f"{v:.2f}", ha="center", va="top",
                 fontsize=6.3, color=C_TP3)

    ax2.set_yscale("log")
    ax2.set_ylim(1.2e-2, 30)
    ax2.set_xlim(1.4, 9.6)
    ax2.set_xticks(n)
    ax2.set_xlabel("Harmonic number")
    ax2.set_title("(b) harmonics of the triangle after the RC filter", loc="left", pad=4)
    ax2.grid(True, which="major", axis="y")
    ax2.grid(True, which="minor", axis="y", alpha=0.18)
    ax2.set_axisbelow(True)
    ax2.legend(loc="upper right", frameon=False, fontsize=6.8, handlelength=1.4,
               borderaxespad=0.2)

    fig.savefig(HERE / "filter_response_full_alt.png")
    plt.close(fig)
    print(f"filter: fc {fc:.2f} Hz, |H(1 kHz)| {h1:.4f}, measured {h_sim:.4f}, predicted "
          + " ".join(f"h{h}={v:.2f}%" for h, v in zip((3, 5, 7, 9), pred)))


if __name__ == "__main__":
    supply_figure()
    test_point_figure()
    spectrum_figure()
    filter_response_figure()
