"""LTspice-style theme for Matplotlib (light, custom colour scheme).

Quick start:
    import ltspice_theme as lt
    fig, ax = lt.overlay(t, {"V(in)": vin, "V(out)": vout})          # one pane
    fig, axs = lt.stacked(t, [{"V(in)": vin}, {"V(out)": vout}])     # one pane per dict
    plt.show()

Or style your own figure:
    lt.apply()
    fig, axs = lt.figure(2)
    axs[0].plot(t, vin, color=lt.GREEN, label="V(in)")
    axs[1].plot(t, vout, color=lt.BLUE, label="V(out)")
    lt.finish(fig, xunit="s", yunit=["V", "V"])
"""
import math
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator, MultipleLocator, FixedLocator

# Colours sampled from the reference screenshots
GREEN, BLUE, RED, TEAL = "#00ff00", "#0000ff", "#ff0000", "#00afaf"
MAGENTA, GREY, DARK_GREEN, MAROON = "#ff00ff", "#808080", "#008000", "#800000"
INACTIVE = "#969696"          # frame and tick labels of unselected panes
CYCLE = [GREEN, BLUE, RED, TEAL, MAGENTA, GREY, DARK_GREEN, MAROON]

DPI = 96
SIZE_PX = (1916, 894)         # size of the reference screenshots

RC = {
    "figure.dpi": DPI, "savefig.dpi": DPI,
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Liberation Serif", "Tinos", "DejaVu Serif"],
    "font.weight": "bold", "font.size": 10,
    "text.color": "black",
    "axes.edgecolor": "black", "axes.linewidth": 1.5, "axes.grid": False,
    "axes.prop_cycle": mpl.cycler(color=CYCLE),
    "axes.xmargin": 0, "axes.ymargin": 0,
    "axes.autolimit_mode": "round_numbers",
    "axes.unicode_minus": False,
    "lines.linewidth": 1.5, "lines.antialiased": False, "patch.antialiased": False,
    "xtick.direction": "out", "ytick.direction": "out",
    "xtick.major.size": 4.5, "ytick.major.size": 4.5,
    "xtick.major.width": 1.5, "ytick.major.width": 1.5,
    "xtick.major.pad": 0.5, "ytick.major.pad": 0.5,
    "xtick.color": "black", "ytick.color": "black",
}


def apply():
    """Apply the theme globally."""
    mpl.rcParams.update(RC)


def context():
    """Temporary theme:  with lt.context(): ..."""
    return mpl.rc_context(RC)


def figure(npanes=1, size_px=SIZE_PX, **kwargs):
    """Create a figure with vertically stacked panes sharing the x axis."""
    apply()
    fig, axs = plt.subplots(npanes, 1, sharex=True, squeeze=False,
                            figsize=(size_px[0] / DPI, size_px[1] / DPI), **kwargs)
    return fig, list(axs[:, 0])


# ---------- engineering-unit tick labels ----------
def _prefix(vmax, unit):
    if unit == "dB" or not unit or vmax == 0:
        return 1.0, ""
    for scale, p in ((1e9, "G"), (1e6, "Meg"), (1e3, "K"), (1, ""),
                     (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p")):
        if vmax >= scale * 0.999999:
            return scale, p
    return 1e-12, "p"


def _format_axis(axis, unit):
    """Labels are worked out at draw time, so they follow zooming and new limits."""
    def fmt(v, _pos):
        limits = axis.get_view_interval()
        lo, hi = sorted(limits)
        scale, p = _prefix(max(abs(lo), abs(hi)), unit)
        pad = (hi - lo) * 1e-9
        ticks = [t for t in axis.get_majorticklocs() if lo - pad <= t <= hi + pad]
        decimals = 0
        while decimals < 6 and any(abs(t / scale - round(t / scale, decimals)) > 1e-6 for t in ticks):
            decimals += 1
        v = 0.0 if abs(v / scale) < 1e-9 else v / scale
        return f"{v:.{decimals}f}{p}{unit}"

    axis.set_major_formatter(FuncFormatter(fmt))


def set_range(ax, lo, hi, step, axis="y"):
    """LTspice-like manual range: ticks start at `lo` and repeat every `step`."""
    n = int(math.floor((hi - lo) / step + 1e-6))
    getattr(ax, f"set_{axis}lim")(lo, hi)
    getattr(ax, f"{axis}axis").set_major_locator(FixedLocator([lo + i * step for i in range(n + 1)]))


def _fit_y(ax, npanes):
    """Tight LTspice-style y range. Skipped if you have already set the limits."""
    if not ax.get_autoscaley_on():
        return
    lo, hi = ax.dataLim.intervaly
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
        return
    raw = (hi - lo) / (10 if npanes == 1 else 6 if npanes <= 3 else 5)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 4, 5, 6, 8, 10) if m * mag >= raw * 0.999)
    snap = step if npanes == 1 else step / 2
    set_range(ax, math.floor(lo / snap + 1e-6) * snap, math.ceil(hi / snap - 1e-6) * snap, step)


# ---------- layout and decoration ----------
def _layout(fig):
    axs = fig._lt_axes
    W, H = fig.get_size_inches() * DPI          # layout is computed in 96-dpi pixels
    renderer = fig.canvas.get_renderer()
    label_w = max((t.get_window_extent(renderer).width * DPI / fig.dpi
                   for ax in axs for t in ax.get_yticklabels() if t.get_text()), default=25)
    left, right, top, bottom, gap = label_w + 8, 18, 17, 24, 20
    h = (H - top - bottom - gap * (len(axs) - 1)) / len(axs)
    for i, ax in enumerate(axs):
        y0 = H - top - i * (h + gap) - h
        ax.set_position([left / W, y0 / H, (W - left - right) / W, h / H])


def finish(fig, xunit="s", yunit="V", active=None):
    """Add unit labels, coloured trace names, pane frames and LTspice spacing.

    yunit  : one string, or a list with one per pane
    active : index of the black (selected) pane; the others are drawn grey.
             Default: the third pane if there are several, otherwise the only one.
    """
    axs = fig._lt_axes = [a for a in fig.axes]
    units = [yunit] * len(axs) if isinstance(yunit, str) else list(yunit)
    if active is None:
        active = min(2, len(axs) - 1)

    for i, (ax, unit) in enumerate(zip(axs, units)):
        colour = "black" if i == active else INACTIVE
        for spine in ax.spines.values():
            spine.set_color(colour)
        ax.tick_params(colors=colour, labelcolor=colour)
        # only the bottom pane carries the time / frequency scale
        ax.tick_params(axis="x", bottom=i == len(axs) - 1, labelbottom=i == len(axs) - 1)

        _fit_y(ax, len(axs))
        if not isinstance(ax.xaxis.get_major_locator(), (FixedLocator, MultipleLocator)):
            ax.xaxis.set_major_locator(MaxNLocator(nbins=10, steps=[1, 2, 4, 5, 10]))
        _format_axis(ax.xaxis, xunit)
        _format_axis(ax.yaxis, unit)

        # trace names, evenly spread above the pane
        traces = [l for l in ax.get_lines() if not l.get_label().startswith("_")]
        for k, line in enumerate(traces):
            ax.annotate(line.get_label(), xy=((k + 0.5) / len(traces), 1),
                        xycoords="axes fraction", xytext=(0, 1.5), textcoords="offset points",
                        ha="center", va="bottom", color=line.get_color(),
                        annotation_clip=False)
    _layout(fig)
    fig.canvas.mpl_connect("resize_event", lambda _e: _layout(fig))
    return fig


# ---------- one-call helpers ----------
def _draw(ax, x, traces, colours):
    for label, y in traces.items():
        ax.plot(x, y, label=label, color=next(colours))


def _colours(colors):
    from itertools import cycle
    return cycle(colors or CYCLE)


def stacked(x, panes, xunit="s", yunit="V", colors=None, size_px=SIZE_PX, active=None):
    """panes: list of {label: y} dicts, one dict per pane."""
    fig, axs = figure(len(panes), size_px)
    colours = _colours(colors)
    for ax, traces in zip(axs, panes):
        _draw(ax, x, traces, colours)
    finish(fig, xunit, yunit, active)
    return fig, axs


def overlay(x, traces, xunit="s", yunit="V", colors=None, size_px=SIZE_PX):
    """All traces {label: y} in a single pane."""
    fig, axs = stacked(x, [traces], xunit, yunit, colors, size_px)
    return fig, axs[0]
