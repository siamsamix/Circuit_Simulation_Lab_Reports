#!/bin/bash
# Draw every exp5 diode-clipper schematic (../netlist/*.cir -> *.png here).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../../spice/bin/python3" "$here/create.py"
