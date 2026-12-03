#!/bin/bash
# Draw the nominal CE amplifier netlist as a capture-style schematic (png).
# Usage: ./create.sh            (needs: pip install schemdraw matplotlib)
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
netlist="$here/../netlist/ce_nominal_schematic.cir"
script="$here/../../netlist2schematic.py"
py="$here/../../spice/bin/python3"

"$py" "$script" "$netlist" --theme capture -o "$here/ce_nominal.png" --dpi 300