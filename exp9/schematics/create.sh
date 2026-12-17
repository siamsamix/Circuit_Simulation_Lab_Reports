#!/bin/bash
# Draw the exp9 CE-amplifier schematic in capture style (ce_nominal.png and
# ce_nominal_print.png) from ../netlist/ce_nominal_schematic.cir.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../../spice/bin/python3" "$here/create.py"
