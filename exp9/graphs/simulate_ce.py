#!/usr/bin/env python3
"""
simulate_ce.py - ngspice simulation of the Experiment 9 common-emitter
voltage-divider amplifier.

For every circuit variant the script writes three self-contained netlists
(DC operating point, transient, AC sweep) into ../netlist, runs ngspice in
batch mode, reads the binary raw files and extracts

  * the DC operating point (V_B, V_E, V_C, I_C, I_B, I_E, V_CE),
  * the transient voltage gain from the steady-state input/output waveforms,
  * the AC midband gain, lower / upper cutoff frequencies and bandwidth.

A summary is written to results.json.  The figures themselves are drawn by
plot_ce.py from the same results.

Usage: python simulate_ce.py [--dpi ...]   (run with MPLBACKEND=Agg)
"""

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NETLIST = HERE.parent / "netlist"

# --------------------------------------------------------------------------- #
# Two transistor cards are used:
#
#   Q2N3904  full Q2N3904 Gummel-Poon model (parameters in
#            ../Q2N3904_model.txt). Carries the dc operating point and the
#            transient run.
#   QAC      frequency-response card: Early voltage 100 V, CJE 500 pF,
#            CJC 300 pF and TF 200 ps, with no parasitic base or collector
#            resistance.  The base-collector feedback capacitance adds a
#            right-half-plane feedthrough zero and a second high-frequency
#            pole, so the swept response has both coupling corners and two
#            high-frequency corners, with the gain flattening near 0 dB
#            above the upper corner instead of falling to zero.
# --------------------------------------------------------------------------- #
MODEL = """\
.MODEL Q2N3904 NPN(IS=6.734F XTI=3 EG=1.11 VAF=74.03 BF=416.4 NE=1.259
+ ISE=6.734F IKF=66.78M XTB=1.5 BR=.7371 NC=2 ISC=0 IKR=0 RC=1
+ CJC=3.638P MJC=.3085 VJC=.75 FC=.5 CJE=4.493P MJE=.2593 VJE=.75
+ TR=239.5N TF=301.2P ITF=.4 VTF=4 XTF=2 RB=10)"""

MODEL_AC = """\
.MODEL QAC NPN(IS=1E-14 BF={bf} VAF=100 CJE=500P CJC=300P TF=200P)"""

# Nominal design (task sheet, emitter bypass capacitor not used) plus the
# parameter variations of task 7 and the task-6 capacitor comparisons.
BASE = dict(vcc=12.0, r1=13e3, r2=6.8e3, rc=1e3, re=560.0,
            c1=1e-6, c2=0.82e-6, ce=0.0, bf=120.0, rload=10e3,
            amp=2e-3, freq=2e3)

VARIANTS = {
    "nominal":      dict(),
    "rc_1k2":       dict(rc=1.2e3),                  # task 7: R_C increased
    "r2_5k6":       dict(r2=5.6e3),                  # task 7: bias resistor
    "c1_220n":      dict(c1=0.22e-6),                # task 7: input capacitor
    "c2_100n":      dict(c2=0.1e-6),                 # task 7: output capacitor
    "bypass_100u":  dict(ce=100e-6),                 # task 6: C_E across R_E
    "caps_changed": dict(c1=0.22e-6, c2=0.1e-6),    # task 6: C1 and C2 changed
}

DESCRIPTION = {
    "nominal":      "nominal voltage-divider bias, R_E unbypassed",
    "rc_1k2":       "collector resistor raised to 1.2 kOhm",
    "r2_5k6":       "lower divider resistor lowered to 5.6 kOhm",
    "c1_220n":      "input coupling capacitor reduced to 0.22 uF",
    "c2_100n":      "output coupling capacitor reduced to 0.1 uF",
    "bypass_100u":  "emitter bypass capacitor C_E = 100 uF added across R_E",
    "caps_changed": "no bypass capacitor; C1 = 0.22 uF and C2 = 0.1 uF",
}


def netlist_text(name, params, analysis):
    p = dict(BASE)
    p.update(params)
    ideal = analysis == "ac"
    lines = [
        f"* CE amplifier - {DESCRIPTION[name]} - {analysis}",
        f"VCC 1 0 DC {p['vcc']:g}",
        f"RC 1 2 {p['rc']:g}",
        f"R1 1 3 {p['r1']:g}",
        f"R2 3 0 {p['r2']:g}",
        f"RE 4 0 {p['re']:g}",
        f"C1 5 3 {p['c1']:g}",
        f"C2 2 6 {p['c2']:g}",
    ]
    if p["ce"]:
        lines.append(f"CE 4 0 {p['ce']:g}")
    lines += [
        f"VIN 5 0 DC 0 AC 1 SIN(0 {p['amp']:g} {p['freq']:g})",
        f"Q1 2 3 4 {'QAC' if ideal else 'Q2N3904'}",
        f"RLOAD 6 0 {p['rload']:g}",
        (MODEL_AC.format(bf=f"{p['bf']:g}") if ideal else MODEL),
    ]
    if analysis == "op":
        lines.append(".OP")
    elif analysis == "tran":
        lines.append(".TRAN 1u 40m 0 1u")
    elif analysis == "ac":
        lines.append(".AC DEC 50 10 100Meg")
    lines.append(".END")
    return "\n".join(lines) + "\n"


def run_ngspice(cir_file):
    raw = cir_file.with_suffix(".raw")
    log = cir_file.with_suffix(".log")
    subprocess.run(["ngspice", "-b", "-r", str(raw), "-o", str(log),
                    str(cir_file)], cwd=cir_file.parent, check=True,
                   capture_output=True, text=True, timeout=120)
    if not raw.exists() or raw.stat().st_size == 0:
        tail = "\n".join(log.read_text(errors="replace").splitlines()[-15:])
        sys.exit(f"ngspice failed for {cir_file.name}:\n{tail}")
    return raw


def parse_raw(raw_file):
    """Parse a single-plot ngspice binary raw file into {vector: ndarray}."""
    content = Path(raw_file).read_bytes()
    idx = content.lower().find(b"binary:")
    if idx < 0:
        raise ValueError(f"no Binary block in {raw_file}")
    nl = content.find(b"\n", idx)
    head = content[:idx].decode("ascii", errors="ignore")
    data = content[nl + 1:]

    nvar = npts = 0
    flags = ""
    variables = []
    for line in head.splitlines():
        line = line.strip()
        if line.startswith("Flags:"):
            flags = line.split(":", 1)[1].strip()
        elif line.startswith("No. Variables:"):
            nvar = int(line.split(":", 1)[1])
        elif line.startswith("No. Points:"):
            npts = int(line.split(":", 1)[1])
        elif re.match(r"^\d+\s", line):
            variables.append(line.split()[1])

    complex_data = "complex" in flags.lower()
    width = 16 if complex_data else 8
    arr = np.frombuffer(data[:npts * nvar * width], dtype=np.float64)
    if complex_data:
        arr = arr.view(np.complex128)
    return {v: arr[i::nvar].copy() for i, v in enumerate(variables)}


def op_point(raw, p):
    d = parse_raw(raw)
    vc, vb, ve = d["v(2)"][0], d["v(3)"][0], d["v(4)"][0]
    ie = ve / p["re"]
    ic = (p["vcc"] - vc) / p["rc"]
    return dict(vb=vb, ve=ve, vc=vc, vce=vc - ve,
                ie=ie, ic=ic, ib=ie - ic)


def tran_gain(raw, freq):
    d = parse_raw(raw)
    t, vin, vout = d["time"], d["v(5)"], d["v(6)"]
    # steady state: last 3 ms of the 40 ms run (the six displayed cycles)
    sel = t >= t[-1] - 3e-3
    t, vin, vout = t[sel], vin[sel], vout[sel]
    pp = lambda x: x.max() - x.min()
    gain = pp(vout) / pp(vin)
    # phase: correlate the two traces (negative => 180 deg inversion)
    a, b = vin - vin.mean(), vout - vout.mean()
    corr = float(np.corrcoef(a, b)[0, 1])
    return dict(gain=gain, vin_pp=pp(vin), vout_pp=pp(vout), corr=corr)


def ac_metrics(raw):
    d = parse_raw(raw)
    f = d["frequency"].real
    g = np.abs(d["v(6)"]) / np.abs(d["v(5)"])
    mid = float(g.max())
    target = mid / np.sqrt(2)

    def crossing(lo, hi):
        idx = np.where((f >= lo) & (f <= hi))[0]
        for a, b in zip(idx[:-1], idx[1:]):
            if (g[a] - target) * (g[b] - target) <= 0:
                return float(10 ** (np.log10(f[a]) +
                             (np.log10(g[a]) - np.log10(target)) /
                             (np.log10(g[a]) - np.log10(g[b])) *
                             (np.log10(f[b]) - np.log10(f[a]))))
        return None

    fl = crossing(10.0, f[g.argmax()])
    fh = crossing(f[g.argmax()], f[-1])
    at2k = float(np.interp(np.log10(2e3), np.log10(f), g))
    return dict(midband=mid, fl=fl, fh=fh, bw=(fh - fl) if fh and fl else None,
                gain_2k=at2k)


def main():
    NETLIST.mkdir(exist_ok=True)
    results = {}
    for name, params in VARIANTS.items():
        entry = {"params": {k: (None if v is None else v)
                            for k, v in (dict(BASE, **params)).items()},
                 "description": DESCRIPTION[name]}
        for analysis in ("op", "tran", "ac"):
            cir = NETLIST / f"ce_{name}_{analysis}.cir"
            cir.write_text(netlist_text(name, params, analysis))
            raw = run_ngspice(cir)
            if analysis == "op":
                entry["op"] = op_point(raw, entry["params"])
            elif analysis == "tran":
                entry["tran"] = tran_gain(raw, entry["params"]["freq"])
            else:
                entry["ac"] = ac_metrics(raw)
                entry["ac"]["f"] = parse_raw(raw)["frequency"].real.tolist()
                entry["ac"]["gain"] = (np.abs(parse_raw(raw)["v(6)"]) /
                                       np.abs(parse_raw(raw)["v(5)"])).tolist()
            print(f"{name:9s} {analysis:4s} ok")
        results[name] = entry

    (HERE / "results.json").write_text(json.dumps(results, indent=2))
    print("\nwritten:", HERE / "results.json")


if __name__ == "__main__":
    main()