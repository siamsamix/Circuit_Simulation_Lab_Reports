#!/usr/bin/env python3
"""
simulate_signal_generator.py - ngspice simulations of the Multi-Waveform
Analog Signal Generator project (EEE 2102), passive RC low-pass filter
alternative built around the 4.7 V rail.

The script writes the PSpice-style .cir netlists into ../netlist:
  signal_generator.cir            complete circuit, C1 = 470 uF
  signal_generator_schematic.cir  same circuit without the hidden simulation
                                  parasitics, used by schematics/create.py
  supply_schematic.cir            supply section only, used by create.py

Every transient run uses the same analysis as the project report:
  .tran 1u 3 2.99 uic
so the last 10 ms of the settled waveform (one 100 Hz ripple period and ten
1 kHz signal periods) is saved; the 3 s run lets the coupling-capacitor time
constants of the four transistor stages settle completely.

The script reads the ngspice raw files back, measures every value that the
report quotes (supply, five test points, dc operating point, harmonics,
filter attenuation, Q4 collector stress) and writes them to results.json and
data_from_ngspice.txt.  plot_signal_generator.py draws all report figures
from the same raw files and results.

Usage: /usr/bin/python3 simulate_signal_generator.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NETLIST = HERE.parent / "netlist"

# ---------------------------------------------------------------------------
# Circuit description (component names and values follow the report)
# ---------------------------------------------------------------------------

# Model cards copied verbatim from the PSpice evaluation library
# ../Pspice_library_files/eval.lib:
#   Q2N2222  NPN   (line 290 of eval.lib)
#   D1N4002  D     (line 466)
#   D1N750   D, 4.7 V zener (line 438)
# The eval.lib zener set contains only the 4.7 V 1N750, so the regulated rail
# and the whole signal chain are designed for that rail.  The 12 V signal
# topology of the RC-filter alternative is scaled to the 4.7 V rail.
MODEL_CARDS = [
    ".model Q2N2222 NPN(Is=14.34f Xti=3 Eg=1.11 Vaf=74.03 Bf=255.9 Ne=1.307",
    "+ Ise=14.34f Ikf=.2847 Xtb=1.5 Br=6.092 Nc=2 Isc=0 Ikr=0 Rc=1",
    "+ Cjc=7.306p Mjc=.3416 Vjc=.75 Fc=.5 Cje=22.01p Mje=.377 Vje=.75",
    "+ Tr=46.91n Tf=411.1p Itf=.6 Vtf=1.7 Xtf=3 Rb=10)",
    ".MODEL D1N4002 D (IS=14.11E-9 N=1.984 RS=33.89E-3 IKF=94.81 XTI=3",
    "+ EG=1.110 CJO=51.17E-12 M=.2762 VJ=.3905 FC=.5 ISR=100.0E-12",
    "+ NR=2 BV=100.1 IBV=10 TT=4.761E-6)",
    ".model D1N750 D(Is=880.5E-18 Rs=.25 Ikf=0 N=1 Xti=3 Eg=1.11 Cjo=175p M=.5516",
    "+ Vj=.75 Fc=.5 Isr=1.859n Nr=2 Bv=4.7 Ibv=20.245m Nbv=1.6989",
    "+ Ibvl=1.9556m Nbvl=14.976 Tbv1=-21.277u)",
]

# Complete circuit: full_alt topology (RC low-pass filter shaper, second
# common-emitter stage Q4, output follower Q5, open-circuit output) scaled to
# the 4.7 V rail.  The source V1 (0..10 V pulse) and V7 (-5 V) form the
# +-5 V, 1 kHz, 50 % square wave at TP1.  Lines marked (hidden) are the
# SPICE-only parasitics: the 1 mOhm winding resistance of the three coupled
# inductors and the 1 GOhm reference that fixes the floating primary common
# mode.  They are omitted from the schematic netlist used for drawing.
CIRCUIT = [
    "V1 TP1 N007 PULSE(0 10 0 1n 1n 0.5m 1m)",
    "Rint TP2 TP1 510",
    "Cint TP2 0 10u",
    "C4 Q1_base TP2 10u",
    "RB2 Q1_base 0 12k",
    "RB1 Q2_collector Q1_base 33k",
    "Q1 Q1_collector Q1_base Q1_emitter 0 Q2N2222",
    "RC1 Q2_collector Q1_collector 2.7k",
    "RE1 Q1_emitter N006 470",
    "RE2 N006 0 330",
    "CE N006 0 100u",
    "RB3 Q2_collector Q2_base 18k",
    "RB4 Q2_base 0 27k",
    "C5 Q2_base Q1_collector 10u",
    "Q2 Q2_collector Q2_base Q2_emitter 0 Q2N2222",
    "RE3 Q2_emitter 0 2k",
    "Csh N008 Q2_emitter 10u",
    "R1 TP4 N008 2k",
    "C3 TP4 0 470n",
    "C6 Q4_base TP4 10u",
    "RB8 Q2_collector Q4_base 39k",
    "RB7 Q4_base 0 15k",
    "Q4 Q4_collector Q4_base Q4_emitter 0 Q2N2222",
    "RC2 Q2_collector Q4_collector 2.2k",
    "RE5 Q4_emitter N016 270",
    "RE6 N016 0 390",
    "CE1 N016 0 100u",
    "C7 Q5_base Q4_collector 10u",
    "RB9 Q2_collector Q5_base 18k",
    "RB10 Q5_base 0 27k",
    "Q5 Q2_collector Q5_base Q5_emitter 0 Q2N2222",
    "RE7 Q5_emitter 0 2k",
    "Csh1 TP5 Q5_emitter 10u",
    "V7 N007 0 -5",
    "V9 N001 N004 SINE(0 311.13 50)",
    "L1 N001 N004 100m",
    "L2 N002 0 0.3m",
    "L3 0 N005 0.3m",
    "D5 N002 N003 D1N4002",
    "D6 N005 N003 D1N4002",
    "C1 N003 0 470u",
    "RS1 Q2_collector N003 680",
    "Dz1 0 Q2_collector D1N750",
    "C2 Q2_collector 0 100u",
]

SUPPLY_PARTS = ["V9", "L1", "L2", "L3", "D5", "D6", "C1", "RS1", "Dz1", "C2"]

# Measurement definitions
SAVE_WINDOW = 10e-3      # last 10 ms of the 3 s run
TP_WINDOW = 4e-3         # four 1 kHz periods shown in the test-point figures
F0 = 1000.0              # signal fundamental, Hz
N_UNIFORM = 4000         # uniform resampling points for averages and FFT

# RC low-pass filter of the complete circuit: R1 = 2 kOhm, C3 = 470 nF
R1 = 2.0e3
C3 = 470e-9


def is_supply(line: str) -> bool:
    return line.split()[0] in SUPPLY_PARTS


def circuit_lines(c1: str = "470u", schematic: bool = False,
                  supply_only: bool = False) -> list[str]:
    """Return the element lines of the circuit with C1 set to `c1`.

    schematic=True removes the hidden simulation parasitics (inductor
    series resistances and the primary isolation resistor) and keeps the
    ideal transformer coupling K1, so the capture drawing matches the
    original circuit.  supply_only keeps only the regulated supply block.
    """
    out: list[str] = []
    for line in CIRCUIT:
        name = line.split()[0]
        if supply_only and name not in SUPPLY_PARTS:
            continue
        if name in ("L1", "L2", "L3"):
            continue                                # emitted with V9 below
        if name == "C1":
            line = f"C1 N003 0 {c1}"
        if name == "V9" and schematic:
            line = "V9 N001 N004 SIN(0 311.13 50)"
        out.append(line)
        if name == "V9":
            # Transformer: in simulation each winding has its 1 mOhm series
            # resistance and the floating primary is tied to ground through
            # 1 GOhm; in the schematic drawing only the ideal coupled
            # inductors are kept.
            if schematic:
                out += ["L1 N001 N004 100m", "L2 N002 0 0.3m", "L3 0 N005 0.3m"]
            else:
                out += ["R_L1 N001 N001L 1m", "L1 N001L N004 100m",
                        "R_L2 N002 N002L 1m", "L2 N002L 0 0.3m",
                        "L3 0 N005L 0.3m", "R_L3 N005L N005 1m",
                        "Riso N004 0 1G"]
    return out


def netlist_text(title: str, c1: str = "470u", schematic: bool = False,
                 supply_only: bool = False, tran: bool = True) -> str:
    lines = [f"* {title}"] + circuit_lines(c1, schematic, supply_only)
    if not schematic:
        lines += [".OPTIONS RELTOL=1e-3 ABSTOL=1p VNTOL=1u SAVECURRENTS",
                  ".SAVE ALL"]
        if tran:
            lines += [".TRAN 1u 3 2.99 UIC"]
    else:
        if tran:
            lines += [".TRAN 0 500m 490m UIC"]
    lines += ["K1 L1 L2 L3 1"]
    lines += MODEL_CARDS
    lines.append(".END")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# ngspice runner and raw-file reader
# ---------------------------------------------------------------------------

def run_ngspice(cir_file: Path) -> Path:
    raw = cir_file.with_suffix(".raw")
    log = cir_file.with_suffix(".log")
    subprocess.run(["ngspice", "-b", "-r", str(raw), "-o", str(log), str(cir_file)],
                   cwd=cir_file.parent, check=True, capture_output=True,
                   text=True, timeout=600)
    if not raw.exists() or raw.stat().st_size == 0:
        tail = "\n".join(log.read_text(errors="replace").splitlines()[-15:])
        sys.exit(f"ngspice failed for {cir_file.name}:\n{tail}")
    return raw


def read_raw(path: Path) -> tuple[list[str], np.ndarray]:
    """Read an ngspice binary raw file (real plot) into (names, data)."""
    blob = Path(path).read_bytes()
    idx = blob.lower().find(b"binary:")
    if idx < 0:
        raise ValueError(f"no Binary block in {path}")
    head = blob[:idx].decode("latin1")
    nvar = int(re.search(r"No\. Variables:\s*(\d+)", head).group(1))
    npts = int(re.search(r"No\. Points:\s*(\d+)", head).group(1))
    names: list[str] = []
    reading = False
    for line in head.splitlines():
        if line.strip() == "Variables:":
            reading = True
            continue
        if reading and line.startswith("\t"):
            names.append(line.split()[1])
    data = np.frombuffer(blob[idx + len(b"binary:\n"):], dtype=np.float64,
                         count=nvar * npts).reshape(npts, nvar)
    return names, data


class Run:
    """One transient run with the vectors and the report measurements."""

    def __init__(self, raw_path: Path):
        self.names, self.data = read_raw(raw_path)
        self.t = self.channel("time")
        idx = {n.lower(): i for i, n in enumerate(self.names)}
        self.idx = idx

    def channel(self, name: str) -> np.ndarray:
        key = name.lower()
        if key not in {n.lower() for n in self.names}:
            raise KeyError(f"{name} not in raw file ({len(self.names)} vectors)")
        for i, n in enumerate(self.names):
            if n.lower() == key:
                return self.data[:, i]
        raise KeyError(name)

    def resample(self, t: np.ndarray, y: np.ndarray, t0: float, span: float):
        tu = np.linspace(t0, t0 + span, N_UNIFORM, endpoint=False)
        return tu, np.interp(tu, t, y)

    def mean(self, y: np.ndarray, span: float | None = None) -> float:
        t0 = self.t[0]
        t1 = self.t[-1] if span is None else min(self.t[-1], t0 + span)
        mask = self.t <= t1 + 1e-12
        tu, yu = self.resample(self.t[mask], y[mask], t0, t1 - t0)
        return float(yu.mean())

    def window(self, y: np.ndarray, span: float = TP_WINDOW):
        t0 = self.t[0]
        t1 = min(self.t[-1], t0 + span)
        mask = self.t <= t1 + 1e-12
        return t0, self.t[mask], y[mask]

    def window_series(self, y: np.ndarray, span: float = TP_WINDOW):
        """Uniform (t, y) of the first `span` seconds of the saved record."""
        t0, tt, yy = self.window(y, span)
        return self.resample(tt, yy, t0, min(span, self.t[-1] - t0))

    def pp(self, y: np.ndarray, span: float | None = None) -> float:
        """Peak-to-peak of a trace on the same uniform grids as mean()."""
        if span is None:
            t0, t1 = self.t[0], self.t[-1]
            mask = self.t <= t1 + 1e-12
            tu, yu = self.resample(self.t[mask], y[mask], t0, t1 - t0)
            return float(yu.max() - yu.min())
        tu, yu = self.window_series(y, span)
        return float(yu.max() - yu.min())

    def waveform_stats(self, name: str) -> dict:
        y = self.channel(name)
        tu, yu = self.window_series(y, TP_WINDOW)
        return {"pp": float(yu.max() - yu.min()), "mean": float(yu.mean()),
                "max": float(yu.max()), "min": float(yu.min()),
                "full_pp": float(y.max() - y.min()),
                "full_mean": self.mean(y)}

    def harmonics(self, name: str, span: float = TP_WINDOW) -> dict:
        y = self.channel(name)
        tu, yu = self.window_series(y, span)
        spec = np.fft.rfft(yu - yu.mean()) * 2.0 / len(yu)
        b = int(round(F0 * span))
        fund = abs(spec[b])
        h = np.array([abs(spec[b * k]) / fund * 100.0 for k in range(2, 10)])
        return {"h": [float(v) for v in h],
                "total": float(np.sqrt((h ** 2).sum())),
                "odd": float(np.sqrt((h[1::2] ** 2).sum())),
                "fundamental": float(fund)}


def measure_supply(run: Run) -> dict:
    v_c1 = run.channel("v(n003)")
    v_rail = run.channel("v(q2_collector)")
    i_rs = -run.channel("i(@rs1[i])")
    i_z = -run.channel("i(@dz1[id])")
    return {
        "c1_mean": run.mean(v_c1), "c1_pp": run.pp(v_c1),
        "rail_mean": run.mean(v_rail), "rail_pp": run.pp(v_rail),
        "irs_mean": float(run.mean(i_rs) * 1e3),
        "iz_mean": float(run.mean(i_z) * 1e3),
        "chain_mean": float((run.mean(i_rs) - run.mean(i_z)) * 1e3),
        "pz_mean": float(run.mean(i_z * v_rail) * 1e3),
    }


def measure_all(run: Run) -> dict:
    out: dict = {}
    out["supply"] = measure_supply(run)
    out["waveforms"] = {name: run.waveform_stats(name) for name in
                        ("v(tp1)", "v(tp2)", "v(q2_emitter)", "v(tp4)", "v(tp5)")}
    # dc operating point: average over the complete saved window (one ripple
    # period); the ratio beta and the device currents come from the same run
    nodes = ["v(q1_base)", "v(q1_emitter)", "v(q1_collector)", "v(q2_base)",
             "v(q2_emitter)", "v(q4_base)", "v(q4_collector)", "v(q4_emitter)",
             "v(q5_base)", "v(q5_emitter)"]
    out["dc"] = {n.replace("v(", "").replace(")", ""): run.mean(run.channel(n))
                 for n in nodes}
    cur = ["i(@q1[ic])", "i(@q1[ib])", "i(@q2[ie])", "i(@q2[ib])",
           "i(@q4[ic])", "i(@q4[ib])", "i(@q4[ie])", "i(@q5[ie])", "i(@q5[ib])"]
    out["currents"] = {c.replace("i(@", "").replace(")", "").replace("[", "_")
                       .replace("]", ""): float(abs(run.mean(run.channel(c))) * 1e3)
                       for c in cur}
    for name in ("q2_emitter", "q4_collector", "q5_emitter"):
        out["dc"][name + "_4ms"] = run.waveform_stats("v(" + name + ")")["mean"]
    out["harmonics"] = {"tp3": run.harmonics("v(q2_emitter)"),
                        "tp4": run.harmonics("v(tp4)"),
                        "tp5": run.harmonics("v(tp5)")}

    # RC filter check: measured fundamental attenuation |H(1 kHz)| =
    # V1(TP4)/V1(TP3) over the four-period window
    def fundamental(name: str) -> float:
        tu, yu = run.window_series(run.channel(name), TP_WINDOW)
        spec = np.fft.rfft(yu - yu.mean()) * 2.0 / len(yu)
        return float(abs(spec[int(round(F0 * TP_WINDOW))]))

    f3, f4, f5 = (fundamental(n) for n in
                  ("v(q2_emitter)", "v(tp4)", "v(tp5)"))
    out["filter"] = {"h_sim": f4 / f3, "fund_tp3": f3, "fund_tp4": f4,
                     "fund_tp5": f5}

    # Q4 collector stress (values quoted in the report text)
    vc = run.channel("v(q4_collector)")
    ic = run.channel("i(@q4[ic])")
    vc_u = run.window_series(vc, TP_WINDOW)[1]
    ic_u = run.window_series(ic, TP_WINDOW)[1]
    out["q4"] = {"vc_min": float(vc_u.min()), "vc_max": float(vc_u.max()),
                 "ic_min_mA": float(ic_u.min() * 1e3),
                 "ic_max_mA": float(ic_u.max() * 1e3)}
    return out


def main():
    NETLIST.mkdir(exist_ok=True)
    fname, title = ("signal_generator.cir",
                    "Multi-waveform analog signal generator - complete circuit")
    cir = NETLIST / fname
    cir.write_text(netlist_text(title))
    raw = run_ngspice(cir)
    run = Run(raw)
    results: dict = {"model_cards": MODEL_CARDS, "runs": {}}
    results["runs"]["nominal"] = measure_all(run)
    print(f"nominal  {fname}  ({len(run.t)} points, "
          f"{run.t[0] * 1e3:.1f}-{run.t[-1] * 1e3:.1f} ms)")

    # netlists used only for the schematic drawing
    sch = NETLIST / "signal_generator_schematic.cir"
    sch.write_text(netlist_text("Multi-waveform analog signal generator - schematic",
                                schematic=True, tran=False))
    sup = NETLIST / "supply_schematic.cir"
    sup.write_text(netlist_text("Regulated dc supply - schematic",
                                schematic=True, supply_only=True, tran=False))

    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")

    # human-readable summary (same role as exp4's data_from_ngspice.txt)
    n = results["runs"]["nominal"]
    s = n["supply"]
    w = n["waveforms"]
    lines = [
        "Measured values from the ngspice run of the complete generator",
        "Nominal run: C1 = 470 uF, .tran 1u 3 2.99 uic",
        "",
        "SUPPLY",
        f"  C1 voltage: mean {s['c1_mean']:.3f} V, ripple {s['c1_pp']:.4f} Vpp",
        f"  rail: mean {s['rail_mean']:.3f} V, ripple {s['rail_pp']*1e3:.1f} mVpp",
        f"  I(RS1) {s['irs_mean']:.2f} mA, I(Dz1) {s['iz_mean']:.2f} mA, "
        f"chain {s['chain_mean']:.2f} mA, PZ {s['pz_mean']:.1f} mW",
        "",
        "TEST POINTS (4 ms window)",
    ]
    for name, label in (("v(tp1)", "TP1"), ("v(tp2)", "TP2"), ("v(q2_emitter)", "TP3"),
                        ("v(tp4)", "TP4"), ("v(tp5)", "TP5")):
        d = w[name]
        lines.append(f"  {label}: {d['pp']:.4f} Vpp (4 ms), mean {d['full_mean']:.4f} V "
                     f"(10 ms; 4 ms mean {d['mean']:.4f} V)")
    d = n["dc"]
    lines += ["", "DC OPERATING POINT",
              f"  Q1 B/E/C {d['q1_base']:.3f} / {d['q1_emitter']:.3f} / "
              f"{d['q1_collector']:.3f} V",
              f"  Q2 B/E {d['q2_base']:.3f} / {d['q2_emitter']:.3f} V "
              f"(4 ms {d['q2_emitter_4ms']:.3f} V)",
              f"  Q4 B/E/C {d['q4_base']:.3f} / {d['q4_emitter']:.3f} / "
              f"{d['q4_collector']:.3f} V (4 ms {d['q4_collector_4ms']:.3f} V)",
              f"  Q5 B/E {d['q5_base']:.3f} / {d['q5_emitter']:.3f} V "
              f"(4 ms {d['q5_emitter_4ms']:.3f} V)",
              f"  IC1 {n['currents']['q1_ic']:.3f} mA, "
              f"IB1 {n['currents']['q1_ib']*1e3:.1f} uA",
              f"  IE2 {n['currents']['q2_ie']:.3f} mA, IB2 {n['currents']['q2_ib']*1e3:.1f} uA",
              f"  IC4 {n['currents']['q4_ic']:.3f} mA, "
              f"IB4 {n['currents']['q4_ib']*1e3:.1f} uA",
              f"  IE5 {n['currents']['q5_ie']:.3f} mA, IB5 {n['currents']['q5_ib']*1e3:.1f} uA",
              f"  Q4 V(C) {n['q4']['vc_min']:.3f}..{n['q4']['vc_max']:.3f} V, "
              f"I(C) {n['q4']['ic_min_mA']:.3f}..{n['q4']['ic_max_mA']:.3f} mA"]
    f = n["filter"]
    lines += ["", "FILTER",
              f"  |H(1 kHz)| measured {f['h_sim']:.4f} "
              f"(fundamental TP3 {f['fund_tp3']:.4f} V, TP4 {f['fund_tp4']:.4f} V)"]
    for key, label in (("tp3", "TP3"), ("tp4", "TP4"), ("tp5", "TP5")):
        h = n["harmonics"][key]
        lines.append(f"  {label} harmonics 2-9 %: " +
                     " ".join(f"{v:.2f}" for v in h["h"]) +
                     f"  total {h['total']:.2f}  odd {h['odd']:.2f}")
    (HERE / "data_from_ngspice.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
