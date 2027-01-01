#!/usr/bin/env python3
r"""What-if studies for the full_alt theory book.

    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 fa_variants.py [--only NAME ...]

Netlists the current full_alt.asc, applies one change at a time (a component
value, a deleted part, the source, a simulator option), re-runs the circuit
with LTspice (Wine) and measures it with fa_measure.measure.  Unless a variant
is about the simulation itself, the run is the settled one (.tran 0 1.5 1.49
uic, last 10 ms saved) so that the differences are physical and not remnants
of the start-up transient.  Results go to variants.json next to this file.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from fa_measure import CURRENT_NODES, measure
from fa_raw import Run, ltspice_netlist, ltspice_run, scratch_dir

HERE = Path(__file__).resolve().parent
ASC = HERE.parent.parent / "ltspice_data" / "full_alt.asc"
OUT = HERE / "variants.json"
SETTLED = ".tran 0 1.5 1.49 uic"
REPORT = ".tran 0 500m 490m uic"
Q_LINES = {"Q1 N007 N009 N010 0 2N2222", "Q2 +12Vrail N008 TP3 0 2N2222",
           "Q4 N012 N015 N016 0 2N2222", "Q5 +12Vrail N013 N014 0 2N2222"}
BJT = ("NPN(IS=1E-14 VAF=100 BF={bf} IKF=0.3 XTB=1.5 BR=3 CJC=8E-12 CJE=25E-12 "
       "TR=100E-9 TF=400E-12 ITF=1 VTF=2 XTF=3 RB=10 RC=.3 RE=.2)")


def bf_variant(bf: int) -> dict:
    """All four transistors use a copy of the 2N2222 card with BF = bf."""
    subs = [(q, q.replace("2N2222", f"Q2N2222_B{bf}")) for q in sorted(Q_LINES)]
    return {"subs": subs, "adds": [f".model Q2N2222_B{bf} {BJT.format(bf=bf)}"]}


def model_variant(name: str, label: str, bf: int = 200, vaf: float = 100.0, extra_subs=()) -> dict:
    """All four transistors use a copy of the 2N2222 card with BF and VAF changed."""
    card = BJT.format(bf=bf).replace("VAF=100", f"VAF={vaf:g}")
    tag = f"Q2N2222_{name}"
    subs = [(q, q.replace("2N2222", tag)) for q in sorted(Q_LINES)]
    return {"name": name, "label": label, "subs": subs + list(extra_subs),
            "adds": [f".model {tag} {card}"]}


VARIANTS: list[dict] = [
    # ---- baseline rows --------------------------------------------------
    dict(name="base_report", tran=REPORT, label="the report's run (.tran 0 500m 490m uic)"),
    dict(name="base_settled", tran=SETTLED, label="settled run (1.5 s)"),
    # ---- Q4 bias / headroom --------------------------------------------
    dict(name="rc2_1k5", subs=[("RC2 ", "RC2 +12Vrail N012 1.5k")], label="RC2 = 1.5k"),
    dict(name="rc2_1k8", subs=[("RC2 ", "RC2 +12Vrail N012 1.8k")], label="RC2 = 1.8k"),
    dict(name="rc2_2k2", subs=[("RC2 ", "RC2 +12Vrail N012 2.2k")], label="RC2 = 2.2k"),
    dict(name="re5_100", subs=[("RE5 ", "RE5 N016 N017 100")], label="RE5 = 100 ohm"),
    dict(name="re5_220", subs=[("RE5 ", "RE5 N016 N017 220")], label="RE5 = 220 ohm"),
    dict(name="re5_220_rc2_1k5", subs=[("RE5 ", "RE5 N016 N017 220"), ("RC2 ", "RC2 +12Vrail N012 1.5k")],
         label="RE5 = 220 ohm and RC2 = 1.5k"),
    dict(name="re5_220_rc2_2k2", subs=[("RE5 ", "RE5 N016 N017 220"), ("RC2 ", "RC2 +12Vrail N012 2.2k")],
         label="RE5 = 220 ohm and RC2 = 2.2k"),
    # ---- low-pass filter --------------------------------------------------
    dict(name="r1_560", subs=[("R1 ", "R1 sin_wave amplified_triangular_wave 560")], label="R1 = 560 ohm (fc = 605 Hz)"),
    dict(name="r1_1k", subs=[("R1 ", "R1 sin_wave amplified_triangular_wave 1k")], label="R1 = 1k (fc = 339 Hz)"),
    dict(name="r1_3k3", subs=[("R1 ", "R1 sin_wave amplified_triangular_wave 3.3k")], label="R1 = 3.3k (fc = 103 Hz)"),
    dict(name="c3_220n", subs=[("C3 ", "C3 sin_wave 0 220n")], label="C3 = 220 nF (fc = 362 Hz)"),
    dict(name="c3_1u", subs=[("C3 ", "C3 sin_wave 0 1µ")], label="C3 = 1 uF (fc = 79.6 Hz)"),
    dict(name="rc2_section", subs=[("C6 ", "C6 N015 sin2 10µ")],
         adds=["R2 sin_wave sin2 2k", "C8 sin2 0 470n"],
         nodes={"tp4b": "V(sin2)"}, label="second RC section (2k, 470 nF)"),
    dict(name="rc2_section_re5_27", subs=[("C6 ", "C6 N015 sin2 10µ"), ("RE5 ", "RE5 N016 N017 27")],
         adds=["R2 sin_wave sin2 2k", "C8 sin2 0 470n"],
         nodes={"tp4b": "V(sin2)"}, label="second RC section with RE5 = 27 ohm (Q4 gain raised to about 25)"),
    # ---- load at the output -----------------------------------------------
    dict(name="load1meg", adds=["RL amplified_sin_wave 0 1Meg"], label="1 MOhm load (an oscilloscope probe)"),
    dict(name="load10k", adds=["RL amplified_sin_wave 0 10k"], label="10 kOhm load"),
    dict(name="load1k", adds=["RL amplified_sin_wave 0 1k"], label="1 kOhm load"),
    dict(name="no_q5_load10k", subs=[("Csh1 ", "Csh1 amplified_sin_wave N012 10µ")], adds=["RL amplified_sin_wave 0 10k"],
         label="Q5 removed from the path, 10 kOhm load (Q4 drives the load through Csh1)"),
    # ---- supply ------------------------------------------------------------
    dict(name="c1_100u", subs=[("C1 ", "C1 N003 0 100µ")], label="C1 = 100 uF"),
    dict(name="c1_1000u", subs=[("C1 ", "C1 N003 0 1000µ")], label="C1 = 1000 uF"),
    dict(name="c2_470u", subs=[("C2 ", "C2 +12Vrail 0 470µ")], label="C2 = 470 uF"),
    dict(name="c1_1000u_c2_470u", subs=[("C1 ", "C1 N003 0 1000µ"), ("C2 ", "C2 +12Vrail 0 470µ")], label="C1 = 1000 uF and C2 = 470 uF"),
    dict(name="no_c2", removes=["C2 "], label="C2 removed"),
    dict(name="no_zener", removes=["Dz1 "], label="Zener removed"),
    dict(name="rs_47", subs=[("RS1 ", "RS1 +12Vrail N003 47")], label="RS1 = 47 ohm"),
    dict(name="rs_220", subs=[("RS1 ", "RS1 +12Vrail N003 220")], label="RS1 = 220 ohm"),
    dict(name="vm_280", subs=[("V9 ", "V9 N001 N004 SINE(0 280 50)")], label="mains 10 % low (Vm = 280 V)"),
    dict(name="vm_342", subs=[("V9 ", "V9 N001 N004 SINE(0 342.24 50)")], label="mains 10 % high (Vm = 342 V)"),
    dict(name="mains_60hz", subs=[("V9 ", "V9 N001 N004 SINE(0 311.13 60)")], label="60 Hz mains"),
    dict(name="no_d6", removes=["D6 "], label="D6 removed (half-wave rectifier)"),
    dict(name="no_d6_20ms", tran=".tran 0 1.5 1.48 uic", removes=["D6 "], label="half-wave rectifier, 20 ms window (one 50 Hz ripple period)"),
    dict(name="c1_47u", subs=[("C1 ", "C1 N003 0 47µ")], label="C1 = 47 uF"),
    dict(name="c1_10u", subs=[("C1 ", "C1 N003 0 10µ")], label="C1 = 10 uF"),
    dict(name="rs_1k", subs=[("RS1 ", "RS1 +12Vrail N003 1k")], label="RS1 = 1 kOhm"),
    dict(name="vm_242", subs=[("V9 ", "V9 N001 N004 SINE(0 242.3 50)")], label="mains 22 % low (Vm = 242 V, i.e. 0.7787 of 311.13 V)"),
    # ---- source ------------------------------------------------------------
    dict(name="f500", subs=[("V1 ", "V1 TP1 N006 PULSE(0 10 0 1n 1n 1m 2m)")], f0=500.0, label="500 Hz square wave"),
    dict(name="f2k", subs=[("V1 ", "V1 TP1 N006 PULSE(0 10 0 1n 1n 250u 500u)")], f0=2000.0, label="2 kHz square wave"),
    dict(name="f5k", subs=[("V1 ", "V1 TP1 N006 PULSE(0 10 0 1n 1n 100u 200u)")], f0=5000.0, label="5 kHz square wave"),
    dict(name="f200", subs=[("V1 ", "V1 TP1 N006 PULSE(0 10 0 1n 1n 2.5m 5m)")], f0=200.0, label="200 Hz square wave"),
    dict(name="amp_5", subs=[("V1 ", "V1 TP1 N006 PULSE(0 5 0 1n 1n .5m 1m)"), ("V7 ", "V7 N006 0 -2.5")], label="5 Vpp input"),
    dict(name="amp_20", subs=[("V1 ", "V1 TP1 N006 PULSE(0 20 0 1n 1n .5m 1m)"), ("V7 ", "V7 N006 0 -10")], label="20 Vpp input"),
    dict(name="duty40", subs=[("V1 ", "V1 TP1 N006 PULSE(0 10 0 1n 1n 400u 1m)")], label="40 % duty cycle"),
    dict(name="edges_10u", subs=[("V1 ", "V1 TP1 N006 PULSE(0 10 0 10u 10u 480u 1m)")], label="10 us rise and fall times"),
    # ---- transistors -------------------------------------------------------
    dict(name="bf50", **bf_variant(50), label="transistor model with BF = 50"),
    dict(name="bf100", **bf_variant(100), label="transistor model with BF = 100 (the datasheet value)"),
    dict(name="bf400", **bf_variant(400), label="transistor model with BF = 400"),
    dict(name="temp_m20", adds=[".temp -20"], label="temperature -20 degC"),
    dict(name="temp_100", adds=[".temp 100"], label="temperature 100 degC"),
    dict(**model_variant("vaf1e6", "transistor model with VAF = 1e6 V (no Early effect)", vaf=1e6)),
    dict(**model_variant("vaf50", "transistor model with VAF = 50 V (strong Early effect)", vaf=50)),
    dict(**model_variant("vaf1e6_re5_220", "no Early effect and RE5 = 220 ohm", vaf=1e6,
                         extra_subs=[("RE5 ", "RE5 N016 N017 220")])),
    dict(**model_variant("bf100_vaf1e6", "BF = 100 and no Early effect", bf=100, vaf=1e6)),
    # ---- what each part does ----------------------------------------------
    dict(name="no_ce", removes=["CE "], label="CE removed (Q1 emitter not bypassed)"),
    dict(name="no_ce1", removes=["CE1 "], label="CE1 removed (Q4 emitter not bypassed)"),
    dict(name="re1_0", subs=[("RE1 ", "RE1 N010 N011 1m")], label="RE1 shorted (no degeneration in Q1)"),
    dict(name="no_q2", subs=[("Csh ", "Csh amplified_triangular_wave N007 10µ")], label="Q2 bypassed (the filter is fed from Q1's collector)"),
    dict(name="rc1_1k", subs=[("RC1 ", "RC1 +12Vrail N007 1k")], label="RC1 = 1k"),
    dict(name="rc1_4k7", subs=[("RC1 ", "RC1 +12Vrail N007 4.7k")], label="RC1 = 4.7k"),
    # ---- the simulation itself ---------------------------------------------
    dict(name="step5u", tran=".tran 0 1.5 1.49 5u uic", label="settled run, maximum step 5 us"),
    dict(name="gear", tran=SETTLED, adds=[".options method=gear"], label="settled run, Gear integration"),
    dict(name="nopuic", tran=".tran 0 1.5 1.49", label="settled run without uic"),
    dict(name="step1u", tran=".tran 0 1.5 1.49 1u uic", label="settled run, maximum step 1 us"),
    dict(name="stop_50m", tran=".tran 0 50m 40m uic", label="run stopped at 50 ms"),
    dict(name="stop_100m", tran=".tran 0 100m 90m uic", label="run stopped at 100 ms"),
    dict(name="stop_200m", tran=".tran 0 200m 190m uic", label="run stopped at 200 ms"),
    dict(name="stop_300m", tran=".tran 0 300m 290m uic", label="run stopped at 300 ms"),
    dict(name="stop_700m", tran=".tran 0 700m 690m uic", label="run stopped at 700 ms"),
    dict(name="stop_1s", tran=".tran 0 1 990m uic", label="run stopped at 1 s"),
    dict(name="stop_3s", tran=".tran 0 3 2.99 uic", label="run stopped at 3 s"),
    dict(name="startup", tran=".tran 0 1.5 0 100u uic", label="whole start-up (for the settling figure)"),
]


def build_net(base: list[str], v: dict) -> list[str]:
    lines = [l for l in base if not any(l.startswith(r) for r in v.get("removes", []))]
    for old, new in v.get("subs", []):
        idx = [i for i, l in enumerate(lines) if l.startswith(old)]
        if len(idx) != 1:
            raise RuntimeError(f"{v['name']}: prefix {old!r} matched {len(idx)} lines")
        lines[idx[0]] = new
    idx = [i for i, l in enumerate(lines) if l.startswith(".tran")]
    lines[idx[0]] = v.get("tran", SETTLED)
    idx = lines.index(".backanno")
    lines[idx:idx] = v.get("adds", [])
    # the first line of a netlist is always its title: without one, LTspice
    # silently drops the first component line and renumbers every node
    return [f"* full_alt what-if: {v['name']} ({v['label']})"] + lines


def summary(name: str, m: dict) -> dict:
    s, d, g, sig = m["supply"], m["dc"], m["gain"], m["signal"]
    out = {
        "rail": s["rail"]["mean"], "rail_pp_mv": s["rail"]["pp"] * 1e3, "c1": s["c1"]["mean"],
        "c1_pp": s["c1"]["pp"], "iz_ma": s["iz_mean"], "irs_ma": s["irs_mean"], "pz_mw": s["pz_mw"],
        "i_chain_ma": s["chain_mean"],
        "tp1_pp": sig["tp1"]["pp"], "tp2_pp": sig["tp2"]["pp"],
        "tp3_pp": sig["tp3"]["pp"], "tp3_thd": sig["tp3"]["thd"],
        "tp4_pp": sig["tp4"]["pp"], "tp4_thd": sig["tp4"]["thd"],
        "out_pp": sig["out"]["pp"], "out_mean": sig["out"]["mean"], "out_thd": sig["out"]["thd"],
        "out_h2": sig["out"]["h"][0], "out_h3": sig["out"]["h"][1], "out_h5": sig["out"]["h"][3],
        "av1": g["q1_ce"]["mag"], "av4": g["q4_ce"]["mag"], "h_filter": g["rc_filter"]["mag"],
        "q1_vc": d["q1"].get("vc4"), "q1_ic_ma": d["q1"]["ic4_ma"], "q1_ic_min": d["q1"]["ic_min"],
        "q4_vc": d["q4"].get("vc4"), "q4_ic_ma": d["q4"]["ic4_ma"], "q4_ic_min": d["q4"]["ic_min"],
        "q4_vc_max": d["q4"]["vc_max"], "q2_ve": d["q2"]["ve4"], "q5_ve": d["q5"]["ve4"],
        "icc_ma": d["rail_sum_ma"], "beta1": d["q1"]["beta"],
    }
    if "tp4b" in sig:
        out["tp4b_pp"] = sig["tp4b"]["pp"]
        out["tp4b_thd"] = sig["tp4b"]["thd"]
    return out


COLUMNS = [("rail", "{:.4f}"), ("rail_pp_mv", "{:.1f}"), ("c1", "{:.3f}"), ("iz_ma", "{:.2f}"),
           ("tp2_pp", "{:.4f}"), ("tp3_pp", "{:.3f}"), ("tp3_thd", "{:.2f}"),
           ("tp4_pp", "{:.4f}"), ("tp4_thd", "{:.2f}"),
           ("q4_vc", "{:.3f}"), ("q4_ic_ma", "{:.3f}"), ("q4_ic_min", "{:.3f}"),
           ("out_pp", "{:.4f}"), ("out_thd", "{:.2f}"), ("out_h2", "{:.2f}"), ("out_h3", "{:.2f}"),
           ("av1", "{:.2f}"), ("av4", "{:.2f}"), ("icc_ma", "{:.2f}")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="run only these variants")
    args = ap.parse_args()

    work = scratch_dir("full_alt_variants")
    base_net = ltspice_netlist(ASC, work)
    base = [l for l in base_net.read_text(encoding="utf-8").replace("\r", "").splitlines()
            if l and not l.startswith("*")]

    results: dict = {}
    if OUT.exists():
        results = json.loads(OUT.read_text())
    for v in VARIANTS:
        name = v["name"]
        if args.only and name not in args.only:
            continue
        d = work / name
        d.mkdir(exist_ok=True)
        net = d / "v.net"
        net.write_text("\n".join(build_net(base, v)) + "\n", encoding="utf-8")
        t0 = time.time()
        raw, log = ltspice_run(net)
        nodes = dict(CURRENT_NODES)
        nodes.update(v.get("nodes", {}))
        run = Run.from_file(raw, nodes, f0=v.get("f0", 1000.0))
        m = measure(run)
        s = summary(name, m)
        s["label"] = v["label"]
        s["seconds"] = round(time.time() - t0, 1)
        s["log"] = [l.strip() for l in log.splitlines() if "WARN" in l.upper() or "Error" in l]
        results[name] = {"summary": s, "measure": m}
        OUT.write_text(json.dumps(results, indent=1))
        print(f"{name:20s} " + " ".join(fmt.format(s[c]) for c, fmt in COLUMNS) + f"  [{s['seconds']} s]", flush=True)
    print("\nheader:", " ".join(c for c, _ in COLUMNS))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
