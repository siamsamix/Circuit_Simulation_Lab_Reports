#!/bin/bash
# Draw every exp6 diode-clamper schematic (../netlist/*.cir -> *.svg here).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../../spice/bin/python3" "$here/create.py"
