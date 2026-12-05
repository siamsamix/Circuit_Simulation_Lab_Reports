#!/usr/bin/env python3
r"""Generate the report figures of the Multi-Waveform Analog Signal Generator
project directly from the LTspice data in ../ltspice_data.

Run with the project's Python:

    /mnt/G/Circuit\ Simulation\ Laboratory/spice/bin/python3 make_graphs.py

Outputs (same folder):
    supply_waveforms.png   V(C1) and the regulated 12 V rail
    test_point_waveforms.png  TP1-TP5 of the complete circuit
    output_spectrum.png    harmonic spectrum of the output at TP5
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
        if line.startswith("Variables:"):
            reading = True
            continue
        if reading:
            parts = line.split()
            if len(parts) >= 3:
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
# Figure 1: regulated supply, V(C1) and the 12 V rail
# --------------------------------------------------------------------------
def supply_figure() -> None:
    names, raw = read_ltspice_raw(DATA / "3.1.raw")
    t = raw[:, names.index("time")]
    v_c1 = raw[:, names.index("V(n003)")]      # top of C1
    v_rail = raw[:, names.index("V(+12vrail)")]

    # settled part of the run: last 20 ms = two 50 Hz mains cycles
    sel = (t >= 0.030) & (t <= 0.050)
    ts = (t[sel] - 0.030) * 1e3
    c1 = v_c1[sel]
    rail = v_rail[sel]

    pp_c1 = c1.max() - c1.min()
    pp_rail = rail.max() - rail.min()

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(6.3, 3.7), sharex=True,
        gridspec_kw={"height_ratios": [1.35, 1.0], "hspace": 0.42},
    )

    def pp_note(ax, lo, hi, text, x_arrow, text_xy):
        """Horizontal limits, a double arrow and a two-line note."""
        ax.axhline(hi, color="#666666", lw=0.6, ls=(0, (4, 3)))
        ax.axhline(lo, color="#666666", lw=0.6, ls=(0, (4, 3)))
        ax.annotate(
            "", xy=(x_arrow, hi), xytext=(x_arrow, lo),
            arrowprops=dict(arrowstyle="<->", lw=0.8, color="#333333",
                            shrinkA=0, shrinkB=0),
        )
        ax.text(*text_xy, text, transform=ax.transAxes,
                va="center", ha="left", fontsize=8,
                bbox=dict(facecolor="white", edgecolor="none", pad=2.0))

    ax1.plot(ts, c1, color="#1F5FBF", lw=1.1)
    ax1.set_ylabel("Voltage (V)")
    ax1.set_ylim(c1.min() - 0.012, c1.max() + 0.012)
    ax1.grid(True, which="major")
    ax1.set_title(r"(a) voltage across $C_1$", loc="left", pad=4)
    pp_note(
        ax1, c1.min(), c1.max(),
        rf"$\Delta V = {pp_c1 * 1e3:.1f}$ mV$_{{pp}}$" + "\n" + rf"mean ${c1.mean():.3f}$ V",
        x_arrow=8.0, text_xy=(0.42, 0.63),
    )

    ax2.plot(ts, rail, color=C_TP5, lw=1.1)
    ax2.set_ylabel("Voltage (V)")
    ax2.set_xlabel("Time (ms)")
    ax2.set_xlim(ts.min(), ts.max())
    ax2.set_ylim(rail.min() - 1e-3, rail.max() + 1e-3)
    ax2.yaxis.set_major_locator(FixedLocator([12.1562, 12.1565, 12.1568]))
    ax2.yaxis.set_major_formatter(FormatStrFormatter("%.4f"))
    ax2.grid(True, which="major")
    ax2.set_title(r"(b) regulated $+12$ V rail", loc="left", pad=4)
    pp_note(
        ax2, rail.min(), rail.max(),
        rf"$\Delta V = {pp_rail * 1e3:.2f}$ mV$_{{pp}}$" + "\n" + rf"mean ${rail.mean():.3f}$ V",
        x_arrow=8.0, text_xy=(0.42, 0.66),
    )

    fig.savefig(HERE / "supply_waveforms.png")
    plt.close(fig)
    print(f"supply: C1 {c1.mean():.3f} V, {pp_c1*1e3:.1f} mVpp; "
          f"rail {rail.mean():.3f} V, {pp_rail*1e3:.2f} mVpp")


# --------------------------------------------------------------------------
# Figure 2: TP1-TP5 of the complete circuit
# --------------------------------------------------------------------------
def test_point_figure() -> None:
    d = read_ltspice_txt(DATA / "4.txt")
    t_all = d["time"]
    win = (t_all >= 0) & (t_all <= 3e-3)
    t = (t_all[win] - t_all[win][0]) * 1e3

    channels = [
        ("Vtp1",        "TP1: square source",                        C_TP1, (-6.1, 6.1)),
        ("Vtp2",        "TP2: triangle after the RC integrator",      C_TP2, (-0.29, 0.29)),
        ("Vq2_emitter", "TP3: amplified triangle after $Q_1$, $Q_2$", C_TP3, (2.6, 9.7)),
        ("Vtp4",        "TP4: shaped wave after the diode shaper",     C_TP4, (3.85, 8.15)),
        ("Vtp5",        "TP5: output sine (ac coupled)",               C_TP5, (-2.3, 2.3)),
    ]

    fig, axes = plt.subplots(
        5, 1, figsize=(6.3, 6.6), sharex=True,
        gridspec_kw={"hspace": 0.38},
    )
    for ax, (col, title, colour, ylim) in zip(axes, channels):
        ax.plot(t, d[col][win], color=colour, lw=1.1)
        ax.set_ylim(*ylim)
        ax.set_ylabel("Voltage (V)")
        ax.grid(True, which="major")
        ax.set_title(title, loc="left", pad=3)
        ax.tick_params(axis="y", labelsize=7.5)

    axes[-1].set_xlim(0, 3)
    axes[-1].set_xticks(np.arange(0, 3.01, 0.5))
    axes[-1].set_xlabel("Time (ms)")

    fig.savefig(HERE / "test_point_waveforms.png")
    plt.close(fig)
    print("test points: 3 ms written")


# --------------------------------------------------------------------------
# Figure 3: spectrum of the output at TP5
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
    d = read_ltspice_txt(DATA / "4.txt")
    t_all = d["time"]
    # exactly four 1 kHz periods (data ends 16 us before 5 ms)
    win = (t_all >= 0) & (t_all <= 4e-3)
    t = t_all[win] - t_all[win][0]

    _, harm_out = harmonic_amplitudes(d["Vtp5"][win], t, 1000.0, 4e-3)

    n = np.arange(2, 10)
    fig, ax = plt.subplots(figsize=(5.4, 3.1))
    bars = ax.bar(n, harm_out, width=0.55, color=C_TP5, edgecolor="#14572a", linewidth=0.5)
    for b, v in zip(bars, harm_out):
        ax.text(b.get_x() + b.get_width() / 2, v * 1.06, f"{v:.2f}",
                ha="center", va="bottom", fontsize=7)

    ax.set_yscale("log")
    ax.set_ylim(1e-2, 5)
    ax.set_xlim(1.4, 9.6)
    ax.set_xticks(n)
    ax.set_xlabel("Harmonic number")
    ax.set_ylabel("Amplitude (% of fundamental)")
    ax.grid(True, which="major", axis="y")
    ax.grid(True, which="minor", axis="y", alpha=0.18)
    ax.set_axisbelow(True)

    fig.savefig(HERE / "output_spectrum.png")
    plt.close(fig)
    print("spectrum:", " ".join(f"h{h}={v:.2f}%" for h, v in zip(n, harm_out)))


if __name__ == "__main__":
    supply_figure()
    test_point_figure()
    spectrum_figure()