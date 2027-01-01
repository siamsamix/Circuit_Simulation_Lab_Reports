"""Reading and measuring LTspice transient .raw files for the full_alt theory book.

The reader follows the same record layout as the report's plot script
(Project/graphs_full_alt/make_graphs_full_alt.py): LTspice 26 writes a
UTF-16LE header that ends at "Binary:\\n", then "real forward" records of a
little-endian float64 time stamp followed by float32 values.

Two measurement windows are used throughout the book, exactly as in the
report: the whole saved record (10 ms = one 100 Hz ripple period) for the
supply and the dc operating point, and the first four 1 kHz periods
(0-4 ms) for the signal path.  Averages are taken on a uniform grid because
LTspice samples densely near waveform edges.
"""
from __future__ import annotations

import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import numpy as np

LTSPICE = "/home/cachy/.wine/drive_c/Program Files/ADI/LTspice/LTspice.exe"


# ----------------------------------------------------------------------
# Raw reader
# ----------------------------------------------------------------------
def read_raw(path: Path) -> tuple[list[str], np.ndarray]:
    """Return (variable names, data array) of an LTspice transient .raw file."""
    blob = Path(path).read_bytes()
    marker = "Binary:\n".encode("utf-16-le")
    start = blob.find(marker)
    if start < 0:
        raise ValueError(f"{path}: no binary section")
    header = blob[:start].decode("utf-16-le")
    pos = start + len(marker)

    def field(name: str) -> str:
        for line in header.splitlines():
            if line.startswith(name):
                return line.split(":", 1)[1].strip()
        raise ValueError(f"{path}: missing {name}")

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

    rec = np.dtype([("t", "<f8"), ("v", "<f4", (n_vars - 1,))])
    data = np.frombuffer(blob, dtype=rec, count=n_pts, offset=pos)
    out = np.empty((n_pts, n_vars))
    out[:, 0] = data["t"]
    out[:, 1:] = data["v"]
    return names, out


# ----------------------------------------------------------------------
# A run: data plus a map from circuit functions to saved variables
# ----------------------------------------------------------------------
class Run:
    def __init__(self, names: list[str], data: np.ndarray, nodes: dict[str, str], f0: float = 1000.0):
        self.names = names
        self.data = data
        self.nodes = nodes
        self.f0 = f0
        self.t = data[:, 0]
        self.t0 = float(self.t[0])
        self.span10 = float(self.t[-1] - self.t[0])       # nominal 10 ms
        # uniform grid over the whole record
        self.tu10 = np.linspace(self.t[0], self.t[-1], 10000, endpoint=False)
        # signal window: four periods of f0 if that fits the record, else the
        # whole record (both are exact integer numbers of periods)
        four = 4.0 / f0
        self.span_sig = four if four <= self.span10 * (1 - 1e-9) else self.span10
        n_sig = int(round(1000 * self.span_sig / 1e-3))      # 1000 points per ms
        w = self.t <= self.t[0] + self.span_sig + 1e-15
        self.w_sig = w
        self.t_sig = self.t[w] - self.t0
        self.tu_sig = np.linspace(0.0, self.span_sig, n_sig, endpoint=False)

    @classmethod
    def from_file(cls, path: Path, nodes: dict[str, str], f0: float = 1000.0) -> "Run":
        names, data = read_raw(path)
        return cls(names, data, nodes, f0)

    def col(self, name: str) -> np.ndarray:
        return self.data[:, self.names.index(name)]

    def has(self, name: str) -> bool:
        return name in self.names

    # ---- whole record (10 ms), uniform grid ---------------------------
    def u10(self, name: str) -> np.ndarray:
        return np.interp(self.tu10, self.t, self.col(name))

    def n10(self, key: str) -> np.ndarray:
        return self.u10(self.nodes[key])

    # ---- signal window, uniform grid ----------------------------------
    def u4(self, name: str) -> np.ndarray:
        return np.interp(self.tu_sig, self.t_sig, self.col(name)[self.w_sig])

    def n4(self, key: str) -> np.ndarray:
        return self.u4(self.nodes[key])


# ----------------------------------------------------------------------
# Spectrum helpers
# ----------------------------------------------------------------------
def spectrum(x: np.ndarray) -> np.ndarray:
    """Complex amplitudes (peak values) of a uniformly sampled periodic signal.

    The dc term is removed first.  Bin k of the result belongs to the
    frequency k/span, where span is the length of x in seconds, so x must
    cover an exact integer number of periods of every frequency to be read.
    """
    n = len(x)
    return np.fft.rfft(x - x.mean()) * 2.0 / n


def kbin(f: float, span: float) -> int:
    """FFT bin of frequency f in a record of length span (seconds)."""
    k = f * span
    if abs(k - round(k)) > 1e-6:
        raise ValueError(f"{f:g} Hz does not fall on a bin of a {span*1e3:g} ms record")
    return int(round(k))


def harmonics(x: np.ndarray, span: float, f0: float, nh: int = 9) -> np.ndarray:
    """Amplitudes of harmonics 2..nh of f0 in per cent of the fundamental."""
    s = spectrum(x)
    fund_amp = abs(s[kbin(f0, span)])
    return np.array([abs(s[kbin(h * f0, span)]) / fund_amp * 100.0 for h in range(2, nh + 1)])


def thd(h: np.ndarray) -> float:
    """Total harmonic distortion (per cent) of the harmonics h (2nd..nth)."""
    return float(np.sqrt(np.sum(np.asarray(h) ** 2)))


def fund(x: np.ndarray, span: float, f0: float) -> complex:
    return complex(spectrum(x)[kbin(f0, span)])


def gain(a: np.ndarray, b: np.ndarray, span: float, f0: float) -> tuple[float, float]:
    """Magnitude ratio |A|/|B| and phase of A/B in degrees (-180, 180], at f0."""
    r = fund(a, span, f0) / fund(b, span, f0)
    ph = float(np.degrees(np.angle(r)))
    return float(abs(r)), float((ph + 180.0) % 360.0 - 180.0)


# ----------------------------------------------------------------------
# Running LTspice headlessly (needed only for the what-if variants)
# ----------------------------------------------------------------------
def wine_path(p: Path) -> str:
    return "Z:" + str(Path(p).resolve()).replace("/", "\\")


def ltspice_netlist(asc: Path, workdir: Path) -> Path:
    """Netlist a copy of asc inside workdir and return the .net path."""
    workdir.mkdir(parents=True, exist_ok=True)
    shutil.copy(asc, workdir / asc.name)
    subprocess.run(["wine", LTSPICE, "-b", "-netlist", wine_path(workdir / asc.name)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=180)
    net = workdir / (asc.stem + ".net")
    if not net.exists():
        raise RuntimeError("LTspice did not produce a netlist")
    return net


def ltspice_run(net: Path) -> tuple[Path, str]:
    """Run net in place; return (raw path, log text)."""
    raw = net.with_suffix(".raw")
    log = net.with_suffix(".log")
    for p in (raw, log):
        if p.exists():
            p.unlink()
    subprocess.run(["wine", LTSPICE, "-b", "-Run", wine_path(net)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=600)
    if not raw.exists():
        raise RuntimeError(f"LTspice produced no raw file for {net.name}")
    return raw, log.read_text(errors="replace") if log.exists() else ""


def scratch_dir(name: str = "full_alt_variants") -> Path:
    d = Path(tempfile.gettempdir()) / name
    d.mkdir(parents=True, exist_ok=True)
    return d
