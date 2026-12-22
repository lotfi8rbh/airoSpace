"""Find the bottleneck: the work centre that limits the output of the whole line.

Theory of Constraints: an hour lost at the bottleneck is an hour lost for the whole plant,
while an hour saved elsewhere changes nothing. Two symptoms: very high utilisation
(loaded hours / capacity hours) and a long queue of work waiting in front of it.
"""
import pandas as pd

from analysis.kpis import add_week, oee, utilisation

RECENT_WEEKS = 8


def recent_operations(operations, end, weeks=RECENT_WEEKS):
    ops = operations[operations.is_valid]
    return ops[(ops.start_time >= end - pd.Timedelta(weeks=weeks)) & (ops.start_time < end)]


def summarise(operations, work_centres, end, weeks=RECENT_WEEKS):
    """Rank work centres over the last weeks. Rank 1 (highest utilisation) is the bottleneck."""
    recent = recent_operations(operations, end, weeks)
    capacity = work_centres.set_index("work_center_id").weekly_capacity_hours * weeks
    rows = []
    for wc, group in recent.groupby("work_center_id"):
        rows.append({"work_center_id": wc, **oee(group),
                     "utilisation": utilisation(group.duration_h.sum(), capacity[wc]),
                     "avg_queue_h": group.queue_h.mean(),
                     "downtime_h": group.downtime_h.sum()})
    table = pd.DataFrame(rows).sort_values("utilisation", ascending=False).reset_index(drop=True)
    table["rank"] = table.index + 1
    table["is_bottleneck"] = table["rank"] == 1
    table["longest_queue"] = table.avg_queue_h == table.avg_queue_h.max()
    return table


def downtime_pareto(operations):
    """Downtime hours per work centre and reason, biggest first, with cumulative share."""
    table = (operations[operations.is_valid].dropna(subset=["downtime_reason"])
             .groupby(["work_center_id", "downtime_reason"], as_index=False).downtime_h.sum()
             .sort_values(["work_center_id", "downtime_h"], ascending=[True, False]))
    by_wc = table.groupby("work_center_id").downtime_h
    table["cumulative_share"] = by_wc.cumsum() / by_wc.transform("sum")
    return table.reset_index(drop=True)
