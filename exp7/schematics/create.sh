#!/bin/bash
# Draw every exp7 BJT-characteristic schematic (../netlist/*.cir -> *.png here).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$here/../../spice/bin/python3" "$here/create.py"
