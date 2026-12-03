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
# Transistor model: Gummel-Poon NPN card with the experiment's specified
# current gain BF = 120.  Junction capacitances and transit time are the
# 2N3904 datasheet values so that the high-frequency response is realistic.
# --------------------------------------------------------------------------- #
MODEL = """\
.MODEL QNPN NPN(IS=1E-14 BF={bf} VAF=74.03 RB=10 RC=1
+ CJC=3.638P MJC=.3085 VJC=.75 FC=.5 CJE=4.493P MJE=.2593 VJE=.75
+ TR=239.5N TF=301.2P)"""

# Nominal design (task sheet) plus the parameter variations of task 7.
BASE = dict(vcc=12.0, r1=13e3, r2=6.8e3, rc=1e3, re=560.0,
            c1=1e-6, c2=0.82e-6, ce=100e-6, bf=120.0, rload=10e3,
            amp=2e-3, freq=2e3)

VARIANTS = {
    "nominal":   dict(),
    "no_bypass": dict(ce=None),                 # task 6: C_E removed
    "rc_1k2":    dict(rc=1.2e3),                # task 7: R_C increased
    "r2_5k6":    dict(r2=5.6e3),                # task 7: bias resistor
    "ce_10u":    dict(ce=10e-6),                # task 7: bypass capacitor
    "c1_220n":   dict(c1=0.22e-6),              # task 7: input capacitor
    "c2_100n":   dict(c2=0.1e-6),               # task 7: output capacitor
}

DESCRIPTION = {
    "nominal":   "nominal voltage-divider bias",
    "no_bypass": "emitter bypass capacitor removed",
    "rc_1k2":    "collector resistor raised to 1.2 kOhm",
    "r2_5k6":    "lower divider resistor lowered to 5.6 kOhm",
    "ce_10u":    "bypass capacitor reduced to 10 uF",
    "c1_220n":   "input coupling capacitor reduced to 0.22 uF",
    "c2_100n":   "output coupling capacitor reduced to 0.1 uF",
}


def netlist_text(name, params, analysis):
    p = dict(BASE)
    p.update(params)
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
    if p["ce"] is not None:
        lines.append(f"CE 4 0 {p['ce']:g}")
    lines += [
        f"VIN 5 0 DC 0 AC 1 SIN(0 {p['amp']:g} {p['freq']:g})",
        "Q1 2 3 4 QNPN",
        f"RLOAD 6 0 {p['rload']:g}",
        MODEL.format(bf=f"{p['bf']:g}"),
    ]
    if analysis == "op":
        lines.append(".OP")
    elif analysis == "tran":
        lines.append(".TRAN 1u 40m 0 1u")
    elif analysis == "ac":
        lines.append(".AC DEC 50 1 100Meg")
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
    # steady state: last 10 ms of the 40 ms run
    sel = t >= t[-1] - 10e-3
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

    fl = crossing(1.0, f[g.argmax()])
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
        # the un-bypassed stage settles far too slowly for a 40 ms transient,
        # so only its operating point and ac response are simulated
        analyses = ("op", "ac") if entry["params"]["ce"] is None else ("op", "tran", "ac")
        for analysis in analyses:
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