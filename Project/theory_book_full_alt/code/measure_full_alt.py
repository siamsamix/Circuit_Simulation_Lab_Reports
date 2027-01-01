#!/usr/bin/env python3
r"""Measure the full_alt run that the report is built on and write book_values.json.

    /mnt/G/Circuit Simulation Laboratory/spice/bin/python3 measure_full_alt.py

Reads ../../ltspice_data/full_alt.raw (the saved last 10 ms of
.tran 0 500m 490m uic) and prints every quantity the theory book quotes.
With --netlist-asc it first netlists the current schematic in a scratch
folder, re-runs it with LTspice (Wine) and checks that the fresh run still
agrees with the saved one.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from fa_measure import CURRENT_NODES, SAVED_NODES, measure, report
from fa_raw import Run, ltspice_netlist, ltspice_run, scratch_dir

HERE = Path(__file__).resolve().parent
RAW = HERE.parent.parent / "ltspice_data" / "full_alt.raw"
ASC = HERE.parent.parent / "ltspice_data" / "full_alt.asc"
OUT = HERE / "book_values.json"

# the numbers printed in the report tables (asserted, as in the plot script)
REPORT = {
    ("supply", "rail"): "mean", ("supply", "c1"): "mean",
}


def flat(m: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in m.items():
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flat(v, key))
        elif isinstance(v, list):
            out.update({f"{key}[{i}]": x for i, x in enumerate(v)})
        else:
            out[key] = v
    return out


def compare(a: dict, b: dict, tol: float = 1e-6) -> list[str]:
    fa, fb = flat(a), flat(b)
    diffs = []
    for k in sorted(fa):
        x, y = fa[k], fb[k]
        scale = max(1.0, abs(x))
        if abs(x - y) > tol * scale:
            diffs.append(f"{k}: saved {x:.6g} vs fresh {y:.6g}")
    return diffs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--netlist-asc", action="store_true",
                    help="also re-run the current full_alt.asc and compare")
    args = ap.parse_args()

    run = Run.from_file(RAW, SAVED_NODES)
    m = measure(run)
    report(m)

    # the report's printed values must come out of the same data
    exp = {
        "supply.rail.mean": (12.386, 5e-4), "supply.rail.pp": (0.0317, 5e-5),
        "supply.c1.mean": (16.012, 5e-4), "supply.c1.pp": (0.566, 5e-4),
        "supply.irs_mean": (30.22, 5e-3), "supply.iz_mean": (18.42, 5e-3),
        "supply.pz_mw": (228.2, 0.5), "supply.chain_mean": (11.79, 5e-3),
        "signal.tp1.pp": (10.000, 5e-4), "signal.tp2.pp": (0.4898, 5e-5),
        "signal.tp3.pp": (6.009, 5e-4), "signal.tp3.mean": (6.239, 5e-4),
        "signal.tp4.pp": (0.799, 5e-4), "signal.tp4.mean": (4.005, 5e-4),
        "signal.out.pp": (4.087, 5e-4), "signal.out.mean": (6.393, 5e-4),
        "signal.tp4.thd": (3.69, 5e-3),
        "gain.tp3_to_tp4.mag": (0.164, 5e-4),
        "dc.q1.vc4": (6.598, 5e-4), "dc.q1.ic4_ma": (2.153, 5e-4),
        "dc.q4.vc4": (10.151, 5e-4), "dc.q4.ic4_ma": (2.223, 5e-4),
        "dc.q2.ve4": (6.239, 5e-4), "dc.q5.ve4": (6.393, 5e-4),
        "dc.q1.vb4": (1.925, 5e-4), "dc.q1.ve4": (1.253, 5e-4),
        "dc.q4.vb4": (1.968, 5e-4), "dc.q4.ve4": (1.309, 5e-4),
        "dc.q2.ie4_ma": (3.124, 5e-4), "dc.q5.ie4_ma": (3.196, 5e-4),
        "signal.tp3.thd": (11.54, 6e-3), "signal.out.thd": (6.70, 0.011),
    }
    f = flat(m)
    bad = []
    for k, (ref, tol) in exp.items():
        if abs(f[k] - ref) > tol:
            bad.append(f"{k}: measured {f[k]:.5g}, report {ref}")
    for i, ref in enumerate((1.18, 10.62, 0.30, 3.75, 0.12, 1.89, 0.06, 1.13)):
        if abs(f[f"signal.tp3.h[{i}]"] - ref) > 0.05:
            bad.append(f"tp3 h{i+2}")
    for i, ref in enumerate((0.49, 3.56, 0.03, 0.76, 0.01, 0.29, 0.02, 0.15)):
        if abs(f[f"signal.tp4.h[{i}]"] - ref) > 0.05:
            bad.append(f"tp4 h{i+2}")
    for i, ref in enumerate((4.27, 5.02, 0.68, 0.90, 0.06, 0.30, 0.02, 0.16)):
        if abs(f[f"signal.out.h[{i}]"] - ref) > 0.05:
            bad.append(f"out h{i+2}")
    print("\nreport-value check:", "all values agree" if not bad else "MISMATCH " + "; ".join(bad))

    if args.netlist_asc:
        work = scratch_dir("full_alt_book_check")
        net = ltspice_netlist(ASC, work)
        raw, log = ltspice_run(net)
        fresh = measure(Run.from_file(raw, CURRENT_NODES))
        diffs = compare(m, fresh)
        print("fresh run of the current schematic:", "identical to the saved run"
              if not diffs else f"{len(diffs)} differences")
        for line in diffs[:20]:
            print("  ", line)
        for line in log.splitlines():
            if "WARNING" in line:
                print("  LTspice:", line.strip())

    OUT.write_text(json.dumps(m, indent=1))
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
