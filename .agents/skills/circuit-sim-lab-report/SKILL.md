---
name: circuit-sim-lab-report
description: Write Circuit Simulation Laboratory lab reports (course 0714-EEE-2102, University of Dhaka) as LaTeX-compiled PDFs that follow the official Report Writing Guideline — cover page + task sheet front matter, sections 1.1 Objective through 1.10 Reference, A4 Times New Roman 12 pt, 1.5 line spacing, IEEE references, % error analysis. Use whenever the user mentions writing, drafting, starting, continuing, fixing, or compiling a lab report or experiment report for this Circuit Simulation Lab, or wants simulation results (LTspice/PSpice exports, waveforms, schematics) turned into the report PDF — even if they never say the word "report".
---

# Circuit Simulation Lab Reports

The deliverable is one PDF per experiment: the instructor's cover page and task sheet as front matter, followed by the ten guideline sections (1.1 Objective → 1.10 Reference), typeset per the official formatting rules. Source lives in `<expN>/Lab_report_latex/report.tex`; the compiled `report.pdf` sits next to it. The authoritative spec is `Report Writing Guideline.pdf` at the workspace root.

Read `references/guideline.md` (the guideline digest) before drafting any section, and `references/latex-setup.md` when preamble or compile questions come up.

## Step 1 — Gather inputs

From the experiment folder `<expN>/`:

- `Intructions.txt` (note the spelling) — the instructor's per-experiment instructions
- `Cover_Page.pdf` — filled cover page → report page 1
- `2nd_page.pdf` — task sheet (CO–PO table + Expected Report Contents) → report page 2
- `Graphs/` — simulator `.txt` exports, rendered `.png`/`.pdf` figures, `plot_expN_*.py` scripts
- a schematic export/screenshot for section 1.6 — must be the *actual* simulation schematic, not a redrawn drawing

If the schematic export is missing, ask the user for it. When working autonomously, put a clearly labeled placeholder with a textual description of each circuit in 1.6 and a note that the real export must be inserted — never substitute a hand-redrawn diagram — and flag the gap in your final summary.

Name the simulator the way the course materials do. This course's cover page, task sheets, and manual say **PSpice** — use "PSpice" in report prose even when the raw exports come from LTspice or another SPICE tool; refer to the data files themselves as SPICE exports.

At the workspace root: `Manual.pdf` (theory/procedures for the experiments) and `Cover Page of Report.docx` (blank cover template).

Extract the text of `2nd_page.pdf` with `pdftotext -layout` and work from its Expected Report Contents: it says which guideline sections apply this time (e.g. whether 1.3 Design is needed) and what the analysis must cover (time constants, % error, parameter variation, …).

If `Cover_Page.pdf` or `2nd_page.pdf` is missing, ask the user for it instead of inventing front matter — those pages carry per-experiment dates, group members, and assigned tasks that cannot be derived from anything else in the workspace.

## Step 2 — Section map (fixed order)

Header block: experiment number + the full experiment name (copy it exactly from the task sheet/cover).

1. **Objective** — 2–4 items, action verbs (design, simulate, analyze, verify, investigate), naming the circuit/software concepts; no theory.
2. **Theory** — principle of operation, governing equations (numbered), parameter definitions, expected waveform behavior, assumptions; must explain *why* the circuit behaves as observed, not reproduce the textbook. It must also carry the complementary theoretical circuit diagram(s) and expected (idealized) graphs for the concepts it introduces — these are in addition to, and distinct from, the actual simulation schematic in 1.6. Those theoretical diagrams and graphs must be **taken from a textbook or from the internet**, never hand-drawn, and each one must be **cited in a footnote on the page where it appears** (see below).
3. **Design** — only if the experiment requires component/parameter selection; otherwise omit the section entirely.
4. **List of Components** — table with Sl. No. / Component–Instrument / Specification–Value / Quantity; include the simulation software.
5. **Working Procedure** — numbered steps, reproducible by another student; no results, no conclusions.
6. **Working Diagram** — the actual simulation schematic export, labeled. When the experiment requires netlists to be shown, place them in this section after the circuit diagram(s), never in Working Procedure.
7. **Calculation** — given values → equations → substitution → intermediate steps → final value with units; show the steps, not just the answer.
8. **Result Analysis** — figures, simulated vs theoretical comparison tables, % error, parameter-variation results. Every table must show how each value was obtained, as a chain in the cell itself: **formula = numbers inserted into that formula = result** (e.g. `V_p(out) = V_m − 2V_D = 100 − 1.4`, then on the next line `= 98.6 V`). A bare number is not acceptable. Every such value is also marked on the graph it came from.
9. **Discussion** — analysis, not a repeat of 1.8: why the waveforms look as they do, why simulated differs from theoretical, parameter effects, model limitations, practical significance.
10. **Reference** — IEEE style, numbered in order of first citation, access dates for online sources.

Which sections apply is decided by the task sheet's Expected Report Contents — but read it as an abridged *content checklist*, not the final outline (exp1's sheet lists 8 items with no Design section, and folds calculations under Result Analysis). The guideline's outline still governs the structure: keep Calculation as its own section even when the sheet folds it into Result Analysis, and delete the Design section entirely when the experiment involves no design work. Deleting a section block lets the template renumber the rest gaplessly (List of Components becomes 1.3) — that's the default; a numbering gap looks like an error. If the instructor grades strictly against the guideline's fixed labels instead, keep the guideline numbers by bumping the section counter over the gap (`\setcounter{section}{3}` before List of Components when Design is omitted).

**Component values.** Always specify standard values for circuit components — preferred E12/E24 resistor, capacitor, and inductor values, and common device ratings — in Design, List of Components, Calculation, and any schematic/netlist values quoted in the text. If a non-standard value is genuinely required, state why. Never present an arbitrary computed value (e.g. 3.213 kΩ) as the component to build or simulate: round it to the nearest standard value, and show the design and simulation against that value.

**Theory figures are sourced, not drawn.** Every circuit diagram and idealized graph in 1.2 comes from an external published source — a textbook chapter, a datasheet, a manufacturer application note, or a reputable teaching site. Do not redraw them in TikZ/circuitikz, do not sketch them by hand, and do not lift them from the simulator (the simulation schematic belongs in 1.6 only). The course textbooks are in `reference_books/` at the workspace root — Theraja (basic circuits), Boylestad, Sadiku, Floyd & Buchla (devices), Sedra & Smith (amplifiers). Extract the figure with `pdfimages`/`pdfseparate` + `pdftoppm` at ≥150 dpi, crop it tight, keep the source's own labels intact (never relabel a published figure), and save it in `Graphs/` as `theory_<topic>.png`. When no textbook carries the exact figure, take it from the internet — prefer Wikipedia/Wikimedia, university course pages, or a manufacturer's app note — and record the URL plus the access date.

**Each theory figure gets a page-local footnote.** The footnote states the full bibliographic source and pinpoints where the figure came from: author(s), title, edition, publisher, year, and page/figure number — or, for an online figure, the page title, site, URL, and access date. Type it so it lands on the same page as the image (Step 3 has the LaTeX pattern); a reference that drifts to another page does not satisfy the requirement. Add the same source to 1.10 as a numbered IEEE entry and start the footnote with that number, e.g. `\footnotetext{[3] Fig. 1-12 from A. S. Sedra and K. C. Smith, \emph{Microelectronic Circuits}, 7th ed., Oxford Univ. Press, 2015, p. 34.}`. One footnote per figure, even when two figures share a source.

**Result Analysis tables read "formula = substitution = result".** Each theoretical cell is the whole derivation, stacked over two lines: line 1 names the quantity, writes the formula, and substitutes the numbers into it (`V_{p(out)} = V_m - 2V_D = 100 - 1.4`); line 2 is the answer (`= 98.6 V`). Use `aligned` in the cell, as exp4's Tables 4.x do — those are the model to copy:

```latex
\begin{tabular}{|>{\raggedright\arraybackslash}p{2.7cm}|c|c|c|}
  \hline
  \textbf{Quantity} & \textbf{Theoretical Value} & \textbf{Simulated} & \textbf{\% Error} \\
  \hline
  Peak output voltage & $\begin{aligned}V_{p(\mathrm{out})} &= V_m-2V_D = 100-1.4 \\ &= \SI{98.6}{\volt}\end{aligned}$ & \SI{98.62}{\volt} & $0.02$ \\
  \hline
\end{tabular}
```

- Column set: `Quantity | Theoretical Value | Simulated | % Error` when simulated readings are compared; `Quantity | Theoretical Value` when the table is pure calculation and has no simulated counterpart. There is no separate "Formula" or "Calculation" column — the chain lives inside the value cell.
- Quantity column `>{\raggedright\arraybackslash}p{2.7cm}`, value columns `c`; `\footnotesize`, `\renewcommand{\arraystretch}{1.7}` (2-line cells) or up to 2.6 when a cell needs three or four lines, `\setlength{\extrarowheight}{5pt}`, and `\setlength{\tabcolsep}{12pt}`–`17pt` to spread the centred columns.
- Keep every chain on two lines where possible; a third line is acceptable only when the substitution is genuinely long. Never let a chain run past the text block — break it at a second `=` rather than dropping below `\footnotesize`.
- Inputs given in the problem and values read straight off a trace need no chain: `Peak input voltage | $V_m = \SI{100}{\volt}$` and the simulated column hold plain values. If a simulated value is itself derived from the data (a difference of peaks, a crossing time), show that derivation in the simulated cell the same way.
- The % Error column holds the plain number from (Theoretical − Simulated)/Theoretical × 100; the formula is stated once in the text and does not need repeating in every row.
- Word-styled grid per the house rule ([[word-style-table-preference]]): full black frame, `\hline` under every row, bold header — exp4's tables have no header shading, so follow the report's own table family rather than adding one to a single table.

**Every reported data point is marked on its graph.** Any value that appears in the report — a time constant read at the 63.2% crossing, a peak or valley, a breakdown voltage, a slope pair, a clamp level, an operating point, a cutoff crossing — must be visibly marked on the figure it was taken from: a marker at the point and a short label giving the value (`63.2\% at 98 ms`, `$V_P = \SI{98.62}{\volt}$`, `clamp $+\SI{5.30}{\volt}$`). Two points that define a difference or slope are both marked, with the segment or the two values labelled. This is the visual counterpart of the chained tables: a reader must be able to see where each number came from without guessing at the trace.

- Do the marking inside the plot script, from the same array and the same index that produced the table value — never by hand-editing the image afterwards, and never mark an eyeballed position that disagrees with the quoted figure.
- Only mark points the report actually uses. Decorative marker runs along a whole trace (the `markevery` squares/diamonds in `plot_exp1_1.py`) do not satisfy this; the reported point gets its own distinct marker (filled, or hollow in the trace colour) plus its label.
- Where a quantity is quoted from a different trace than the one plotted (diode drop, capacitor current), add that trace or add a second panel — do not leave the number with no figure.
- If a value has no graph to be marked on, either the report gains no such figure or the value does not belong in the table.

All figures in this style come from `plot_expN_*.py`; label placement and legibility follow the plot conventions (hollow markers, distinct colours, `ltspice_legend()` below the axis, "Time (ms)" / "Voltage (V)" axis labels).

The % error definition, per-section details, and the guideline's own examples are in `references/guideline.md`.

## Step 3 — Produce the LaTeX

1. Copy `assets/template.tex` from this skill to `<expN>/Lab_report_latex/report.tex` (create the folder if absent). If a `report.tex` already exists there, treat it as the working draft: diff it against the template and bring over only the template's preamble/header improvements, preserving filled content — don't blindly overwrite. Clean out stale build artifacts (`.aux`/`.log`/`.out`, old `pg-*.png` renders) so verification reflects the current build alone. The template already implements every formatting rule — fill and adapt it; don't restructure the section order or numbering.
2. Set `\newcommand{\expnumber}{N}` in the preamble to the experiment number (sections then number N.1 … N.10), and fill the header block (`Experiment No. \expnumber` + the full experiment name copied exactly from the task sheet/cover). Check the front-matter paths (`../Cover_Page.pdf`, `../2nd_page.pdf` relative to `Lab_report_latex/`).
3. Figures: prefer the rendered PNGs in `Graphs/` (`\graphicspath` in the template already points there). If an export has no figure yet, write a `plot_expN_*.py` script in `Graphs/` modeled on `plot_exp1_1.py` (the polished exemplar — files named `*_claude.py` are earlier drafts) — overlaid traces, distinct colors, hollow markers, LTspice-style legend below the axis (`ltspice_legend()`), "Time (ms)" (t × 1e3) and "Voltage (V)" axis labels. Mark every reported data point in the script (see Step 2): a distinct `ax.plot([t], [v], marker=..., mfc="white", mec=trace_colour)` at the exact array index the table value came from, plus `ax.annotate("<value>", xy=(t, v), xytext=(...), arrowprops=dict(arrowstyle="->"))` placed clear of the trace; for a two-point difference mark both points and label the pair. Run plot scripts with `MPLBACKEND=Agg` (no display server here). Verify a plot by introspecting the figure inside the script (e.g. assert on line data and axis labels) — image viewing is unreliable in this environment, so don't depend on it; also assert that each reported point's annotation exists at the value the table prints, so figure and table cannot drift apart.
4. Theory figures: place each with `[H]` (the `float` package is already loaded) so it cannot drift away from its footnote, and emit the citation as `\protect\footnotemark` inside the caption plus a `\footnotetext` immediately after `\end{figure}` — a `\footnote` written inside the float body is typeset with the float and lands on the wrong page or is dropped. The `\protect` is mandatory: `hyperref` expands caption text for the PDF outline, and an unprotected `\footnotemark` aborts the compile with `Argument of \Hy@tempa has an extra }`. The pair keeps the same number automatically because `\footnotemark` steps the counter and `\footnotetext` reuses it:

   ```latex
   \begin{figure}[H]
     \centering
     \includegraphics[width=0.6\textwidth]{theory_rlc_series.png}
     \caption{Series RLC circuit used in the analysis\protect\footnotemark}
     \label{fig:theory-rlc}
   \end{figure}
   \footnotetext{[2] Fig. 14-3 from R. L. Boylestad, \emph{Introductory
     Circuit Analysis}, 12th ed., Pearson, 2010, p. 611.}
   ```

   Cite the figure in the theory prose itself (`as shown in Fig.~\ref{fig:theory-rlc}`) as well as through the footnote. If the image must not float at all (a theory page already near full), the same `\footnotemark`/`\footnotetext` pair works inside a plain `center` block.
5. Raw `.txt` exports are the primary data source for sections 1.7 and 1.8 — figures alone aren't enough. Read them with numpy (`np.genfromtxt(..., delimiter="\t", skip_header=1)`; the first column is time in seconds — the existing plot scripts show the exact format) and derive simulated quantities from the waveform data: a time constant is the interval from the switching instant to where the trace reaches 1 − e⁻¹ ≈ 63.2% of its final value on charging (or falls to e⁻¹ ≈ 36.8% on discharging), read off by interpolation; sinusoid steady-state amplitude and phase come from comparing output and input at corresponding zero crossings or peaks. Compute derived values from the data array, never by eyeballing the plot. These measured values feed the comparison tables and % error columns.
6. Compile from `Lab_report_latex/`:

   `env pdflatex -interaction=nonstopmode report.tex`

   Run it twice (labels and references resolve on the second pass). The `env` prefix is mandatory in this sandbox: a direct `pdflatex` call inherits a mangled program name and dies with `I can't find the format file 'ZCode-….AppImage.fmt'`. Seeing that error means `env` was skipped.

## Step 4 — Verify before handing over

- Clean compile: no errors in `report.log`, no undefined references after the second pass, and no Overfull/Underfull box warnings (`grep -cE "Overfull|Underfull" report.log` returns 0). Judge success by `report.log` and the exit code of the pdflatex call itself — piping pdflatex output through `tail`/`head` masks a nonzero exit status as 0.
- `pdfinfo report.pdf`: A4 paper (595 × 842 pts); page count = 2 front-matter pages + body.
- `pdftotext -f 1 -l 2 report.pdf -`: page 1 is the cover, page 2 the task sheet.
- Body text extract shows sections in guideline order (N.1 → N.10, or gapless after omissions); every figure and table is numbered, captioned (figures below, tables above), and referred to in the prose; equations are numbered.
- Fonts: `pdffonts report.pdf` — body pages show TeXGyreTermesX/newtx (Times look-alike); front-matter pages keep the original embedded fonts from the instructor PDFs.
- Completeness: `pdftotext report.pdf - | grep -n "\.\.\."` (and a scan of report.tex for "TODO" / bracketed placeholder notes) must come up empty — a report full of template placeholders passes every check above while being unfinished. Cross-check the body against the task sheet's Expected Report Contents so no required result (e.g. initial-charge calculation, parameter variation) is missing.
- Content pass: objectives use action verbs; the procedure contains no results; the discussion doesn't restate the result tables; % error = (Theoretical − Simulated)/Theoretical × 100; references are IEEE-styled.
- Result-table working: in every 1.8 table, each computed row's value cell reads `formula = numbers substituted = result` across two lines (a `Quantity | Theoretical Value` pair, plus `Simulated`/`% Error` columns when a comparison). Pick one row per table and recompute it from the printed chain — if line 1 does not substitute real numbers into the stated formula, or line 2 does not follow from line 1, the table fails. Inputs and trace readings are allowed to be plain values; anything derived must show its chain. Check the % error of each row from its own theoretical/simulated pair. Layout: `\footnotesize`, `\arraystretch` 1.7–2.6, `\extrarowheight` 5pt, quantity column `p{2.7cm}`, full black frame, `\hline` under every row, no table wider than the text block.
- Marked data points: every value quoted in 1.7/1.8 and in the prose has a visible marker and label on its figure. Walk the comparison table row by row and point at the figure where each reading sits; a value with no marked point fails. Check that the marked coordinate equals the printed value (assert it in the plot script from the same array index), that the label is legible and does not sit on the trace, and that points read from a different trace have a figure showing that trace. Decorative marker runs along a trace do not count.
- Theory-figure provenance: every diagram/graph in 1.2 traces to a named textbook page or URL (no TikZ/hand-drawn figures, no simulator schematics reused in 1.2). Count the `theory_*` images against the `\footnotetext` calls in `report.tex` — one each, no orphans — and confirm every source named in a footnote also appears as a numbered entry in 1.10. Then check placement on the built PDF: for each theory figure page, `pdftotext -f P -l P report.pdf -` must show the image's caption **and** its source footnote text on that same page. A footnote that spilled to the next page fails the requirement — fix by tightening the surrounding text or dropping `[H]` to a `center` block.
- Section break quality check: no section or subsection may start at the end of a page — a heading sitting at the bottom of a page with little or no body text beneath it before the page break. Walk the built PDF page by page (`pdftotext -f P -l P -layout report.pdf -`, or check each `\section`/`\subsection` heading's position on its page): if a new section or subsection begins at the end of a page (heading alone, or heading plus only a line or two before the page ends), edit `report.tex` to make that section/subsection start on the next page instead — insert a `\newpage` immediately before its `\section`/`\subsection` command — and recompile. Repeat until no heading is stranded at a page foot.
- Visual page rendering (`pdftoppm -png -r 60` + Read on the PNGs) may or may not display in a given session — in this model it doesn't, so treat the programmatic checks above as the gate; other agents can view rendered pages, in which case a quick look at 2–3 pages is a reasonable extra.

## Common pitfalls

- Theory section becomes a textbook dump instead of explaining the observed behavior.
- Discussion repeats Result Analysis numbers instead of interpreting them.
- Results or conclusions leak into the Working Procedure.
- A netlist listing placed in Working Procedure, or anywhere other than under Working Diagram after its circuit diagram(s).
- % error computed as simulated-over-theoretical, or with the subtraction flipped.
- The simulation software missing from the components table.
- A hand-redrawn schematic instead of the actual simulation export.
- Theory diagrams/graphs drawn in TikZ or lifted from the simulator instead of taken from a textbook or online source, or published figures relabeled to match the experiment.
- A theory figure with no footnote, with the footnote on a later page than the image, or with a footnote whose source never reaches 1.10.
- A Result Analysis table of bare numbers — theoretical, simulated and % error columns with no formula and no substitution, so the reader has to trust values they cannot check.
- A theoretical cell that states the formula and then jumps to the answer without inserting the numbers (`τ = RC` / `= 0.1 s`), or one that splits the chain into a separate Formula column when a single value column could hold it whole.
- A % error column that does not match its own theoretical/simulated pair, or a value read off a trace presented as if it had been calculated.
- A table value with no marked point on its graph, or a marker whose position disagrees with the number printed in the table.
- A figure that marks a decorative sample run instead of the specific points the report uses.
- A section or subsection heading stranded at the bottom of a page, with the section body only resuming overleaf — the heading should begin on the next page.
