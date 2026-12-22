"""KPI formulas. Every ratio is "sum first, then divide" so that big jobs weigh more.

OEE (Overall Equipment Effectiveness) = Availability x Performance x Quality.
It answers: of the time a station was loaded with work, what share produced good parts
at the standard speed?
"""
import numpy as np
import pandas as pd


def safe_ratio(numerator, denominator):
    return numerator / denominator if denominator else np.nan


def oee(events):
    """OEE for a set of valid events.

    Needs columns: duration_h, downtime_h, ideal_h, total_qty, good_qty.
    good_qty counts first-pass good units only (reworked units are not "good").
    """
    loaded = events.duration_h.sum()
    run = loaded - events.downtime_h.sum()
    availability = safe_ratio(run, loaded)
    performance = safe_ratio(events.ideal_h.sum(), run)
    quality = safe_ratio(events.good_qty.sum(), events.total_qty.sum())
    return {"availability": availability, "performance": performance, "quality": quality,
            "oee": availability * performance * quality}


def first_pass_yield(inspections):
    """Share of inspected units that passed the first time."""
    return safe_ratio((inspections.result == "PASS").sum(), len(inspections))


def scrap_rate(inspections):
    """Share of inspected units that had to be thrown away."""
    return safe_ratio((inspections.disposition == "SCRAP").sum(), len(inspections))


def rolled_throughput_yield(yields):
    """Probability a unit passes every step of its routing first time."""
    return float(np.prod(list(yields)))


def throughput(events):
    """Units that left the step (good or reworked)."""
    return int(events.good_qty.sum() + events.rework_qty.sum())


def utilisation(loaded_hours, capacity_hours):
    return safe_ratio(loaded_hours, capacity_hours)


def lead_times(orders, operations):
    """Clock days from ERP release to the end of the last MES operation, completed orders only."""
    last_end = operations.groupby("order_id").end_time.max()
    done = orders[orders.status == "COMPLETED"].copy()
    done["finished_at"] = done.order_id.map(last_end)
    done = done.dropna(subset=["finished_at"])
    done["lead_time_days"] = (done.finished_at - done.release_date).dt.total_seconds() / 86400
    done["on_time"] = done.finished_at <= done.due_date
    return done


def add_week(table, column):
    """Add week_start = the Monday of the week containing table[column]."""
    day = table[column].dt.normalize()
    return table.assign(week_start=day - pd.to_timedelta(day.dt.dayofweek, unit="D"))


def weekly_kpis(operations, inspections, work_centres):
    """One row per work centre and week."""
    ops = add_week(operations[operations.is_valid], "start_time")
    checks = add_week(inspections, "inspected_at")
    capacity = work_centres.set_index("work_center_id").weekly_capacity_hours
    quality = {key: (first_pass_yield(g), scrap_rate(g))
               for key, g in checks.groupby(["work_center_id", "week_start"])}
    rows = []
    for (wc, week), group in ops.groupby(["work_center_id", "week_start"]):
        fpy, scrap = quality.get((wc, week), (np.nan, np.nan))
        rows.append({"work_center_id": wc, "week_start": week, **oee(group),
                     "first_pass_yield": fpy, "scrap_rate": scrap,
                     "throughput_units": throughput(group),
                     "loaded_hours": group.duration_h.sum(),
                     "capacity_hours": capacity[wc],
                     "utilisation": utilisation(group.duration_h.sum(), capacity[wc]),
                     "avg_queue_h": group.queue_h.mean()})
    return pd.DataFrame(rows)
