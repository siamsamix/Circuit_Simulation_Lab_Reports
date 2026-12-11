#!/usr/bin/env python3
"""Redraw ce_nominal_schematic.cir with print-weight lines.

Same netlist, same renderer and the same capture palette as ce_nominal.png;
only the stroke width, font size and raster resolution are raised. The capture
theme is tuned for an on-screen 176 dpi window, and at that weight the drawing
prints as pale hairlines once it is scaled down to one column of an A4 page.

Usage: ../../spice/bin/python3 create_print.py
"""
import os
import sys
from dataclasses import replace

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", ".."))
import netlist2schematic as n2s       # noqa: E402

NETLIST = os.path.join(here, "..", "netlist", "ce_nominal_schematic.cir")
OUT = os.path.join(here, "ce_nominal_print.png")
LW = 1.8          # theme default for capture is 0.6
FONTSIZE = 26     # theme default for capture is 14
DPI = 300

theme = replace(n2s.THEMES["capture"], name="capture-print",
                lw=LW, fontsize=FONTSIZE, dpi=DPI)
with open(NETLIST, encoding="utf-8") as fh:
    circ = n2s.parse_netlist(fh.read(), first_line="auto")

builder = n2s.Builder(circ, theme=theme)
builder.build()
builder.save(OUT, dpi=DPI, show=False)
print(f"Wrote {OUT}  ({len(circ.components)} components, lw {LW}, font {FONTSIZE} pt)")
for warning in circ.warnings:
    print("warning:", warning, file=sys.stderr)