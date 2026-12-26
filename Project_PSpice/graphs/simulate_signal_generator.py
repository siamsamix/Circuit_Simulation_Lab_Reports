#!/usr/bin/env python3
"""
simulate_signal_generator.py - ngspice simulations of the Multi-Waveform
Analog Signal Generator project (EEE 2102).

The script writes the PSpice-style .cir netlists into ../netlist:
  signal_generator.cir            complete circuit, design value C1 = 470 uF
  signal_generator_c1_100u.cir    complete circuit, C1 = 100 uF (parameter study)
  signal_generator_c1_1000u.cir   complete circuit, C1 = 1000 uF (parameter study)
  signal_generator_schematic.cir  same circuit without the hidden simulation
                                  parasitics, used by schematics/create.py
  supply_schematic.cir            supply section only, used by create.py

Every transient run uses the same analysis as the project report:
  .tran 1u 3 2.99 uic
so the last 10 ms of the settled waveform (one 100 Hz ripple period and ten
1 kHz signal periods) is saved; the 3 s run lets the 0.5 s base-bias coupling
time constant of the output stage settle completely.

The script reads the ngspice raw files back, measures every value that the
report quotes (supply, five test points, dc operating point, ladder taps,
harmonics, C1 sweep) and writes them to results.json and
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
#   D1N4148  D     (line 457)
#   D1N4002  D     (line 466)
#   D1N750   D, 4.7 V zener (line 438)
# The eval.lib zener set contains only the 4.7 V 1N750, so the regulated rail
# and the whole signal chain are designed for that rail.
MODEL_CARDS = [
    ".model Q2N2222 NPN(Is=14.34f Xti=3 Eg=1.11 Vaf=74.03 Bf=255.9 Ne=1.307",
    "+ Ise=14.34f Ikf=.2847 Xtb=1.5 Br=6.092 Nc=2 Isc=0 Ikr=0 Rc=1",
    "+ Cjc=7.306p Mjc=.3416 Vjc=.75 Fc=.5 Cje=22.01p Mje=.377 Vje=.75",
    "+ Tr=46.91n Tf=411.1p Itf=.6 Vtf=1.7 Xtf=3 Rb=10)",
    ".model D1N4148 D(Is=2.682n N=1.836 Rs=.5664 Ikf=44.17m Xti=3 Eg=1.11 Cjo=4p",
    "+ M=.3333 Vj=.5 Fc=.5 Isr=1.565n Nr=2 Bv=100 Ibv=100u Tt=11.54n)",
    ".MODEL D1N4002 D (IS=14.11E-9 N=1.984 RS=33.89E-3 IKF=94.81 XTI=3",
    "+ EG=1.110 CJO=51.17E-12 M=.2762 VJ=.3905 FC=.5 ISR=100.0E-12",
    "+ NR=2 BV=100.1 IBV=10 TT=4.761E-6)",
    ".model D1N750 D(Is=880.5E-18 Rs=.25 Ikf=0 N=1 Xti=3 Eg=1.11 Cjo=175p M=.5516",
    "+ Vj=.75 Fc=.5 Isr=1.859n Nr=2 Bv=4.7 Ibv=20.245m Nbv=1.6989",
    "+ Ibvl=1.9556m Nbvl=14.976 Tbv1=-21.277u)",
]

# Complete circuit.  The source V1 (0..10 V pulse) and V7 (-5 V) form the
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
    "RE1 Q1_emitter N006 330",
    "RE2 N006 0 470",
    "CE N006 0 100u",
    "RB3 Q2_collector Q2_base 27k",
    "RB4 Q2_base 0 33k",
    "C5 Q2_base Q1_collector 10u",
    "Q2 Q2_collector Q2_base Q2_emitter 0 Q2N2222",
    "RE3 Q2_emitter 0 2k",
    "R10 N010 TP4 6.2k",
    "R11 TP4 N011 6.2k",
    "D1 N014 N011 D1N4148",
    "D2 N010 N016 D1N4148",
    "R12 N009 TP4 910",
    "D3 N009 N013 D1N4148",
    "D4 N017 N012 D1N4148",
    "R13 TP4 N012 910",
    "RB5 Q2_collector Q3_base 100k",
    "RB6 Q3_base 0 100k",
    "C10 Q3_base TP4 10u",
    "Q3 Q2_collector Q3_base Q3_emitter 0 Q2N2222",
    "RE4 Q3_emitter 0 1.8k",
    "Cout TP5 Q3_emitter 10u",
    "RLoad TP5 0 10k",
    "V7 N007 0 -5",
    "R18 TP4 N008 2.2k",
    "Csh N008 Q2_emitter 10u",
    "Rref TP4 N015 100k",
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
    "RT1 Q2_collector N013 1.6k",
    "RT2 N013 N014 180",
    "RT3 N014 N015 39",
    "RT4 N015 N016 39",
    "RT5 N016 N017 180",
    "RT6 N017 0 1.6k",
    "C3 N013 0 10u",
    "C6 N014 0 10u",
    "C7 N016 0 10u",
    "C8 N017 0 10u",
    "C9 N015 0 10u",
]

SUPPLY_PARTS = ["V9", "L1", "L2", "L3", "D5", "D6", "C1", "RS1", "Dz1", "C2"]

# Measurement definitions
SAVE_WINDOW = 10e-3      # last 10 ms of the 500 ms run
TP_WINDOW = 4e-3         # four 1 kHz periods shown in the test-point figures
F0 = 1000.0              # signal fundamental, Hz
N_UNIFORM = 4000         # uniform resampling points for averages and FFT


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
             "v(q2_emitter)", "v(q3_base)", "v(q3_emitter)"]
    out["dc"] = {n.replace("v(", "").replace(")", ""): run.mean(run.channel(n))
                 for n in nodes}
    cur = ["i(@q1[ic])", "i(@q1[ib])", "i(@q2[ie])", "i(@q2[ib])",
           "i(@q3[ie])", "i(@q3[ib])"]
    out["currents"] = {c.replace("i(@", "").replace(")", "").replace("[", "_")
                       .replace("]", ""): float(abs(run.mean(run.channel(c))) * 1e3)
                       for c in cur}
    for name in ("q2_emitter", "q3_emitter", "q1_collector"):
        out["dc"][name + "_4ms"] = run.waveform_stats("v(" + name + ")")["mean"]
    # ladder taps and ladder current (top resistor RT1)
    taps = ["v(n013)", "v(n014)", "v(n015)", "v(n016)", "v(n017)"]
    out["ladder"] = {
        "taps": [run.mean(run.channel(n)) for n in taps],
        "current_mA": float(run.mean(run.channel("i(@rt1[i])")) * 1e3),
    }
    out["harmonics"] = {"tp3": run.harmonics("v(q2_emitter)"),
                        "tp5": run.harmonics("v(tp5)")}
    return out


def main():
    NETLIST.mkdir(exist_ok=True)
    jobs = {
        "nominal": ("signal_generator.cir",
                    "Multi-waveform analog signal generator - complete circuit", "470u", False, False),
        "c1_100u": ("signal_generator_c1_100u.cir",
                    "Signal generator - complete circuit, C1 = 100 uF", "100u", False, False),
        "c1_1000u": ("signal_generator_c1_1000u.cir",
                     "Signal generator - complete circuit, C1 = 1000 uF", "1000u", False, False),
    }
    results: dict = {"model_cards": MODEL_CARDS, "runs": {}}

    for key, (fname, title, c1, schematic, supply_only) in jobs.items():
        cir = NETLIST / fname
        cir.write_text(netlist_text(title, c1=c1, schematic=schematic,
                                    supply_only=supply_only))
        raw = run_ngspice(cir)
        run = Run(raw)
        results["runs"][key] = measure_all(run)
        print(f"{key:8s} {fname}  ({len(run.t)} points, "
              f"{run.t[0] * 1e3:.1f}-{run.t[-1] * 1e3:.1f} ms)")

    # netlists used only for the schematic drawing
    sch = NETLIST / "signal_generator_schematic.cir"
    sch.write_text(netlist_text("Multi-waveform analog signal generator - schematic",
                                schematic=True, tran=False))
    sup = NETLIST / "supply_schematic.cir"
    sup.write_text(netlist_text("Regulated dc supply - schematic",
                                schematic=True, supply_only=True, tran=False))

    # supply-only nominal/1000u summaries from the runs
    results["c1_sweep"] = {
        "100u": results["runs"]["c1_100u"]["supply"],
        "470u": results["runs"]["nominal"]["supply"],
        "1000u": results["runs"]["c1_1000u"]["supply"],
    }

    (HERE / "results.json").write_text(json.dumps(results, indent=2) + "\n")

    # human-readable summary (same role as exp4's data_from_ngspice.txt)
    n = results["runs"]["nominal"]
    s = n["supply"]
    w = n["waveforms"]
    lines = [
        "Measured values from the ngspice runs of the complete generator",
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
              f"  Q2 E {d['q2_emitter']:.3f} V (4 ms {d['q2_emitter_4ms']:.3f} V)",
              f"  Q3 E {d['q3_emitter']:.3f} V (4 ms {d['q3_emitter_4ms']:.3f} V)",
              f"  Q1 C {d['q1_collector']:.3f} V (4 ms {d['q1_collector_4ms']:.3f} V)",
              f"  IC1 {n['currents']['q1_ic']:.3f} mA, "
              f"IB1 {n['currents']['q1_ib']*1e3:.1f} uA",
              f"  IE2 {n['currents']['q2_ie']:.3f} mA, IB2 {n['currents']['q2_ib']*1e3:.1f} uA",
              f"  IE3 {n['currents']['q3_ie']:.3f} mA, IB3 {n['currents']['q3_ib']*1e3:.1f} uA"]
    t = n["ladder"]
    lines += ["", "LADDER",
              "  taps " + " / ".join(f"{v:.3f}" for v in t["taps"]) + " V",
              f"  ladder current {t['current_mA']:.3f} mA"]
    for key, label in (("tp3", "TP3"), ("tp5", "TP5")):
        h = n["harmonics"][key]
        lines.append(f"  {label} harmonics 2-9 %: " +
                     " ".join(f"{v:.2f}" for v in h["h"]) +
                     f"  total {h['total']:.2f}  odd {h['odd']:.2f}")
    lines += ["", "C1 SWEEP"]
    for k in ("100u", "470u", "1000u"):
        v = results["c1_sweep"][k]
        lines.append(f"  {k}: C1 {v['c1_mean']:.2f} V / {v['c1_pp']:.3f} Vpp, "
                     f"rail {v['rail_mean']:.2f} V / {v['rail_pp']*1e3:.1f} mVpp, "
                     f"IZ {v['iz_mean']:.1f} mA, PZ {v['pz_mean']:.0f} mW")
    (HERE / "data_from_ngspice.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
