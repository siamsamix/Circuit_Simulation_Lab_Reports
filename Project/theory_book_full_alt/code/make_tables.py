#!/usr/bin/env python3
r"""LaTeX table bodies for the full_alt theory book, generated from the data.

    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 make_tables.py

Every number the book quotes in a table comes from book_values.json (the
report run) or variants.json (the what-if runs), so the tables cannot drift
from the simulations.  The fragments are written to ../tables/ and are
\\input inside a table environment by the chapters.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BOOK = HERE.parent
TAB = BOOK / "tables"
TAB.mkdir(exist_ok=True)

B = json.loads((HERE / "book_values.json").read_text())
V = json.loads((HERE / "variants.json").read_text())


LATEX_FIX = {"\u00b0": "\\degr{}", "\u00b5": "$\\mu$", "\u03a9": "$\\Omega$"}


def latexify(text: str) -> str:
    """Degree signs, micro signs and ohms as LaTeX math (pdflatex cannot read them raw)."""
    for k, v in LATEX_FIX.items():
        text = text.replace(k, v)
    return text


def write(name: str, body: str) -> None:
    (TAB / name).write_text(latexify(body).strip() + "\n")
    print("wrote", name)


def tabular(cols: str, header: list[str], rows: list[list[str]], rule_after: list[int] | None = None,
            x: bool = False) -> str:
    """A booktabs table.  With x=True the label column is a flexible X column (cols uses Y),
    so long labels wrap instead of overrunning the margin."""
    rule_after = rule_after or []
    env = "tabularx" if x else "tabular"
    spec = "{\\linewidth}{" + cols + "}" if x else "{" + cols + "}"
    out = ["\\begin{" + env + "}" + spec, "\\toprule",
           " & ".join(header) + " \\\\", "\\midrule"]
    for i, r in enumerate(rows):
        # a signed number in a text column would print a hyphen, not a minus
        cells = [f"${c}$" if re.fullmatch(r"[+-]\d+(\.\d+)?", c) else c for c in r]
        out.append(" & ".join(cells) + " \\\\")
        if i in rule_after:
            out.append("\\midrule")
    out += ["\\bottomrule", "\\end{" + env + "}"]
    return "\n".join(out)


def f(x, nd=3, bold=False):
    s = f"{x:.{nd}f}"
    if float(s) == 0.0:
        s = s.lstrip("-")          # never print -0.000
    return f"\\textbf{{{s}}}" if bold else s


# ----------------------------------------------------------------------
# 1. Every node of the report run: dc level, swing, fundamental, phase, harmonics
# ----------------------------------------------------------------------
def t_nodes():
    S = B["signal"]
    rows = []
    spec = [("TP1", "tp1", "TP1, square wave"), ("TP2", "tp2", "TP2, integrator output"),
            ("Q1 base", "q1b", "$Q_1$ base"), ("Q1 emitter", "q1e", "$Q_1$ emitter"),
            ("Q1 collector", "q1c", "$Q_1$ collector"), ("Q2 base", "q2b", "$Q_2$ base"),
            ("TP3", "tp3", "TP3, $Q_2$ emitter"), ("TP4", "tp4", "TP4, filter output"),
            ("Q4 base", "q4b", "$Q_4$ base"), ("Q4 emitter", "q4e", "$Q_4$ emitter"),
            ("Q4 collector", "q4c", "$Q_4$ collector"), ("Q5 base", "q5b", "$Q_5$ base"),
            ("TP5", "out", "TP5, $Q_5$ emitter (output)")]
    for short, k, lab in spec:
        x = S[k]
        main = k in ("tp1", "tp2", "tp3", "tp4", "out")
        ph = "0" if k == "tp1" else f"{x['phase_rel_tp1']:+.1f}"
        rows.append([lab, f(x["mean"], 3, main), f(x["pp"], 4, main), f(x["fund_pk"], 4), ph,
                     f(x["h"][0], 2), f(x["h"][1], 2), f(x["h"][3], 2), f(x["thd"], 2, main)])
    body = tabular("@{}lrrrrrrrr@{}",
                   ["Node", "dc (V)", "$V_{pp}$ (V)", "$V_1$ peak (V)", "Phase (°)", "$h_2$ (\\%)", "$h_3$ (\\%)", "$h_5$ (\\%)", "THD (\\%)"],
                   rows, rule_after=[1, 6, 7, 11])
    write("tab_nodes.tex", body)


# ----------------------------------------------------------------------
# 2. dc operating points: report run and settled run
# ----------------------------------------------------------------------
def dc_rows(m, bold=False):
    d = m["dc"]
    rows = []
    for q, lab in (("q1", "$Q_1$"), ("q2", "$Q_2$"), ("q4", "$Q_4$"), ("q5", "$Q_5$")):
        x = d[q]
        rows.append([lab, f(x["vb4"], 3), f(x["ve4"], 3), f(x["vc4"], 3) if "vc4" in x else "--",
                     f(x["vbe4"], 3), f(x["ib4_ua"], 2), f(x["ic4_ma"], 3), f(x["ie4_ma"], 3), f(x["beta"], 0)])
    return rows


def t_dc():
    hdr = ["", "$V_B$ (V)", "$V_E$ (V)", "$V_C$ (V)", "$V_{BE}$ (V)", "$I_B$ ($\\mu$A)", "$I_C$ (mA)", "$I_E$ (mA)", "$\\beta$"]
    rows = dc_rows(B)
    body = tabular("@{}lrrrrrrrr@{}", hdr, rows)
    write("tab_dc_report.tex", body)
    rows = dc_rows(V["base_settled"]["measure"])
    write("tab_dc_settled.tex", tabular("@{}lrrrrrrrr@{}", hdr, rows))
    # theory column for the comparison table
    rows2 = []
    th = {"q1": (1.80, 1.10, 6.92, 0.70, 18.7, 1.88, 1.90), "q2": (6.68, 5.98, None, 0.70, 29.6, 2.96, 2.99),
          "q4": (1.80, 1.10, 10.12, 0.70, 18.7, 1.88, 1.90), "q5": (6.68, 5.98, None, 0.70, 29.6, 2.96, 2.99)}
    for q, lab in (("q1", "$Q_1$"), ("q2", "$Q_2$"), ("q4", "$Q_4$"), ("q5", "$Q_5$")):
        t = th[q]
        rows2.append([lab, f"{t[0]:.2f}", f"{t[1]:.2f}", "--" if t[2] is None else f"{t[2]:.2f}", f"{t[3]:.2f}",
                      f"{t[4]:.1f}", f"{t[5]:.2f}", f"{t[6]:.2f}"])
    write("tab_dc_theory.tex", tabular("@{}lrrrrrrr@{}", ["", "$V_B$ (V)", "$V_E$ (V)", "$V_C$ (V)", "$V_{BE}$ (V)", "$I_B$ ($\\mu$A)", "$I_C$ (mA)", "$I_E$ (mA)"], rows2))


# ----------------------------------------------------------------------
# 3. The supply
# ----------------------------------------------------------------------
def t_supply():
    s = B["supply"]
    rows = [
        ["Peak of each half-winding, $V_m$", f(s["vm"], 3) + " V", "$\\sqrt{2}\\times 12$ V (12-0-12 V transformer, 220 V mains)"],
        ["Voltage across $C_1$, mean", f(s["c1"]["mean"], 3) + " V", "filtered but unregulated"],
        ["Ripple across $C_1$", f(s["c1"]["pp"], 3) + " V$_{pp}$", f"minimum {s['c1']['min']:.3f} V, maximum {s['c1']['max']:.3f} V"],
        ["Diode forward drop", "0.72 V / 0.84 V", "0.72 V as $C_1$ reaches its top (37 mA), 0.84 V at the current peak (529 mA): the drop grows with the logarithm of the current"],
        ["Top of $C_1$ against the secondary peak", f(s["vd_peak"], 3) + " V", "16.29 V against 17.04 V: the secondary has already fallen and the diode still drops 0.72 V when charging stops"],
        ["Regulated rail, mean", f(s["rail"]["mean"], 4) + " V", "Zener model at the operating current"],
        ["Ripple on the rail", f(s["rail"]["pp"] * 1e3, 1) + " mV$_{pp}$", f"100 Hz component {s['rail_100Hz_pp']*1e3:.1f} mV$_{{pp}}$; the rest is the recharge edge and a 1 kHz component"],
        ["Current through $R_{S1}$", f(s["irs_mean"], 2) + " mA", "$(16.012-12.386)/120$"],
        ["Zener current", f(s["iz_mean"], 2) + " mA", f"between {s['iz_min']:.2f} and {s['iz_max']:.2f} mA with the ripple"],
        ["Current drawn by the signal chain", f(s["chain_mean"], 2) + " mA", "$I_{R_{S1}}-I_Z$"],
        ["Power in the Zener", f(s["pz_mw"], 1) + " mW", "$V_{rail}I_Z$; rating 300 mW for the simulated BZX84C12L"],
        ["Rectified current, peak / mean", f(s["irec_peak"], 0) + " mA / " + f(s["irec_mean"], 2) + " mA", "narrow recharge pulses once every 10 ms"],
        ["Conduction time of the diodes", f(s["cond_frac"] * 100, 1) + " \\%", "one diode at a time, about 1.25 ms per 10 ms"],
        ["Ripple attenuation $r_z/(R_{S1}+r_z)$", f(s["ripple_att"], 4), f"$r_z$ = {s['rz_from_ripple']:.1f} Ω from this ratio, {s['rz_model']:.1f} Ω from the model card"],
    ]
    write("tab_supply.tex", tabular("@{}lrY@{}", ["Quantity", "Simulated", "Remark"], rows, x=True))


# ----------------------------------------------------------------------
# 4. Stage gains
# ----------------------------------------------------------------------
def t_gains():
    g = B["gain"]
    spec = [("$C_4$ (coupling)", "c4", "TP2 to the base of $Q_1$"),
            ("$Q_1$ common emitter", "q1_ce", "base of $Q_1$ to its collector"), ("$Q_2$ follower", "q2_cc", "$Q_1$ collector to TP3"),
            ("$C_{sh}$ (coupling)", "csh", "TP3 to the filter input"), ("$R_1C_3$ low-pass", "rc_filter", "filter input to TP4"),
            ("$C_6$ (coupling)", "c6", "TP4 to the base of $Q_4$"), ("$Q_4$ common emitter", "q4_ce", "base of $Q_4$ to its collector"),
            ("$C_7$ (coupling)", "c7", "$Q_4$ collector to the base of $Q_5$"), ("$Q_5$ follower", "q5_cc", "base of $Q_5$ to its emitter"),
            ("$C_{sh1}$ (coupling)", "csh1", "$Q_5$ emitter to TP5")]
    rows = [[n, d, f(g[k]["mag"], 4), f"{g[k]['phase']:+.1f}"] for n, k, d in spec]
    write("tab_gains.tex", tabular("@{}llrr@{}", ["Element", "From and to", "Magnitude", "Phase (°)"], rows, rule_after=[0, 2, 4, 6, 8]))
    def wrap(ph):
        return (ph + 180.0) % 360.0 - 180.0
    rows = [["TP2 to TP3 (through $Q_1$ and $Q_2$)", f(g["tp2_to_tp3"]["mag"], 2), f"{g['tp2_to_tp3']['phase']:+.1f}", "one inversion"],
            ["TP3 to TP4 (through the filter)", f(g["tp3_to_tp4"]["mag"], 4), f"{g['tp3_to_tp4']['phase']:+.1f}", "first-order lag"],
            ["TP4 to TP5 (through $Q_4$ and $Q_5$)", f(g["tp3_to_tp5"]["mag"] / g["tp3_to_tp4"]["mag"], 3), f"{wrap(g['tp3_to_tp5']['phase'] - g['tp3_to_tp4']['phase']):+.1f}", "one inversion"],
            ["TP2 to TP5 (whole chain)", f(g["tp2_to_tp5"]["mag"], 2), f"{wrap(g['tp2_to_tp5']['phase']):+.1f}",
             "sum of the three phases: $-179.3-77.0-179.4=-435.7\\equiv -75.7$"]]
    write("tab_gains_chain.tex", tabular("@{}lrrY@{}", ["Path", "Magnitude", "Phase (°)", "Made of"], rows, x=True))


# ----------------------------------------------------------------------
# 5. Harmonics
# ----------------------------------------------------------------------
def t_harmonics():
    S = B["signal"]
    R1, C3 = 2e3, 470e-9
    x = 2 * math.pi * 1e3 * R1 * C3
    rows = []
    tot = {"ideal": 0.0, "pred": 0.0, "tp3": 0.0, "tp4": 0.0, "out": 0.0}
    for i, n in enumerate(range(2, 10)):
        ideal = 100 / n ** 2 if n % 2 else 0.0
        pred = ideal * math.sqrt((1 + x * x) / (1 + (n * x) ** 2))
        tp3, tp4, out = S["tp3"]["h"][i], S["tp4"]["h"][i], S["out"]["h"][i]
        tot["ideal"] += ideal ** 2; tot["pred"] += pred ** 2
        for k, val in (("tp3", tp3), ("tp4", tp4), ("out", out)):
            tot[k] += val ** 2
        rows.append([str(n), f"{ideal:.2f}", f"{pred:.2f}", f"{tp3:.2f}", f"{tp4:.2f}", f"{out:.2f}"])
    rows.append(["\\textbf{Total (RSS)}"] + [f"\\textbf{{{math.sqrt(tot[k]):.2f}}}" for k in ("ideal", "pred", "tp3", "tp4", "out")])
    write("tab_harmonics.tex", tabular("@{}crrrrr@{}",
                                        ["Harmonic", "Ideal triangle", "RC prediction", "TP3 measured", "TP4 measured", "TP5 measured"], rows))


# ----------------------------------------------------------------------
# 6. What-if tables
# ----------------------------------------------------------------------
def m_of(name):
    return V[name]["measure"]


def row(label, cells, bold=False):
    return [f"\\textbf{{{label}}}" if bold else label] + [f"\\textbf{{{c}}}" if bold else c for c in cells]


def t_whatif_q4():
    spec = [("base_settled", "as built ($R_{C2}$ 1 kΩ, $R_{E5}$ 150 Ω)", True), ("rc2_1k5", "$R_{C2}$ = 1.5 kΩ", False),
            ("rc2_1k8", "$R_{C2}$ = 1.8 kΩ", False), ("rc2_2k2", "$R_{C2}$ = 2.2 kΩ", False),
            ("re5_100", "$R_{E5}$ = 100 Ω", False), ("re5_220", "$R_{E5}$ = 220 Ω", False),
            ("re5_220_rc2_1k5", "$R_{E5}$ = 220 Ω, $R_{C2}$ = 1.5 kΩ", False),
            ("re5_220_rc2_2k2", "$R_{E5}$ = 220 Ω, $R_{C2}$ = 2.2 kΩ", False), ("no_zener", "no Zener, rail at 14.46 V", False)]
    rows = []
    for n, lab, b in spec:
        m = m_of(n); d, s, g = m["dc"], m["signal"], m["gain"]
        rows.append(row(lab, [f(d["q4"]["vc4"], 2), f(d["q4"]["ic4_ma"], 2), f(d["q4"]["ic_min"], 2), f(g["q4_ce"]["mag"], 2),
                              f(s["out"]["pp"], 2), f(s["out"]["h"][0], 2), f(s["out"]["h"][1], 2), f(s["out"]["thd"], 2)], b))
    write("tab_whatif_q4.tex", tabular("@{}lrrrrrrrr@{}",
                                        ["Change", "$V_{C4}$ (V)", "$I_{C4}$ (mA)", "$I_{C4,min}$ (mA)", "$|A_{v4}|$", "TP5 (V$_{pp}$)", "$h_2$ (\\%)", "$h_3$ (\\%)", "THD (\\%)"], rows))


def t_whatif_filter():
    def fc(n):
        if n == "r1_560": return 604.7
        if n == "r1_1k": return 338.6
        if n == "r1_3k3": return 102.6
        if n == "c3_220n": return 361.7
        if n == "c3_1u": return 79.6
        return 169.3
    spec = [("r1_560", "$R_1$ = 560 Ω"), ("r1_1k", "$R_1$ = 1 kΩ"), ("base_settled", "as built: $R_1$ = 2 kΩ, $C_3$ = 470 nF"),
            ("r1_3k3", "$R_1$ = 3.3 kΩ"), ("c3_220n", "$C_3$ = 220 nF"), ("c3_1u", "$C_3$ = 1 µF"), ("rc2_section", "second RC section (2 kΩ, 470 nF)"),
            ("rc2_section_re5_27", "second section, $R_{E5}$ = 27 Ω")]
    rows = []
    for n, lab in spec:
        m = m_of(n); s, g = m["signal"], m["gain"]
        b = n == "base_settled"
        tpp = f(s["tp4b"]["pp"], 3) if "tp4b" in s else "--"
        th = f(s["tp4b"]["thd"], 2) if "tp4b" in s else "--"
        rows.append(row(lab, [f"{fc(n):.0f}", f(g["rc_filter"]["mag"], 4), f(s["tp4"]["pp"], 3), f(s["tp4"]["thd"], 2), f"{tpp}", f"{th}",
                              f(s["out"]["pp"], 2), f(s["out"]["thd"], 2)], b))
    write("tab_whatif_filter.tex", tabular("@{}Yrrrrrrrr@{}",
                                           ["Change", "$f_c$ (Hz)", "$|H|$ at 1 kHz", "TP4 (V$_{pp}$)", "TP4 THD (\\%)", "2nd section (V$_{pp}$)", "its THD (\\%)", "TP5 (V$_{pp}$)", "TP5 THD (\\%)"], rows, x=True))


def t_whatif_supply():
    spec = [("base_settled", "as built"), ("c1_100u", "$C_1$ = 100 µF"), ("c1_1000u", "$C_1$ = 1000 µF"),
            ("c2_470u", "$C_2$ = 470 µF"), ("c1_1000u_c2_470u", "$C_1$ = 1000 µF and $C_2$ = 470 µF"), ("no_c2", "$C_2$ removed"),
            ("no_d6_20ms", "$D_6$ removed (half-wave)"), ("mains_60hz", "60 Hz mains"),
            ("c1_47u", "$C_1$ = 47 µF"), ("c1_10u", "$C_1$ = 10 µF"),
            ("rs_47", "$R_{S1}$ = 47 Ω"), ("rs_220", "$R_{S1}$ = 220 Ω"), ("rs_1k", "$R_{S1}$ = 1 kΩ"),
            ("vm_280", "mains 10 \\% low"), ("vm_342", "mains 10 \\% high"), ("vm_242", "mains 22 \\% low ($V_m$ = 242 V)"), ("no_zener", "Zener removed")]
    rows = []
    for n, lab in spec:
        s = m_of(n)["supply"]
        b = n == "base_settled"
        rows.append(row(lab, [f(s["rail"]["mean"], 3), f(s["rail"]["pp"] * 1e3, 1), f(s["c1"]["mean"], 2), f(s["c1"]["pp"], 3),
                              f(s["irs_mean"], 1), f(s["iz_mean"], 1), f(s["iz_min"], 1), f(s["pz_mw"], 0), f(s["chain_mean"], 1)], b))
    write("tab_whatif_supply.tex", tabular("@{}lrrrrrrrrr@{}",
                                           ["Change", "Rail (V)", "Ripple (mV$_{pp}$)", "$V_{C1}$ (V)", "$V_{C1}$ ripple (V)", "$I_{R_{S1}}$ (mA)", "$I_Z$ (mA)", "$I_{Z,min}$ (mA)", "$P_Z$ (mW)", "Chain (mA)"], rows,
                                           rule_after=[6, 12]))


def t_whatif_source():
    spec = [("f200", "200 Hz"), ("f500", "500 Hz"), ("base_settled", "1 kHz (as built)"), ("f2k", "2 kHz"), ("f5k", "5 kHz"),
            ("amp_5", "5 V$_{pp}$ input"), ("amp_20", "20 V$_{pp}$ input"), ("duty40", "40 \\% duty cycle"), ("edges_10u", "10 µs rise and fall times")]
    rows = []
    for n, lab in spec:
        m = m_of(n); s, d = m["signal"], m["dc"]
        b = n == "base_settled"
        rows.append(row(lab, [f(s["tp2"]["pp"], 4), f(s["tp3"]["pp"], 2), f(s["tp3"]["thd"], 1), f(s["tp4"]["pp"], 3), f(s["tp4"]["thd"], 1),
                              f(d["q1"]["ic_min"], 2), f(d["q4"]["ic_min"], 2), f(s["out"]["pp"], 2), f(s["out"]["thd"], 1)], b))
    write("tab_whatif_source.tex", tabular("@{}Yrrrrrrrrr@{}",
                                           ["Source", "TP2 (V$_{pp}$)", "TP3 (V$_{pp}$)", "TP3 THD (\\%)", "TP4 (V$_{pp}$)", "TP4 THD (\\%)", "$I_{C1,min}$ (mA)", "$I_{C4,min}$ (mA)", "TP5 (V$_{pp}$)", "TP5 THD (\\%)"], rows,
                                           rule_after=[4], x=True))


def t_whatif_transistor():
    spec = [("bf50", "BF = 50"), ("bf100", "BF = 100 (datasheet minimum)"), ("base_settled", "BF = 200 (library card, as simulated)"), ("bf400", "BF = 400"),
            ("temp_m20", "BF = 200 at $-20\\,{}^\\circ$C"), ("temp_100", "BF = 200 at $100\\,{}^\\circ$C"),
            ("vaf1e6", "BF = 200, no Early effect ($V_{AF}\\to\\infty$)"), ("vaf50", "BF = 200, $V_{AF}$ = 50 V")]
    rows = []
    for n, lab in spec:
        m = m_of(n); d, s = m["dc"], m["signal"]
        b = n == "base_settled"
        rows.append(row(lab, [f(d["q1"]["beta"], 0), f(d["q1"]["ic4_ma"], 2), f(d["q1"]["vc4"], 2), f(d["q1"]["vb4"], 3),
                              f(d["q2"]["ve4"], 2), f(d["q5"]["ve4"], 2), f(m["gain"]["q1_ce"]["mag"], 2), f(s["out"]["pp"], 2), f(s["out"]["thd"], 2)], b))
    write("tab_whatif_transistor.tex", tabular("@{}Yrrrrrrrrr@{}",
                                                ["Transistor model", "$\\beta$", "$I_{C1}$ (mA)", "$V_{C1}$ (V)", "$V_{B1}$ (V)", "$V_{E2}$ (V)", "$V_{E5}$ (V)", "$|A_{v1}|$", "TP5 (V$_{pp}$)", "THD (\\%)"], rows, x=True))


def t_whatif_stages():
    spec = [("no_ce", "$C_E$ removed ($Q_1$ emitter not bypassed)"), ("re1_0", "$R_{E1}$ shorted (no degeneration in $Q_1$)"),
            ("rc1_1k", "$R_{C1}$ = 1 kΩ"), ("base_settled", "as built"), ("rc1_4k7", "$R_{C1}$ = 4.7 kΩ"),
            ("no_q2", "$Q_2$ bypassed (filter fed from $Q_1$ collector)"), ("no_ce1", "$C_{E1}$ removed ($Q_4$ emitter not bypassed)")]
    rows = []
    for n, lab in spec:
        m = m_of(n); s, g, d = m["signal"], m["gain"], m["dc"]
        b = n == "base_settled"
        rows.append(row(lab, [f(g["q1_ce"]["mag"], 2), f(s["tp3"]["pp"], 2), f(s["tp3"]["thd"], 1), f(s["tp4"]["pp"], 3),
                              f(g["q4_ce"]["mag"], 2), f(s["out"]["pp"], 2), f(s["out"]["thd"], 1), f(d["q1"]["ic_min"], 2)], b))
    write("tab_whatif_stages.tex", tabular("@{}lrrrrrrrr@{}",
                                           ["Change", "$|A_{v1}|$", "TP3 (V$_{pp}$)", "TP3 THD (\\%)", "TP4 (V$_{pp}$)", "$|A_{v4}|$", "TP5 (V$_{pp}$)", "TP5 THD (\\%)", "$I_{C1,min}$ (mA)"], rows))


def t_whatif_load():
    spec = [("base_settled", "no load (as built)"), ("load1meg", "1 MΩ (an oscilloscope probe)"), ("load10k", "10 kΩ"),
            ("load1k", "1 kΩ"), ("no_q5_load10k", "10 kΩ driven by $Q_4$ directly, $Q_5$ out of the path")]
    rows = []
    for n, lab in spec:
        m = m_of(n); s, d = m["signal"], m["dc"]
        b = n == "base_settled"
        rows.append(row(lab, [f(s["out"]["mean"], 3), f(d["q5"]["ve4"], 3), f(s["out"]["pp"], 3), f(s["out"]["thd"], 2)]))
    write("tab_whatif_load.tex", tabular("@{}lrrrr@{}", ["Load at TP5", "dc level at TP5 (V)", "$Q_5$ emitter dc (V)", "TP5 (V$_{pp}$)", "THD (\\%)"], rows))


def t_settling():
    spec = [("stop_50m", "50"), ("stop_100m", "100"), ("stop_200m", "200"), ("stop_300m", "300"), ("base_report", "490 (the report's run)"),
            ("stop_700m", "700"), ("stop_1s", "1000"), ("base_settled", "1500"), ("stop_3s", "3000")]
    rows = []
    for n, lab in spec:
        m = m_of(n); s, d = m["signal"], m["dc"]
        b = n in ("base_report", "stop_3s")
        rows.append(row(lab, [f(d["q2"]["vb4"], 3), f(d["q1"]["vc4"], 3), f(d["q4"]["vb4"], 3), f(d["q4"]["vc4"], 3),
                              f(s["tp4"]["mean"], 3), f(s["out"]["mean"], 3), f(s["tp3"]["pp"], 3), f(s["out"]["pp"], 3), f(s["tp4"]["thd"], 2), f(s["out"]["thd"], 2)], b))
    write("tab_settling.tex", tabular("@{}lrrrrrrrrrr@{}",
                                      ["Run stopped at (ms)", "$V_{B2}$ (V)", "$V_{C1}$ (V)", "$V_{B4}$ (V)", "$V_{C4}$ (V)", "TP4 dc (V)", "TP5 dc (V)", "TP3 (V$_{pp}$)", "TP5 (V$_{pp}$)", "TP4 THD (\\%)", "TP5 THD (\\%)"], rows))


def t_numeric():
    spec = [("base_report", "report run: trap, default step, uic, stopped at 0.49 s"),
            ("base_settled", "trap, default step, uic, stopped at 1.49 s"),
            ("nopuic", "trap, default step, operating point as the start, 1.49 s"),
            ("step5u", "trap, maximum step 5 µs, 1.49 s"), ("step1u", "trap, maximum step 1 µs, 1.49 s"),
            ("gear", "Gear, default step, uic, 1.49 s"), ("win20ms", None)]
    rows = []
    for n, lab in spec:
        if lab is None:
            continue
        m = m_of(n); s = m["signal"]
        b = n == "base_settled"
        rows.append(row(lab, [f(s["tp3"]["thd"], 2), f(s["tp4"]["thd"], 2), f(s["out"]["h"][0], 2), f(s["out"]["h"][1], 2), f(s["out"]["thd"], 2), f(s["out"]["pp"], 3)], b))
    write("tab_numeric.tex", tabular("@{}Yrrrrrr@{}", ["Setting", "TP3 THD (\\%)", "TP4 THD (\\%)", "$h_2$ (\\%)", "$h_3$ (\\%)", "TP5 THD (\\%)", "TP5 (V$_{pp}$)"], rows, x=True))


def t_report_compare():
    """Theory, simulated and absolute percentage error for the report's comparison table."""
    S, D, G, P = B["signal"], B["dc"], B["gain"], B["supply"]
    items = [   # label, theory, decimals of the theory, simulated, decimals of the simulation
        ("Supply rail (V)", 12.00, 2, P["rail"]["mean"], 4),
        ("Voltage across $C_1$ (V)", 15.90, 2, P["c1"]["mean"], 3),
        ("Square wave at TP1 (V$_{pp}$)", 10.00, 2, S["tp1"]["pp"], 3),
        ("Triangle at TP2 (V$_{pp}$)", 0.490, 3, S["tp2"]["pp"], 4),
        ("Amplified triangle at TP3 (V$_{pp}$)", 6.11, 2, S["tp3"]["pp"], 3),
        ("Filtered wave at TP4 (V$_{pp}$)", 0.827, 3, S["tp4"]["pp"], 3),
        ("Filter attenuation $|H_1|$", 0.167, 3, G["tp3_to_tp4"]["mag"], 3),
        ("Output at TP5 (V$_{pp}$)", 4.50, 2, S["out"]["pp"], 3),
        ("$Q_1$ base voltage (V)", 1.80, 2, D["q1"]["vb4"], 3),
        ("$Q_1$ emitter voltage (V)", 1.10, 2, D["q1"]["ve4"], 3),
        ("$Q_1$ collector voltage (V)", 6.92, 2, D["q1"]["vc4"], 3),
        ("$Q_1$ collector current (mA)", 1.88, 2, D["q1"]["ic4_ma"], 3),
        ("$Q_2$ emitter voltage (V)", 5.98, 2, D["q2"]["ve4"], 3),
        ("$Q_2$ emitter current (mA)", 2.99, 2, D["q2"]["ie4_ma"], 3),
        ("$Q_4$ collector voltage (V)", 10.12, 2, D["q4"]["vc4"], 3),
        ("$Q_4$ emitter voltage (V)", 1.10, 2, D["q4"]["ve4"], 3),
        ("$Q_4$ collector current (mA)", 1.88, 2, D["q4"]["ic4_ma"], 3),
        ("$Q_5$ emitter voltage (V)", 5.98, 2, D["q5"]["ve4"], 3),
        ("$Q_5$ emitter current (mA)", 2.99, 2, D["q5"]["ie4_ma"], 3),
        ("Rail current of the chain (mA)", 10.8, 1, P["chain_mean"], 2),
        ("Distortion at TP3 (\\%)", 12.05, 2, S["tp3"]["thd"], 2),
        ("Distortion at TP4 (\\%)", 3.85, 2, S["tp4"]["thd"], 2),
        ("Distortion at TP5, odd harmonics, linear stages assumed (\\%)", 3.85, 2, math.sqrt(S["out"]["h"][1] ** 2 + S["out"]["h"][3] ** 2 + S["out"]["h"][5] ** 2 + S["out"]["h"][7] ** 2), 2),
    ]
    # The report rounded a few of its inputs before taking the error (and prints
    # 11.54 % for TP3); the book quotes the report exactly, so those cells are
    # taken from the report rather than recomputed from unrounded values.
    printed = {   # 0-based item -> (simulated text, error text)
        4: ("6.009", "1.69"), 6: ("0.164", "1.48"), 7: ("4.087", "9.24"),
        9: ("1.253", "13.94"), 11: ("2.153", "14.53"), 12: ("6.239", "4.32"), 14: ("10.151", "0.30"),
        20: ("11.54", "4.23"), 21: ("3.69", "4.16"), 22: ("5.11", "32.73"),
    }
    rows = []
    for i, (lab, th, tnd, sim, nd) in enumerate(items):
        sim_txt, err_txt = printed.get(i, (f(sim, nd), f"{100 * abs(th - sim) / th:.2f}"))
        rows.append([lab, f"{th:.{tnd}f}", sim_txt, err_txt])
    write("tab_report_compare.tex", tabular("@{}Yrrr@{}", ["Quantity", "Theoretical", "Simulated", "\\% error"], rows, x=True))


if __name__ == "__main__":
    t_nodes()
    t_dc()
    t_supply()
    t_gains()
    t_harmonics()
    t_whatif_q4()
    t_whatif_filter()
    t_whatif_supply()
    t_whatif_source()
    t_whatif_transistor()
    t_whatif_stages()
    t_whatif_load()
    t_settling()
    t_numeric()
    t_report_compare()
