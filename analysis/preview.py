"""Static PNG preview of the cockpit (matplotlib). Tableau and Power BI are built from the same CSVs."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

BLUE, GREY, RED = "#2a78d6", "#b5b4ac", "#d03b3b"
INK, MUTED, SURFACE, GRID = "#0b0b0b", "#52514e", "#fcfcfb", "#e8e7e2"


def style(ax, title, grid="y"):
    ax.set_title(title, loc="left", fontsize=11, color=INK, fontweight="bold")
    ax.set_facecolor(SURFACE)
    ax.grid(axis=grid, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelsize=8.5, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GREY)


def draw(summary, pareto, capacity, chart, spike_wc, headline, path):
    """Four panels: OEE per station, bottleneck downtime, capacity vs demand, control chart."""
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.6), facecolor=SURFACE)
    bottleneck = summary.work_center_id.iloc[0]
    fig.suptitle(headline, x=0.01, ha="left", fontsize=13, fontweight="bold", color=INK)

    ax = axes[0, 0]
    data = summary.sort_values("oee", ascending=False)
    colours = [RED if wc == bottleneck else GREY for wc in data.work_center_id]
    ax.barh(data.work_center_id, data.oee * 100, color=colours, height=0.6)
    for y, row in enumerate(data.itertuples()):
        label = f"OEE {row.oee:.0%}  |  utilisation {row.utilisation:.0%}"
        if row.work_center_id == bottleneck:
            label += "  |  BOTTLENECK"
        ax.text(row.oee * 100 + 1, y, label, va="center", fontsize=8.5, color=INK)
    ax.set_xlim(0, 150)
    ax.set_xticks([0, 25, 50, 75, 100])
    style(ax, "OEE by work centre, last 8 weeks (%)", grid="x")

    ax = axes[0, 1]
    data = pareto[pareto.work_center_id == bottleneck]
    names = [r.replace("_", " ").title() for r in data.downtime_reason]
    ax.barh(names[::-1], data.downtime_h[::-1], color=BLUE, height=0.6)
    for y, row in enumerate(data[::-1].itertuples()):
        ax.text(row.downtime_h + 2, y, f"{row.downtime_h:.0f} h  (cum. {row.cumulative_share:.0%})",
                va="center", fontsize=8.5, color=INK)
    ax.set_xlim(0, data.downtime_h.max() * 1.45)
    style(ax, f"Downtime Pareto at {bottleneck}, 26 weeks (hours)", grid="x")

    ax = axes[1, 0]
    data = capacity[capacity.work_center_id == bottleneck]
    ax.fill_between(data.week_start, data.effective_low_h, data.effective_high_h,
                    color=GREY, alpha=0.3, linewidth=0, label="Effective range (weekly OEE p10-p90)")
    series = [("available_h", "Calendar hours", GREY, "-"), ("effective_h", "Effective (x OEE)", INK, "-"),
              ("required_h", "Required by build plan", BLUE, "-"),
              ("forecast_h", "Trend forecast of demand", BLUE, "--")]
    for column, label, colour, line in series:
        ax.plot(data.week_start, data[column], color=colour, linestyle=line, linewidth=2, label=label)
    ax.fill_between(data.week_start, data.effective_h, data.required_h,
                    where=data.required_h > data.effective_h, color=RED, alpha=0.18,
                    linewidth=0, label="Gap", interpolate=True)
    ax.set_ylim(0, 290)
    ax.legend(fontsize=8, frameon=False, ncol=2, loc="upper left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    style(ax, f"{bottleneck}: required vs available hours per week, next 12 weeks")

    ax = axes[1, 1]
    data = chart[chart.work_center_id == spike_wc]
    ax.plot(data.week_start, data.p * 100, color=BLUE, linewidth=2, marker="o", markersize=4, label="Defect rate")
    ax.step(data.week_start, data.ucl * 100, where="mid", color=MUTED, linewidth=1.2, linestyle="--",
            label="Upper control limit")
    ax.plot(data.week_start, data.centre * 100, color=GREY, linewidth=1.2, label="Average")
    for row in data[data.out_of_control].itertuples():
        ax.plot(row.week_start, row.p * 100, "o", color=RED, markersize=9)
        ax.annotate(f"Spike: week of {row.week_start:%d %b}, {row.p:.0%}",
                    (row.week_start, row.p * 100), xytext=(-10, 4), textcoords="offset points",
                    ha="right", fontsize=8.5, color=INK)
    ax.set_ylim(-2, data.p.max() * 100 * 1.12)
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    style(ax, f"Defect-rate control chart, {spike_wc} (%)")

    fig.text(0.01, 0.01, "SYNTHETIC DATA – generated for demo. Python preview of the cockpit.",
             fontsize=9, color=MUTED)
    fig.tight_layout(rect=(0, 0.025, 1, 0.95))
    fig.savefig(path, dpi=160, facecolor=SURFACE)
    plt.close(fig)
