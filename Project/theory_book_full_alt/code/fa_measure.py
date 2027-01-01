"""Measurement of the full_alt signal generator run.

measure(run) returns a nested dict with every quantity the theory book
quotes: the supply over the whole saved record (one 100 Hz ripple period),
the dc operating point of the four transistors, the ac amplitudes, phases,
stage gains and harmonics over the first four 1 kHz periods, and a few
derived checks (Zener model voltage, charge conservation at TP4, ripple
rejection of the signal path).

Two node maps are kept because LTspice numbers anonymous nodes in the order
the schematic stores its wires, and the schematic was re-laid out after the
report run.  Named nets (TP1, TP3, triangular_wave, sin_wave, ...) are the
same in both.
"""
from __future__ import annotations

import numpy as np

from fa_raw import Run, gain, harmonics, kbin, spectrum, thd

# ----------------------------------------------------------------------
# Node maps: circuit function -> saved variable name
# ----------------------------------------------------------------------
SAVED_NODES = {       # Project/ltspice_data/full_alt.raw (run of 2026-12-31 07:20)
    "rail": "V(+12vrail)", "c1": "V(n003)",
    "sec_top": "V(n002)", "sec_bot": "V(n008)",
    "pri_a": "V(n001)", "pri_b": "V(n007)", "src_lo": "V(n011)",
    "tp1": "V(tp1)", "tp2": "V(triangular_wave)",
    "q1b": "V(n006)", "q1c": "V(n004)", "q1e": "V(n009)", "q1e_byp": "V(n010)",
    "q2b": "V(n005)", "tp3": "V(tp3)", "pre_filter": "V(amplified_triangular_wave)",
    "tp4": "V(sin_wave)",
    "q4b": "V(n015)", "q4c": "V(n012)", "q4e": "V(n016)", "q4e_byp": "V(n017)",
    "q5b": "V(n013)", "q5e": "V(n014)", "out": "V(amplified_sin_wave)",
}
CURRENT_NODES = {     # netlist generated from the current full_alt.asc
    "rail": "V(+12vrail)", "c1": "V(n003)",
    "sec_top": "V(n002)", "sec_bot": "V(n005)",
    "pri_a": "V(n001)", "pri_b": "V(n004)", "src_lo": "V(n006)",
    "tp1": "V(tp1)", "tp2": "V(triangular_wave)",
    "q1b": "V(n009)", "q1c": "V(n007)", "q1e": "V(n010)", "q1e_byp": "V(n011)",
    "q2b": "V(n008)", "tp3": "V(tp3)", "pre_filter": "V(amplified_triangular_wave)",
    "tp4": "V(sin_wave)",
    "q4b": "V(n015)", "q4c": "V(n012)", "q4e": "V(n016)", "q4e_byp": "V(n017)",
    "q5b": "V(n013)", "q5e": "V(n014)", "out": "V(amplified_sin_wave)",
}

SIGNAL_NODES = ["tp1", "tp2", "q1b", "q1c", "q1e", "q2b", "tp3", "pre_filter",
                "tp4", "tp4b", "q4b", "q4e", "q4c", "q5b", "q5e", "out"]
F0 = 1000.0
SPAN4 = 4e-3    # the four-period signal window
VT = 0.025865   # kT/q at 27 degC (the simulator temperature)


def _stat(x: np.ndarray) -> dict:
    return {"mean": float(np.mean(x)), "max": float(np.max(x)),
            "min": float(np.min(x)), "pp": float(np.max(x) - np.min(x))}


def four_period_means(run: Run, q: str, b: str, e: str, c) -> dict:
    """The same dc quantities averaged over the four-period signal window.

    The report's tables quote the transistor operating points from this
    window; the difference from the 10 ms averages is the 100 Hz ripple.
    """
    Q = q.upper()
    out = {"vb4": float(run.n4(b).mean()), "ve4": float(run.n4(e).mean()),
           "ib4_ua": float((run.u4(f"Ib({Q})") * 1e6).mean()),
           "ie4_ma": float((-run.u4(f"Ie({Q})") * 1e3).mean()),
           "ic4_ma": float((run.u4(f"Ic({Q})") * 1e3).mean())}
    out["vbe4"] = out["vb4"] - out["ve4"]
    if c is not None:
        out["vc4"] = float(run.n4(c).mean())
    return out


def measure(run: Run) -> dict:
    n = run.nodes
    m: dict = {}

    # ---------------- supply, whole record (10 ms) ----------------------
    rail, c1 = run.n10("rail"), run.n10("c1")
    irs = -run.u10("I(RS1)") * 1e3
    # the what-if variants may delete the Zener or the series resistor
    iz = -run.u10("I(Dz1)") * 1e3 if run.has("I(Dz1)") else np.zeros_like(irs)
    i5 = run.u10("I(D5)") * 1e3 if run.has("I(D5)") else np.zeros_like(irs)
    i6 = run.u10("I(D6)") * 1e3 if run.has("I(D6)") else np.zeros_like(irs)
    sec_top, sec_bot = run.n10("sec_top"), run.n10("sec_bot")
    sup = {
        "rail": _stat(rail), "c1": _stat(c1),
        "irs_mean": float(irs.mean()), "iz_mean": float(iz.mean()),
        "iz_min": float(iz.min()), "iz_max": float(iz.max()),
        "chain_mean": float((irs - iz).mean()),
        "pz_mw": float(np.mean(rail * iz)),
        # the saved window is one ripple period, so one winding end carries
        # the negative and the other the positive half-cycle of the mains
        "vm": float(max(np.abs(sec_top).max(), np.abs(sec_bot).max())),
        "sec_top_pp": float(sec_top.max() - sec_top.min()),
        "sec_bot_pp": float(sec_bot.max() - sec_bot.min()),
        "d5_peak": float(i5.max()), "d6_peak": float(i6.max()),
        "d5_mean": float(i5.mean()), "d6_mean": float(i6.mean()),
        "irec_peak": float((i5 + i6).max()), "irec_mean": float((i5 + i6).mean()),
        "cond_frac": float(np.mean((i5 + i6) > 0.01 * max(i5.max(), i6.max()))) if max(i5.max(), i6.max()) > 0 else 0.0,
        "ripple_att": float((rail.max() - rail.min()) / (c1.max() - c1.min())),
    }
    # Zener model: bv + nbv*VT*ln(IZ/Ibv) + Rs*IZ  (BZX84C12L card)
    izm = max(sup["iz_mean"], 1e-9)
    sup["zener_model_v"] = float(12.0 + 5.0 * VT * np.log(izm / 1.0) + 0.5 * izm / 1e3)
    sup["rz_model"] = float(5.0 * VT / (izm / 1e3) + 0.5)
    sup["rz_from_ripple"] = float(120.0 * sup["ripple_att"] / (1.0 - sup["ripple_att"]))
    # ripple spectrum of the rail (100 Hz bins)
    s_rail, s_c1 = spectrum(rail), spectrum(c1)
    sup["rail_100Hz_pp"] = float(2 * abs(s_rail[kbin(100.0, run.span10)]))
    sup["c1_100Hz_pp"] = float(2 * abs(s_c1[kbin(100.0, run.span10)]))
    sup["vd_peak"] = sup["vm"] - sup["c1"]["max"]
    m["supply"] = sup

    # ---------------- dc operating point, 10 ms means -------------------
    dc = {}
    for q, (b, e, c) in {"q1": ("q1b", "q1e", "q1c"), "q4": ("q4b", "q4e", "q4c")}.items():
        vb, ve, vc = run.n10(b).mean(), run.n10(e).mean(), run.n10(c).mean()
        ib, ic, ie = (run.u10(f"Ib({q.upper()})") * 1e3).mean(), (run.u10(f"Ic({q.upper()})") * 1e3).mean(), -(run.u10(f"Ie({q.upper()})") * 1e3).mean()
        dc[q] = {"vb": float(vb), "ve": float(ve), "vc": float(vc),
                 "vbe": float(vb - ve), "vce": float(vc - ve),
                 "ib_ua": float(ib * 1e3), "ic_ma": float(ic), "ie_ma": float(ie),
                 "beta": float(ic / ib),
                 "ic_min": float((run.u10(f"Ic({q.upper()})") * 1e3).min()),
                 "ic_max": float((run.u10(f"Ic({q.upper()})") * 1e3).max()),
                 "vc_max": float(run.n10(c).max()), "vc_min": float(run.n10(c).min())}
        dc[q].update(four_period_means(run, q, b, e, c))
    for q, (b, e) in {"q2": ("q2b", "tp3"), "q5": ("q5b", "q5e")}.items():
        vb, ve = run.n10(b).mean(), run.n10(e).mean()
        ib, ie = (run.u10(f"Ib({q.upper()})") * 1e3).mean(), -(run.u10(f"Ie({q.upper()})") * 1e3).mean()
        dc[q] = {"vb": float(vb), "ve": float(ve), "vbe": float(vb - ve),
                 "ib_ua": float(ib * 1e3), "ie_ma": float(ie),
                 "beta": float(ie / ib - 1.0), "ic_ma": float(ie - ib),
                 "ve_max": float(run.n10(e).max()), "ve_min": float(run.n10(e).min())}
        dc[q].update(four_period_means(run, q, b, e, None))
    # currents drawn from the rail, by branch (mA), and the bias dividers
    br = {r: float((run.u10(f"I({r})") * 1e3).mean()) for r in ("RC1", "RB1", "RB3", "RC2", "RB8", "RB9")}
    dc["rail_branches_ma"] = br
    dc["rail_sum_ma"] = float(sum(br.values()))
    for a, b in (("RB1", "RB2"), ("RB3", "RB4"), ("RB8", "RB7"), ("RB9", "RB10")):
        dc[f"div_{a}"] = {"top": float((run.u10(f"I({a})") * 1e3).mean()), "bottom": float((-run.u10(f"I({b})") * 1e3).mean())}
    m["dc"] = dc

    # ---------------- signal path, four periods ------------------------
    sig = {}
    ref_phase = None
    for key in SIGNAL_NODES:
        if key not in n:
            continue
        x = run.n4(key)
        s = spectrum(x)
        f = s[kbin(run.f0, run.span_sig)]
        ph = float(np.degrees(np.angle(f)))
        if key == "tp1":
            ref_phase = ph
        h = harmonics(x, run.span_sig, run.f0)
        sig[key] = {**_stat(x), "fund_pk": float(abs(f)), "phase": ph,
                    "phase_rel_tp1": float((ph - ref_phase + 180.0) % 360.0 - 180.0),
                    "h": [float(v) for v in h], "thd": thd(h)}
    m["signal"] = sig

    g = {}
    for name, a, b in (("q1_ce", "q1c", "q1b"), ("q2_cc", "tp3", "q1c"),
                       ("csh", "pre_filter", "tp3"), ("rc_filter", "tp4", "pre_filter"),
                       ("tp3_to_tp4", "tp4", "tp3"), ("c6", "q4b", "tp4"),
                       ("q4_ce", "q4c", "q4b"), ("q5_cc", "q5e", "q5b"),
                       ("c7", "q5b", "q4c"), ("csh1", "out", "q5e"),
                       ("c4", "q1b", "tp2"), ("q1e_to_q1b", "q1e", "q1b"),
                       ("tp2_to_tp5", "out", "tp2"), ("tp2_to_tp3", "tp3", "tp2"),
                       ("tp3_to_tp5", "out", "tp3")):
        mag, ph = gain(run.n4(a), run.n4(b), run.span_sig, run.f0)
        g[name] = {"mag": mag, "phase": ph}
    # phase referenced to TP1 so that the inversions are unambiguous
    for name, a, b in (("q1_ce", "q1c", "q1b"), ("q4_ce", "q4c", "q4b")):
        g[name]["phase_rel_tp1"] = float(((sig[a]["phase_rel_tp1"] - sig[b]["phase_rel_tp1"]) + 180.0) % 360.0 - 180.0)
    m["gain"] = g

    # ---------------- checks -------------------------------------------
    chk = {}
    # dc level at TP4 from charge conservation on the isolated node
    vb4, v3 = dc["q4"]["vb"], dc["q2"]["ve"]
    c3, c6, csh = 0.47e-6, 10e-6, 10e-6
    chk["tp4_mean_charge"] = float((c6 * vb4 + csh * v3) / (c3 + c6 + csh))
    chk["tp4_mean_sim"] = sig["tp4"]["mean"]
    # ripple rejection of the signal path: 100 Hz component over the 10 ms record
    rej = {}
    for key in ("tp3", "tp4", "q4c", "out"):
        x = run.n10(key)
        s = spectrum(x)
        f1 = abs(s[kbin(run.f0, run.span10)])
        rej[key] = {"fund_pk": float(f1),
                    "ripples_pp": {f: float(2 * abs(s[kbin(f, run.span10)])) for f in (100.0, 200.0, 300.0)},
                    "r100_pct": float(100.0 * abs(s[kbin(100.0, run.span10)]) / f1)}
    chk["ripple_reject"] = rej
    # identity of the Q5 emitter and the open-circuit output node
    d = float(np.max(np.abs(run.col(n["q5e"]) - run.col(n["out"]))))
    chk["out_vs_q5e_maxdiff"] = d
    m["checks"] = chk
    return m


# ----------------------------------------------------------------------
# Plain-text report of a measurement dict
# ----------------------------------------------------------------------
def report(m: dict) -> None:
    s, d, g, c = m["supply"], m["dc"], m["gain"], m["checks"]
    print("== supply (10 ms) ==")
    print(f"rail mean {s['rail']['mean']:.4f} V, pp {s['rail']['pp']*1e3:.2f} mV, "
          f"max {s['rail']['max']:.4f}, min {s['rail']['min']:.4f}")
    print(f"C1   mean {s['c1']['mean']:.4f} V, pp {s['c1']['pp']:.4f} V, max {s['c1']['max']:.4f}, min {s['c1']['min']:.4f}")
    print(f"Vm (secondary peak) {s['vm']:.4f} V ; V_D at the current peak {s['vd_peak']:.3f} V ; winding ends swing "
          f"{s['sec_top_pp']:.3f} / {s['sec_bot_pp']:.3f} V in the window")
    print(f"IRS {s['irs_mean']:.3f} mA ; IZ {s['iz_mean']:.3f} mA (min {s['iz_min']:.2f}, max {s['iz_max']:.2f}) ; "
          f"chain {s['chain_mean']:.3f} mA ; PZ {s['pz_mw']:.1f} mW")
    print(f"rectified current: peak {s['irec_peak']:.1f} mA, mean {s['irec_mean']:.3f} mA ; D5 peak {s['d5_peak']:.1f} mA "
          f"mean {s['d5_mean']:.3f} ; D6 peak {s['d6_peak']:.1f} mA mean {s['d6_mean']:.3f} ; "
          f"conduction fraction {s['cond_frac']*100:.1f} %")
    print(f"zener model V {s['zener_model_v']:.4f} V ; rz model {s['rz_model']:.2f} ohm ; rz from ripple {s['rz_from_ripple']:.2f} ohm ; "
          f"ripple attenuation {s['ripple_att']:.4f} ; rail 100 Hz component {s['rail_100Hz_pp']*1e3:.2f} mVpp ; C1 100 Hz comp {s['c1_100Hz_pp']:.3f} Vpp")
    print("== dc (10 ms means) ==")
    for q in ("q1", "q2", "q4", "q5"):
        x = d[q]
        line = f"{q}: VB {x['vb']:.4f} VE {x['ve']:.4f} VBE {x['vbe']:.4f} IB {x['ib_ua']:.2f} uA IE {x['ie_ma']:.4f} mA beta {x['beta']:.1f}"
        if "vc" in x:
            line += f" VC {x['vc']:.4f} VCE {x['vce']:.4f} IC {x['ic_ma']:.4f} mA (min {x['ic_min']:.4f}, max {x['ic_max']:.4f}) VCmax {x['vc_max']:.4f} VCmin {x['vc_min']:.4f}"
        print(line)
    print("rail branches mA:", {k: round(v, 4) for k, v in d["rail_branches_ma"].items()}, "sum", round(d["rail_sum_ma"], 4))
    for k in ("div_RB1", "div_RB3", "div_RB8", "div_RB9"):
        print(f"  {k}: top {d[k]['top']:.4f} bottom {-d[k]['bottom']:.4f} -> base current {d[k]['top']+d[k]['bottom']:.4f} mA")
    for q in ("q1", "q2", "q4", "q5"):
        x = d[q]
        line = f"   4-period means {q}: VB {x['vb4']:.4f} VE {x['ve4']:.4f} VBE {x['vbe4']:.4f} IB {x['ib4_ua']:.2f} uA IE {x['ie4_ma']:.4f} mA IC {x['ic4_ma']:.4f} mA"
        if "vc4" in x:
            line += f" VC {x['vc4']:.4f}"
        print(line)
    print("== signal (0-4 ms) ==")
    for k, x in m["signal"].items():
        hs = " ".join(f"{v:.2f}" for v in x["h"])
        print(f"{k:11s} pp {x['pp']:.4f} mean {x['mean']:.4f} max {x['max']:.4f} min {x['min']:.4f} "
              f"fund {x['fund_pk']:.4f} ph {x['phase']:7.1f} rel {x['phase_rel_tp1']:7.1f} THD {x['thd']:.2f} | {hs}")
    print("== stage gains (fundamental) ==")
    for k, x in g.items():
        extra = f" rel {x['phase_rel_tp1']:7.1f}" if "phase_rel_tp1" in x else ""
        print(f"{k:12s} mag {x['mag']:.4f} phase {x['phase']:7.1f}{extra}")
    print("== checks ==")
    print(f"TP4 mean: charge conservation {c['tp4_mean_charge']:.4f} V, simulated {c['tp4_mean_sim']:.4f} V")
    for k, x in c["ripple_reject"].items():
        r = x["ripples_pp"]
        print(f"ripple at {k}: fund {x['fund_pk']:.4f} Vpk, 100/200/300 Hz {r[100.0]*1e3:.3f}/{r[200.0]*1e3:.3f}/{r[300.0]*1e3:.3f} mVpp, 100 Hz = {x['r100_pct']:.4f} % of fundamental")
    print(f"|V(out) - V(q5 emitter)| max {c['out_vs_q5e_maxdiff']:.3e} V")
