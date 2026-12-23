#!/usr/bin/env python3
"""
simulate_tuned.py - ngspice simulation of the Experiment 10 common-emitter
L-C-R parallel tuned amplifier.

For the nominal circuit the script writes two netlists into ../netlist:
  tuned_nominal_op.cir   DC operating point
  tuned_nominal_ac.cir   AC sweep, 10 kHz to 1 GHz, 100 points/decade
and four AC-variation netlists that change the tank damping resistor
(Rt = 1 kOhm, 4.7 kOhm) or the tank capacitor (C1 = 100 pF, 150 pF).

Every sweep is read back from the ngspice raw file.  The script extracts the
peak output voltage and its frequency, the two half-power (-3 dB) frequencies
by log-frequency interpolation, the bandwidth, and Q = f0 / BW.  A summary is
written to results.json; plot_tuned.py draws all figures from the same data.

Usage: /usr/bin/python3 simulate_tuned.py
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NETLIST = HERE.parent / "netlist"

MODEL = """\
.MODEL Q2N2222 NPN(IS=14.34F XTI=3 EG=1.11 VAF=74.03 BF=255.9 NE=1.307
+ ISE=14.34F IKF=.2847 XTB=1.5 BR=6.092 NC=2 ISC=0 IKR=0
+ RC=1 CJC=7.306P MJC=.3416 VJC=.75 FC=.5
+ CJE=22.01P MJE=.377 VJE=.75 TR=46.91N TF=411.1P
+ ITF=.6 VTF=1.7 XTF=3 RB=10)"""

BASE = dict(vcc=12.0, rb1=47e3, rb2=10e3, rc=10.0, re=560.0,
            rt=2.2e3, rl=100e3, l1=200e-6, c1=120e-12,
            cin=1e-6, cout=10e-6, ce=10e-6, vac=0.5)

VARIANTS = {
    "nominal": dict(),
    "rt_1k":   dict(rt=1.0e3),
    "rt_4k7":  dict(rt=4.7e3),
    "c1_100p": dict(c1=100e-12),
    "c1_150p": dict(c1=150e-12),
}

DESCRIPTION = {
    "nominal": "nominal tank Rt = 2.2 kOhm, C1 = 120 pF",
    "rt_1k":   "tank damping resistor lowered to 1 kOhm",
    "rt_4k7":  "tank damping resistor raised to 4.7 kOhm",
    "c1_100p": "tank capacitor lowered to 100 pF",
    "c1_150p": "tank capacitor raised to 150 pF",
}


def eng(v):
    """Engineering-suffix formatting so the netlists match the report listing."""
    if abs(v) >= 1e6:
        return f"{v / 1e6:g}Meg"
    if abs(v) >= 1e3:
        return f"{v / 1e3:g}k"
    if abs(v) >= 1 or v == 0:
        return f"{v:g}"
    if abs(v) >= 0.01:
        return f"{v:g}"
    for scale, suf in ((1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p")):
        if abs(v) >= scale * 0.999:
            return f"{v / scale:g}{suf}"
    return f"{v:g}"


def netlist_text(name, params, analysis):
    p = dict(BASE)
    p.update(params)
    lines = [
        f"* CE tuned amplifier - {DESCRIPTION[name]} - {analysis}",
        f"VCC 1 0 DC {eng(p['vcc'])}",
        f"RB1 1 2 {eng(p['rb1'])}",
        f"RB2 2 0 {eng(p['rb2'])}",
        f"RC 3 4 {eng(p['rc'])}",
        f"RT 4 1 {eng(p['rt'])}",
        f"L1 4 1 {eng(p['l1'])}",
        f"C1 4 1 {eng(p['c1'])}",
        f"CIN 5 2 {eng(p['cin'])}",
        f"COUT 3 6 {eng(p['cout'])}",
        f"RL 6 0 {eng(p['rl'])}",
        f"VS 5 0 DC 0 AC {eng(p['vac'])}",
        "Q1 3 2 7 0 Q2N2222",
        f"RE 7 0 {eng(p['re'])}",
        f"CE 7 0 {eng(p['ce'])}",
        MODEL,
    ]
    if analysis == "op":
        lines.append(".OP")
    elif analysis == "ac":
        lines.append(".AC DEC 100 10k 1G")
    elif analysis == "schematic":
        lines.append(".AC DEC 100 10k 1G")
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
    vb, vc, ve = float(d["v(2)"][0]), float(d["v(3)"][0]), float(d["v(7)"][0])
    ic = abs(float(d["i(l1)"][0]))
    ie = ve / p["re"]
    return dict(vb=vb, ve=ve, vc=vc, vce=vc - ve,
                ic=ic, ie=ie, ib=ie - ic)


def ac_metrics(f, vout, vin):
    i_pk = int(np.argmax(vout))
    peak = float(vout[i_pk])
    target = peak / np.sqrt(2.0)

    def crossing(lo, hi):
        sel = np.where((f >= lo) & (f <= hi))[0]
        for a, b in zip(sel[:-1], sel[1:]):
            if (vout[a] - target) * (vout[b] - target) <= 0:
                lf = (np.log10(f[a]) +
                      (np.log10(vout[a]) - np.log10(target)) /
                      (np.log10(vout[a]) - np.log10(vout[b])) *
                      (np.log10(f[b]) - np.log10(f[a])))
                return float(10 ** lf)
        return None

    fl = crossing(f[0], f[i_pk])
    fh = crossing(f[i_pk], f[-1])
    bw = fh - fl
    return dict(f0=float(f[i_pk]), vout_peak=peak,
                gain_peak=peak / float(vin[i_pk]),
                f1=fl, f2=fh, bw=bw, q=float(f[i_pk]) / bw,
                vout_at_10k=float(vout[0]),
                vout_at_1g=float(vout[-1]))


def main():
    NETLIST.mkdir(exist_ok=True)
    results = {}
    for name, params in VARIANTS.items():
        p = dict(BASE)
        p.update(params)
        entry = {"params": p, "description": DESCRIPTION[name]}

        if name == "nominal":
            cir = NETLIST / "tuned_nominal_op.cir"
            cir.write_text(netlist_text(name, params, "op"))
            raw = run_ngspice(cir)
            entry["op"] = op_point(raw, p)
            print(f"{name:9s} op   ok")

        cir = NETLIST / f"tuned_{name}_ac.cir"
        if name == "nominal":
            cir = NETLIST / "tuned_nominal_ac.cir"
        cir.write_text(netlist_text(name, params, "ac"))
        raw = run_ngspice(cir)
        d = parse_raw(raw)
        f = d["frequency"].real
        vout = np.abs(d["v(6)"])
        vin = np.abs(d["v(5)"])
        entry["ac"] = ac_metrics(f, vout, vin)
        entry["ac"]["f"] = f.tolist()
        entry["ac"]["vout"] = vout.tolist()
        print(f"{name:9s} ac   ok   "
              f"f0={entry['ac']['f0']/1e6:.4f} MHz  "
              f"BW={entry['ac']['bw']/1e3:.1f} kHz  "
              f"Q={entry['ac']['q']:.3f}")
        results[name] = entry

    # The schematic capture reads its values from a netlist in the same
    # format as the AC run.
    schem = NETLIST / "tuned_nominal_schematic.cir"
    schem.write_text(netlist_text("nominal", dict(), "schematic"))

    (HERE / "results.json").write_text(json.dumps(results, indent=2))
    print("\nwritten:", HERE / "results.json")


if __name__ == "__main__":
    main()
