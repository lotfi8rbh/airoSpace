"""Statistical process control: the p-chart (Shewhart control chart for a defect rate).

A control chart separates normal random variation from a real change. The upper limit is set
where chance alone would exceed it only 0.135 % of the time (the usual "3 sigma" level).
Weekly samples are small here (8-40 units), so the limit comes from the exact binomial
distribution: the textbook shortcut p + 3*sqrt(p(1-p)/n) raises false alarms with small n.
"""
import pandas as pd
from scipy.stats import binom

from analysis.kpis import add_week


def p_chart(table, false_alarm=0.00135):
    """table: columns defects, inspected (one row per week). Adds p, centre, ucl, out_of_control.

    The average is recomputed without the flagged weeks, so that a spike does not inflate
    its own limit. Repeat until the set of flagged weeks stops changing.
    """
    table = table.copy()
    table["p"] = table.defects / table.inspected
    flagged = pd.Series(False, index=table.index)
    while True:
        base = table[~flagged]
        centre = base.defects.sum() / base.inspected.sum()
        # largest number of defects still explained by chance, as a share of the week's sample
        limit = binom.ppf(1 - false_alarm, table.inspected, centre)
        ucl = pd.Series(limit, index=table.index) / table.inspected
        new_flags = table.defects > limit
        if new_flags.equals(flagged):
            break
        flagged = new_flags
    return table.assign(centre=centre, ucl=ucl, out_of_control=flagged)


def defect_control_chart(inspections, start, end):
    """One p-chart per work centre over the analysed weeks."""
    checks = inspections[(inspections.inspected_at >= start) & (inspections.inspected_at < end)]
    checks = add_week(checks, "inspected_at").assign(defect=lambda t: t.result == "FAIL")
    weekly = (checks.groupby(["work_center_id", "week_start"])
              .agg(defects=("defect", "sum"), inspected=("defect", "size")).reset_index())
    return pd.concat([p_chart(g) for _, g in weekly.groupby("work_center_id")], ignore_index=True)
