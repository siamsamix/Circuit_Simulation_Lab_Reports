# LTspice_Final_Project

`full_alt` variation of the Multi-Waveform Analog Signal Generator with the
**no-IC frequency-range fix** applied: a ganged 2-pole 3-way switch changes
`Cint` and `C3` together, giving three ranges (100 Hz, 1 kHz, 10 kHz) with the
same waveform shape, amplitude and distortion in every range.

The circuit is based on `Project/ltspice_data/full_alt.asc` (state of
2027-01-01 09:12), i.e. it already includes the previously agreed
improvements over the delivered report circuit:

| Component | Delivered report | This folder |
|---|---|---|
| `RE5` | 150 ohm | 220 ohm |
| `RC2` | 1 kohm | 1.5 kohm |
| `C2` | 100 uF | 470 uF |
| `R2` (TP5 to GND, output load) | none | 10 kohm |
| `R3` (amplified_triangular_wave to GND) | none | 10 kohm |
| `Cint`, `C3` (range) | 10 uF, 470 nF | switched: see table |

`R2 = 10 kohm` centres the output at 0 V and `R3 = 10 kohm` gives the filter
input node a dc path to ground, which removes the "sin_wave floating" warning
and centres TP4 at 0 V. Only warning left in the logs: "Node n004 is floating"
(the transformer primary / V9 loop, same as the original circuit; harmless).

## The frequency-range fix

A ganged 2-pole 3-way switch selects one capacitor for `Cint` and one for `C3`
at the same time:

| Switch position | Source frequency | `Cint` | `C3` | Filter corner fc = 1/(2*pi*R1*C3) |
|---|---|---|---|---|
| 1 | 100 Hz | 100 uF | 4.7 uF | 16.93 Hz |
| 2 | 1 kHz | 10 uF | 470 nF | 169.3 Hz |
| 3 | 10 kHz | 1 uF | 47 nF | 1.693 kHz |

Why it works (the two formulas that make the whole chain frequency dependent):

* Integrator: `Vpp_tri = V * T / (4 * Rint * Cint)`. When f is multiplied by k,
  T is divided by k; if `Cint` is also divided by k, the product `T / Cint`
  stays constant, so the triangle amplitude is unchanged.
* RC low-pass: harmonic n is attenuated roughly as `1/(n * 2*pi*R1*C3*f)`.
  When f is multiplied by k, dividing `C3` by k keeps `C3 * f` constant, so the
  harmonic ratios (distortion) are unchanged.

All other components are untouched: the coupling capacitors (`Csh`, `C6`, `Csh1`),
the transistor stages, `R1 = 2 kohm`, the supply and the load stay the same.
The square-wave source must be set to the frequency of the switch position
(100 Hz / 1 kHz / 10 kHz, 10 Vpp, 50 % duty).

### In a real build

Use a 2-pole 3-throw (or 2-pole 4-position with one unused) rotary or slide
switch:

* Pole A common -> top of `Cint` (bottom of `Cint` stays at ground); throws ->
  100 uF (pos 1), 10 uF (pos 2), 1 uF (pos 3).
* Pole B common -> node `sin_wave` (top of `C3`); throws -> 4.7 uF / 470 nF /
  47 nF to ground (matched with the same throw numbers on pole A).

In LTspice there is no switch symbol: the switch positions are represented by
the three schematic files, which differ only in `V1` period, `Cint` and `C3`.
The rest of each schematic is identical.

## Files

| File | Contents |
|---|---|
| `full_alt_100Hz.asc/.net/.raw/.log` | position 1: 100 Hz, Cint 100 uF, C3 4.7 uF |
| `full_alt_1kHz.asc/.net/.raw/.log` | position 2: 1 kHz, Cint 10 uF, C3 470 nF |
| `full_alt_10kHz.asc/.net/.raw/.log` | position 3: 10 kHz, Cint 1 uF, C3 47 nF |
| `measure_ranges.py` | reads the three `.raw` files and prints/writes the measured values |
| `results.json` | full measured results of `measure_ranges.py` |
| `plot_ranges.py`, `ranges_overview.png` | quick check plot: TP4 and TP5 over four periods in each range |

Run/re-run:

```bash
# open an .asc in LTspice and press Run, or headless (the circuits simulate in seconds):
wine "/home/cachy/.wine/drive_c/Program Files/ADI/LTspice/LTspice.exe" -b -netlist "Z:\\mnt\\G\\Circuit Simulation Laboratory\\LTspice_Final_Project\\full_alt_1kHz.asc"
wine "/home/cachy/.wine/drive_c/Program Files/ADI/LTspice/LTspice.exe" -b -Run    "Z:\\mnt\\G\\Circuit Simulation Laboratory\\LTspice_Final_Project\\full_alt_1kHz.net"

# measure all three runs:
"/mnt/G/Circuit Simulation Laboratory/spice/bin/python3" measure_ranges.py
# optional overview image:
"/mnt/G/Circuit Simulation Laboratory/spice/bin/python3" plot_ranges.py
```

### Simulation settings (why the `.tran` line differs per range)

| Range | `.tran` line | Saved window | What the window contains |
|---|---|---|---|
| 100 Hz | `.tran 0 1.5 1.46 100u uic` | 40 ms | 4 signal periods and 4 supply-ripple (100 Hz) periods |
| 1 kHz | `.tran 0 1.5 1.49 10u uic` | 10 ms | 10 signal periods and 1 supply-ripple period |
| 10 kHz | `.tran 0 1.5 1.496 1u uic` | 4 ms | 40 signal periods |

* The 1.5 s transient lets the bias settle. With `R3 = 10 kohm` the 0.5 s run
  used in the old report is no longer settled: at 0.49 s the Q4 base is 1.76 V
  instead of 1.93 V and TP5 THD reads 5.03 % instead of 4.44 %. Use the 1.5 s
  runs.
* The 4th number in `.tran` is the maximum timestep, set to period/100
  (100 u / 10 u / 1 u) so the FFT of four periods has 100 points per period.
  With the default timestep the 10 kHz run under-samples the waveform and the
  harmonic numbers are wrong.

## Verified results (from `measure_ranges.py`)

Signal values are averages over the first four signal periods; supply values
over a whole number of 100 Hz ripple periods.

| Quantity | 100 Hz | 1 kHz | 10 kHz | Old report (1 kHz) |
|---|---|---|---|---|
| TP1 Vpp | 10.000 | 10.000 | 10.000 | 10.000 |
| TP2 Vpp | 0.4897 | 0.4897 | 0.4897 | 0.4898 |
| TP3 Vpp, mean | 5.8695, 6.3528 V | 5.8936, 6.3532 V | 5.8863, 6.3560 V | 6.009, 6.239 V |
| TP3 THD | 11.63 % | 11.30 % | 11.31 % | 11.54 % |
| TP4 Vpp, mean | 0.7865, 0.0267 V | 0.7964, 0.0139 V | 0.7917, 0.0138 V | 0.799, 4.005 V |
| TP4 THD | 3.86 % | 3.70 % | 3.67 % | 3.69 % |
| **TP5 Vpp, mean** | **4.1960, 0.0033 V** | **4.2247, 0.0041 V** | **4.2087, -0.0019 V** | 4.087, 6.393 V |
| **TP5 THD** | **4.089 %** | **4.439 %** | **4.422 %** | 6.70 % |
| TP5 h2 / h3 / h5 (%) | 1.45 / 3.70 / 0.87 | 1.69 / 4.01 / 0.79 | 1.66 / 4.01 / 0.77 | 4.27 / 5.02 / 0.90 |
| Q4 VB / VE / VC | 1.931 / 1.266 / 9.479 V | 1.933 / 1.269 / 9.472 V | 1.935 / 1.271 / 9.466 V | 1.968 / 1.309 / 10.151 V |
| Q4 IC, min / max | 1.940 mA, 0.336 / 3.602 | 1.944 mA, 0.321 / 3.630 | 1.950 mA, 0.334 / 3.626 | 2.223 mA, 0.066 / 4.67 |
| |Av1| / |H| / |Av4| / |Av5| | 12.45 / 0.1651 / 5.37 / 0.9945 | 12.54 / 0.1654 / 5.38 / 0.9945 | 12.54 / 0.1652 / 5.38 / 0.9944 | 12.55 / 0.165 / 5.27 / 0.995 |
| Rail mean / ripple | 12.3878 V / 14.3 mVpp | 12.3877 V / 12.7 mVpp | (same supply; not measured in 4 ms window) | 12.386 V / 31.7 mVpp |
| C1 mean / ripple | 16.011 V / 0.566 Vpp | 16.011 V / 0.567 Vpp | (same supply) | 16.012 V / 0.566 Vpp |
| IRS / IZ / PZ | 30.20 / 18.67 mA / 231.3 mW | 30.19 / 18.66 mA / 231.1 mW | (same supply) | 30.22 / 18.42 mA / 228.2 mW |

The 1 kHz range (with the same components) measures TP5 = 4.225 Vpp, THD
4.44 %. The 100 Hz and 10 kHz ranges give the same shape: 4.196 Vpp / 4.09 %
and 4.209 Vpp / 4.42 %. The old report numbers (4.087 Vpp, 6.70 %, mean
6.393 V, rail ripple 31.7 mVpp) belong to the old circuit (RE5 150, RC2 1 k,
C2 100 u, no R2/R3) and to the 0.5 s run; they must be updated in the report.

## Notes for the updated report

* The circuit change is one sentence: `Cint` and `C3` are switched together
  in three 10:1 ranges (100 Hz / 1 kHz / 10 kHz) with a ganged 2-pole 3-way
  switch, keeping the integrator ratio `T/(Rint*Cint)` and the filter ratio
  `R1*C3*f` constant, so the triangle amplitude, filter corner ratio and
  output distortion are the same in every range.
* All other component values are unchanged from the improved circuit; the
  frequency is set on the square-wave source to the switch position.
* The extra improvements over the delivered report are the values in the first
  table: RE5 220 ohm and RC2 1.5 k remove the Q4 clipping (THD 6.70 -> 4.44 %),
  C2 470 uF cuts the rail ripple (31.7 -> 12.7 mVpp), R2 10 k centres TP5 at
  0 V, R3 10 k centres TP4 and removes the floating-node warning.
* The results are for the settled 1.5 s transient and a period/100 maximum
  timestep; update the report tables with the 1 kHz column (or all three
  columns) and the text accordingly.

## Project report

The final project report is in `latex_codes/signal_generator_project_final.tex`
and `latex_codes/signal_generator_project_final.pdf` (32 pp, A4, compiled with
`env pdflatex` twice: 0 errors, 0 Overfull/Underfull, 0 undefined references).
It covers the IC-free 1 kHz design: the circuit converts an external 1 kHz,
10 Vpp square wave into triangular and sinusoidal waves without any integrated
circuit, using the 1 kHz simulation data. The report has the seven guideline
sections numbered 1 to 7; Section 5.4 adds the C3 parameter-variation study and
Section 6.1 lists the limitations of the IC-free design.

* Theory figures: `latex_codes/figures_final/` (copied from the previous
  `full_alt` report folder).
* Schematic: `latex_codes/figures_final/full_alt_1kHz.pdf` (the 1 kHz
  schematic).
* Report graphs: the split single-pane LTspice exports
  `graphs_final/V(tp1).png`, `V(triangular_wave).png`,
  `V(amplified_triangular_wave).png`, `V(sin_wave).png`,
  `V(amplified_sin_wave).png` (Figs. 7--11), `12Vrail.png`, `V(n003).png`,
  `I(RS1).png`, `I(Dz1).png` (Figs. 12--15) and the C3-variation graphs
  `graphs_final/C3_330nF.png`, `C3_470nF.png`, `C3_680nF.png` (Fig. 17).
  `annotate_graphs.py` overlays the reported data points ("time,value" labels
  with arrows in the LTspice style, plus a Vpp/mean text in the pane corner)
  using the matching `.raw` file and keeps the unmarked originals in
  `graphs_final/orig/` (the earlier combined strips `waveforms_1kHz.png` and
  `supply_waveforms.png` are still regenerated there but are no longer used in
  the report).
* Parameter-variation runs: `variation/full_alt_1kHz_C3_330n.*` and
  `..._680n.*` (copies of the 1 kHz netlist with only C3 changed);
  `plot_variation.py` + `ltspice_theme.py` also produce `c3_variation.png`, an
  alternative combined TP4/TP5 view not used by the report.

Compile the report from `latex_codes/`:

```bash
cd latex_codes
env pdflatex -interaction=nonstopmode signal_generator_project_final.tex
env pdflatex -interaction=nonstopmode signal_generator_project_final.tex
```
