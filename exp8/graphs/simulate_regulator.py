#!/usr/bin/env python3
"""
simulate_regulator.py - ngspice simulation of the Experiment 8 Part-2
Zener diode voltage regulator circuit.

Two DC sweeps are run, following the old manual netlists:

  zener_reg_source.cir  source voltage sweep, V1 = 0..20 V in 0.01 V steps,
                        with R1 = RL = 1 kOhm and .MODEL DZ D(IS=1E-14
                        BV=5.6 IBV=5mA)
  zener_reg_load.cir    load resistance sweep, RL_VALUE = 100..10k Ohm in
                        100 Ohm steps at V1 = 15 V

ngspice does not accept the PSpice `.DC PARAM RL_VALUE ...` syntax, so the
load sweep uses a behavioural resistor whose current is V(2)/V(10), where
the auxiliary source VSW (node 10) is swept from 100 to 10000.  That is
exactly a resistor RL = V(10) ohms at every sweep point; the report listing
keeps the original PSpice `.PARAM` / `.DC PARAM` form.

The raw files are parsed and exported as tab-separated text tables next to
the netlists so the plotting script can read them with the same loader as
the Part-1 export:

  ../netlist/zener_reg_source.txt   V1, V(2), I(D1)
  ../netlist/zener_reg_load.txt     RL_VALUE, V(2), I(D1)

Usage: /usr/bin/python3 simulate_regulator.py
"""

import re
import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
NETLIST = HERE.parent / "netlist"

SOURCE_CIR = """\
* Zener diode voltage regulator, change of source voltage
V1 1 0 DC 15V
R1 1 2 1K
D1 0 2 DZ
RL 2 0 1K
.MODEL DZ D(IS=1E-14 BV=5.6 IBV=5mA)
.DC V1 0 20 0.01
.PROBE
.END
"""

# ngspice workaround for `.DC PARAM RL_VALUE 100 10k 100`.
LOAD_CIR = """\
* Zener diode voltage regulator, change of load current
* Auxiliary sweep source VSW is the load resistance in ohms (V(10)).
V1 1 0 DC 15V
R1 1 2 1K
D1 0 2 DZ
.MODEL DZ D(IS=1E-14 BV=5.6 IBV=5mA)
VSW 10 0 DC 100
BRL 2 0 I = V(2)/V(10)
.DC VSW 100 10k 100
.PROBE
.END
"""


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


def run(cir_file):
    raw = cir_file.with_suffix(".raw")
    log = cir_file.with_suffix(".log")
    subprocess.run(["ngspice", "-b", "-r", str(raw), "-o", str(log),
                    str(cir_file)], cwd=cir_file.parent, check=True,
                   capture_output=True, text=True, timeout=120)
    if not raw.exists() or raw.stat().st_size == 0:
        tail = "\n".join(log.read_text(errors="replace").splitlines()[-15:])
        raise SystemExit(f"ngspice failed for {cir_file.name}:\n{tail}")
    return raw


def write_table(path, header, columns):
    with open(path, "w") as fh:
        fh.write("\t".join(header) + "\n")
        for row in zip(*columns):
            fh.write("\t".join(f"{v:.12e}" for v in row) + "\n")


def main():
    NETLIST.mkdir(exist_ok=True)

    src_cir = NETLIST / "zener_reg_source.cir"
    src_cir.write_text(SOURCE_CIR)
    raw = run(src_cir)
    d = parse_raw(raw)
    v1 = d["v(v-sweep)"]
    v2 = d["v(2)"]
    id1 = d["i(d1)"]
    write_table(NETLIST / "zener_reg_source.txt", ["V1", "V(2)", "I(D1)"],
                [v1, v2, id1])
    print("source sweep:", len(v1), "rows,",
          f"V1 {v1[0]:g}..{v1[-1]:g} V")
    for x in (10.0, 11.0, 11.2, 12.0, 15.0, 19.0, 19.99):
        idx = int(np.argmin(np.abs(v1 - x)))
        print(f"  V1={v1[idx]:9.4f} V  V(2)={v2[idx]:.6f} V  "
              f"I(D1)={id1[idx]*1e3:9.4f} mA")

    load_cir = NETLIST / "zener_reg_load.cir"
    load_cir.write_text(LOAD_CIR)
    raw = run(load_cir)
    d = parse_raw(raw)
    rl = d["v(v-sweep)"]
    v2 = d["v(2)"]
    id1 = d["i(d1)"]
    write_table(NETLIST / "zener_reg_load.txt",
                ["RL_VALUE", "V(2)", "I(D1)"], [rl, v2, id1])
    print("load sweep:", len(rl), "rows,",
          f"RL_VALUE {rl[0]:g}..{rl[-1]:g} Ohm")
    for x in (100.0, 200.0, 500.0, 600.0, 1000.0, 2000.0, 10000.0):
        idx = int(np.argmin(np.abs(rl - x)))
        print(f"  RL={rl[idx]:8.1f} Ohm  V(2)={v2[idx]:.6f} V  "
              f"I(D1)={id1[idx]*1e3:9.4f} mA")


if __name__ == "__main__":
    main()
