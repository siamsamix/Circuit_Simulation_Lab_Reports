#!/usr/bin/env python3
r"""Generate the report figures of the complete Multi-Waveform Analog Signal
Generator (the full circuit, dataset full.*) directly from the LTspice data
in ../ltspice_data.

Run with the project's Python:

    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 make_graphs.py

Outputs (same folder):
    supply_waveforms.png      C1, the regulated rail and the regulator currents
    test_point_waveforms.png  TP1-TP5 of the complete circuit
    output_spectrum.png       harmonics at TP3 (triangle) and TP5 (output)
    c1_sweep.png              effect of C1 (100/470/1000 uF) on the filtered
                              voltage, the rail and the Zener current

All four figures come from LTspice runs of the complete circuit in
../ltspice_data.  The design run is full.raw (the full.asc circuit netlisted
from LTspice, with named nodes Triangular_wave, Sinusoidal_wave, the ladder
taps +7.33V..+5.04V, TP1, TP3 and TP5).  The C1 sweep is the same
.tran 0 500m 490m uic run with C1 changed to 100 uF (4_c1_100u.raw) and
1000 uF (4_c1_1000u.raw); the 470 uF column is full.raw itself.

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
    # full wired circuit (4.raw as saved; real ladder + real supply)
    "c1_mean": 16.010, "c1_pp": 0.568,
    "rail_mean": 12.377, "rail_pp": 0.0325,
    "irs_mean": 30.28, "iz_mean": 17.26,
    "tp1_pp": 10.000, "tp2_pp": 0.4898,
    "tp3_pp": 6.083, "tp3_mean": 6.229,
    "tp4_pp": 3.853, "tp4_mean": 6.202,
    "tp5_pp": 3.831, "tp5_mean": 0.001,
    # harmonics in %, 2nd to 9th
    "h_tp3": (1.44, 10.70, 0.42, 3.82, 0.19, 1.95, 0.11, 1.17),
    "h_tp5": (1.23, 1.19, 0.03, 0.71, 0.06, 0.32, 0.02, 0.48),
    # C1 sweep (Section 1.5.4 of the report), columns 100 / 470 / 1000 uF.
    # All three columns are LTspice runs of the complete circuit: 4_c1_100u.raw,
    # 4.raw (design) and 4_c1_1000u.raw.
    "c1_sweep_c1mean": (15.31, 16.01, 16.13),
    "c1_sweep_vpp": (1.975, 0.568, 0.281),
    "c1_sweep_railmean": (12.32, 12.38, 12.38),
    "c1_sweep_railpp": (127.0, 32.5, 17.6),
    "c1_sweep_iz": (11.96, 17.26, 18.17),
    "c1_sweep_pz": (147, 214, 225),
}


# --------------------------------------------------------------------------
# LTspice readers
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


def read_ltspice_txt(path: Path) -> dict[str, np.ndarray]:
    """Read a tab-separated LTspice export ("time  V(tp1)  ...")."""
    table = np.genfromtxt(path, delimiter="\t", names=True, encoding="utf-8")
    out = {}
    for name in table.dtype.names:
        key = name.replace("V(", "").replace(")", "") if name.startswith("V(") else name
        out[key] = table[name]
    return out


# --------------------------------------------------------------------------
# Marking helpers: every reported number gets a point and a label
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


def uniform(t: np.ndarray, y: np.ndarray, span: float,
            n_samples: int = 4000) -> tuple[np.ndarray, np.ndarray]:
    """Resample a trace on an exact number of periods (4 ms = four cycles)."""
    tu = np.linspace(0.0, span, n_samples, endpoint=False)
    return tu, np.interp(tu, t, y)


def check(name, value, tol):
    ref = EXPECTED[name]
    if abs(value - ref) > tol:
        raise AssertionError(f"{name}: figure has {value:.4f}, report says {ref}")
    return value


# --------------------------------------------------------------------------
# Figure 1: supply - C1, the rail and the regulator currents
# --------------------------------------------------------------------------
def supply_figure() -> None:
    names, raw = read_ltspice_raw(DATA / "full.raw")

    def ch(name: str) -> np.ndarray:
        return raw[:, names.index(name)]

    t = ch("time")
    v_c1 = ch("V(n003)")        # top of C1
    v_rail = ch("V(+12vrail)")  # the +12 V rail node
    i_rs = -ch("I(RS1)") * 1e3      # into the rail, mA, positive
    i_z = -ch("I(Dz1)") * 1e3       # Zener branch, mA, positive

    # the saved window is ten periods of the 1 kHz signal and one period of
    # the 100 Hz ripple, so the whole record gives the ripple extremes;
    # averages use a uniform grid over exactly one ripple period, because
    # LTspice samples densely near the square-wave edges
    ts = t * 1e3
    tu = np.linspace(t[0], t[-1], 4000, endpoint=False)

    def um(y: np.ndarray) -> np.ndarray:
        return np.interp(tu, t, y)

    pp_c1 = check("c1_pp", v_c1.max() - v_c1.min(), 0.01)
    pp_rail = check("rail_pp", v_rail.max() - v_rail.min(), 0.001)
    c1_mean = check("c1_mean", um(v_c1).mean(), 0.006)
    rail_mean = check("rail_mean", um(v_rail).mean(), 0.006)
    irs_mean = check("irs_mean", um(i_rs).mean(), 0.1)
    iz_mean = check("iz_mean", um(i_z).mean(), 0.1)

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
    mark_mean(ax1, c1_mean, rf"mean {c1_mean:.3f} V")

    ax2.plot(ts, v_rail, color=C_TP5, lw=1.1)
    ax2.set_ylabel("Voltage (V)")
    ax2.set_ylim(v_rail.min() - 0.003, v_rail.max() + 0.004)
    lo = np.floor(v_rail.min() * 100) / 100
    hi = np.ceil(v_rail.max() * 100) / 100
    ax2.yaxis.set_major_locator(FixedLocator(np.arange(lo, hi + 1e-9, 0.01)))
    ax2.yaxis.set_major_formatter(FormatStrFormatter("%.2f"))
    ax2.grid(True, which="major")
    ax2.set_title(r"(b) regulated $+12$ V rail", loc="left", pad=4)
    mark_extrema(ax2, ts, v_rail, C_TP5,
                 rf"$\Delta V = {pp_rail * 1e3:.1f}$ mV$_{{pp}}$", 0.045)
    mark_mean(ax2, rail_mean, rf"mean {rail_mean:.3f} V")

    ax3.plot(ts, i_rs, color=C_TP2, lw=1.0, label=r"$I_{R_S}$")
    ax3.plot(ts, i_z, color=C_AUX, lw=1.0, label=r"$I_Z$")
    ax3.set_ylabel("Current (mA)")
    ax3.set_xlabel("Time (ms)")
    ax3.set_xlim(ts.min(), ts.max())
    ax3.set_ylim(0, max(i_rs.max(), i_z.max()) + 3.5)
    ax3.grid(True, which="major")
    ax3.legend(loc="lower right", ncol=2, frameon=False)
    ax3.set_title(r"(c) series-resistor and Zener currents", loc="left", pad=4)
    mark_mean(ax3, irs_mean, rf"mean {irs_mean:.1f} mA")
    mark_mean(ax3, iz_mean, rf"mean {iz_mean:.1f} mA")

    fig.savefig(HERE / "supply_waveforms_full.png")
    plt.close(fig)
    print(f"supply: C1 {c1_mean:.3f} V, {pp_c1*1e3:.1f} mVpp; "
          f"rail {rail_mean:.3f} V, {pp_rail*1e3:.2f} mVpp; "
          f"IRS {irs_mean:.2f} mA, IZ {iz_mean:.2f} mA")


# --------------------------------------------------------------------------
# Figure 2: TP1-TP5 of the complete circuit
# --------------------------------------------------------------------------
def test_point_figure() -> None:
    names, raw = read_ltspice_raw(DATA / "full.raw")

    def ch(name: str) -> np.ndarray:
        return raw[:, names.index(name)]

    t_all = ch("time")
    win = (t_all >= 0) & (t_all <= 4e-3)
    idx = np.flatnonzero(win)
    t, _ = uniform(t_all[idx] - t_all[idx][0], t_all[idx] - t_all[idx][0], 4e-3)

    channels = [
        ("V(tp1)",        "TP1: square source", C_TP1, (-6.1, 6.1), "tp1_pp", None),
        ("V(triangular_wave)", "TP2: triangle after the RC integrator", C_TP2,
         (-0.34, 0.34), "tp2_pp", None),
        ("V(tp3)",        r"TP3: amplified triangle after $Q_1$, $Q_2$", C_TP3,
         (2.7, 9.6), "tp3_pp", "tp3_mean"),
        ("V(sinusoidal_wave)", "TP4: shaped wave after the diode shaper", C_TP4,
         (3.9, 8.1), "tp4_pp", "tp4_mean"),
        ("V(tp5)",        "TP5: output sine (ac coupled)", C_TP5,
         (-2.3, 2.3), "tp5_pp", "tp5_mean"),
    ]

    fig, axes = plt.subplots(
        5, 1, figsize=(6.3, 6.9), sharex=True,
        gridspec_kw={"hspace": 0.46},
    )
    for ax, (col, title, colour, ylim, key_pp, key_mean) in zip(axes, channels):
        _, y = uniform(t_all[idx] - t_all[idx][0], ch(col)[idx], 4e-3)
        ax.plot(t * 1e3, y, color=colour, lw=1.1)
        ax.set_ylim(*ylim)
        ax.set_ylabel("Voltage (V)")
        ax.grid(True, which="major")
        ax.set_title(title, loc="left", pad=3)
        ax.tick_params(axis="y", labelsize=7.5)

        pp = check(key_pp, y.max() - y.min(), 0.004)
        mark_extrema(ax, t * 1e3, y, colour, rf"$V_{{pp}} = {pp:.4g}$ V", 0.045)
        if key_mean:
            mean = check(key_mean, y.mean(), 0.006)
            mark_mean(ax, mean, rf"mean {mean:.3f} V")

    axes[-1].set_xlim(0, 4)
    axes[-1].set_xticks(np.arange(0, 4.01, 0.5))
    axes[-1].set_xlabel("Time (ms)")

    fig.savefig(HERE / "test_point_waveforms_full.png")
    plt.close(fig)
    print("test points: 4 ms written")


# --------------------------------------------------------------------------
# Figure 3: spectrum at TP3 and TP5
# --------------------------------------------------------------------------
def harmonic_amplitudes(signal: np.ndarray, t: np.ndarray, f0: float,
                        span: float, n_samples: int = 4000) -> tuple[np.ndarray, np.ndarray]:
    """FFT the signal over `span` seconds, after uniform resampling."""
    tu = np.linspace(0.0, span, n_samples, endpoint=False)
    xu = np.interp(tu, t, signal)
    spectrum = np.fft.rfft(xu - xu.mean()) * 2.0 / n_samples
    freqs = np.fft.rfftfreq(n_samples, span / n_samples)
    bin_f0 = int(round(f0 * span))
    fundamental = abs(spectrum[bin_f0])
    harmonics = np.array([abs(spectrum[bin_f0 * h]) for h in range(2, 10)]) / fundamental * 100
    return freqs, harmonics


def spectrum_figure() -> None:
    names, raw = read_ltspice_raw(DATA / "full.raw")

    def ch(name: str) -> np.ndarray:
        return raw[:, names.index(name)]

    t_all = ch("time")
    win = (t_all >= 0) & (t_all <= 4e-3)     # four 1 kHz periods
    t = t_all[win] - t_all[win][0]
    # the saved record spans 10 ms in steady state; a 4 ms slice of it is
    # four signal periods, which is what the FFT below uses

    n = np.arange(2, 10)
    panels = [
        ("V(tp3)", r"(a) triangle at TP3", C_TP3, "h_tp3"),
        ("V(tp5)", r"(b) output sine at TP5", C_TP5, "h_tp5"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.9), sharey=True,
                             gridspec_kw={"wspace": 0.12})
    for ax, (col, title, colour, key) in zip(axes, panels):
        _, harm = harmonic_amplitudes(ch(col)[win], t, 1000.0, 4e-3)
        for h, v, ref in zip(n, harm, EXPECTED[key]):
            if abs(v - ref) > 0.05:
                raise AssertionError(f"{key} h{h}: figure {v:.2f}, report {ref}")
        bars = ax.bar(n, harm, width=0.55, color=colour, edgecolor="#333333",
                      linewidth=0.4)
        for b, v in zip(bars, harm):
            ax.text(b.get_x() + b.get_width() / 2, v * 1.08, f"{v:.2f}",
                    ha="center", va="bottom", fontsize=6.6)

        ax.set_yscale("log")
        ax.set_ylim(1e-2, 20)
        ax.set_xlim(1.4, 9.6)
        ax.set_xticks(n)
        ax.set_title(title, loc="left", pad=4)
        ax.set_xlabel("Harmonic number")
        ax.grid(True, which="major", axis="y")
        ax.grid(True, which="minor", axis="y", alpha=0.18)
        ax.set_axisbelow(True)
        print(f"{title}:", " ".join(f"h{h}={v:.2f}%" for h, v in zip(n, harm)))

    axes[0].set_ylabel("Amplitude (% of fundamental)")
    fig.savefig(HERE / "output_spectrum_full.png")
    plt.close(fig)


# --------------------------------------------------------------------------
# Figure 4: C1 sweep - complete-circuit LTspice runs at 100 / 470 / 1000 uF
# --------------------------------------------------------------------------
def c1_sweep_figure() -> None:
    runs = [
        ("100u", "4_c1_100u.raw", r"$C_1=100\,\mu$F", C_TP2, "V(q2_collector)"),
        ("470u", "full.raw", r"$C_1=470\,\mu$F (design)", C_TP1, "V(+12vrail)"),
        ("1000u", "4_c1_1000u.raw", r"$C_1=1000\,\mu$F", C_TP4, "V(q2_collector)"),
    ]

    fig, (ax1, ax2, ax3) = plt.subplots(
        3, 1, figsize=(6.3, 5.8), sharex=True,
        gridspec_kw={"hspace": 0.48, "height_ratios": [1.0, 1.0, 0.85]},
    )
    for ax in (ax1, ax2):
        ax.set_ylabel("Voltage (V)")
        ax.grid(True, which="major")
    ax3.set_ylabel("Current (mA)")
    ax3.grid(True, which="major")
    ax3.set_xlabel("Time (ms)")
    ax1.set_title(r"(a) voltage across $C_1$ for three values of the filter capacitor", loc="left", pad=4)
    ax2.set_title(r"(b) regulated rail voltage, same sweep", loc="left", pad=4)
    ax3.set_title(r"(c) Zener current, same sweep", loc="left", pad=4)

    tols = {"c1mean": 0.01, "vpp": 0.002, "railmean": 0.01,
            "railpp": 0.2, "iz": 0.02, "pz": 1.0}
    data = {}
    for i, (key, fname, label, colour, rail_ch) in enumerate(runs):
        names, raw = read_ltspice_raw(DATA / fname)

        def ch(n, raw=raw, names=names):
            return raw[:, names.index(n)]

        t = ch("time")
        t_ms = t * 1e3
        v_c1 = ch("V(n003)")
        v_rail = ch(rail_ch)
        i_z = -ch("I(Dz1)") * 1e3

        tu = np.linspace(t[0], t[-1], 4000, endpoint=False)
        um = lambda y: np.interp(tu, t, y)
        vals = {
            "c1mean": um(v_c1).mean(), "vpp": v_c1.max() - v_c1.min(),
            "railmean": um(v_rail).mean(), "railpp": (v_rail.max() - v_rail.min()) * 1e3,
            "iz": um(i_z).mean(), "pz": um(i_z * v_rail).mean(),
        }
        for k, v in vals.items():
            ref = EXPECTED["c1_sweep_" + k][i]
            if abs(v - ref) > tols[k]:
                raise AssertionError(f"C1 sweep {key} {k}: figure {v:.4f}, report {ref}")
        data[key] = (t_ms, v_c1, v_rail, i_z, colour, label)

        ax1.plot(t_ms, v_c1, color=colour, lw=1.0, label=label)
        ax2.plot(t_ms, v_rail, color=colour, lw=1.0, label=label)
        ax3.plot(t_ms, i_z, color=colour, lw=1.0, label=label)

    leg = dict(loc="lower right", frameon=True, framealpha=0.95,
               edgecolor="none", fontsize=7.2, borderpad=0.25)
    ax3.legend(**leg)
    ax3.set_xlim(0, 10)
    ax1.set_ylim(13.9, 17.0)
    ax2.set_ylim(12.20, 12.46)
    ax3.set_ylim(0, 24)

    def mean_label(ax, mean, text, colour, x_ms, va="bottom"):
        """Dotted mean line with its value written at x_ms."""
        ax.axhline(mean, color=colour, lw=0.7, ls=(0, (2.4, 1.8)), zorder=2)
        ax.text(x_ms, mean, text, color=colour, fontsize=6.8, ha="left", va=va,
                zorder=8, bbox=dict(facecolor="white", edgecolor="none", pad=0.8))

    # mark the reported ripple on each trace at its own extrema (skip the
    # 470 uF trace: its reported values are already marked in Fig. 1)
    for key, ref_pp, ref_rail, x_frac in (
            ("100u", EXPECTED["c1_sweep_vpp"][0], EXPECTED["c1_sweep_railpp"][0], 0.030),
            ("1000u", EXPECTED["c1_sweep_vpp"][2], EXPECTED["c1_sweep_railpp"][2], 0.420)):
        t_ms, v_c1, v_rail, _, colour, _ = data[key]
        mark_extrema(ax1, t_ms, v_c1, colour, rf"$\Delta V = {ref_pp:.3f}$ V$_{{pp}}$", x_frac)
        mark_extrema(ax2, t_ms, v_rail, colour, rf"$\Delta V = {ref_rail:.1f}$ mV$_{{pp}}$", x_frac)

    # mean levels, written next to the dotted line of each trace
    for i, (key, _, _, _, _) in enumerate(runs):
        _, v_c1, v_rail, i_z, colour, _ = data[key]
        cm = EXPECTED["c1_sweep_c1mean"][i]
        rm = EXPECTED["c1_sweep_railmean"][i]
        izm = EXPECTED["c1_sweep_iz"][i]
        pzm = EXPECTED["c1_sweep_pz"][i]
        mean_label(ax1, cm, f"mean {cm:.2f} V", colour, (2.6, 0.9, 7.0)[i],
                   va="top" if key == "470u" else "bottom")
        mean_label(ax2, rm, f"mean {rm:.2f} V", colour, (2.8, 0.9, 7.0)[i],
                   va="top" if key == "470u" else "bottom")
        mean_label(ax3, izm, f"mean {izm:.1f} mA, $P_Z$ = {pzm:.0f} mW",
                   colour, (0.3, 2.9, 5.7)[i])

    fig.savefig(HERE / "c1_sweep_full.png")
    plt.close(fig)
    print("C1 sweep: figure written")


if __name__ == "__main__":
    supply_figure()
    test_point_figure()
    spectrum_figure()
    c1_sweep_figure()