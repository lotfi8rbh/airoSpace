"""Capacity planning for the 12-week build plan.

Required hours  = sets in the plan x BOM quantity x routing standard hours.
Effective hours = calendar capacity x recent OEE (what the station really delivers).
Gap             = required - effective (positive means the plan cannot be met).

A linear trend fitted on past order releases gives a second opinion on demand, with a
prediction interval, and is compared to a moving average on held-out weeks.
"""
import numpy as np
import pandas as pd
import statsmodels.api as sm

from analysis.kpis import add_week

HORIZON = 12


def required_hours(build_plan, bom, routing):
    """Standard hours needed per week and work centre."""
    merged = build_plan.merge(bom, on="set_type").merge(routing, on="part_number")
    merged["required_h"] = merged.sets * merged.qty_per_set * merged.std_hours_per_unit
    return merged.groupby(["week_start", "work_center_id"], as_index=False).required_h.sum()


def released_hours(orders, routing, start, end):
    """Historical demand: standard hours released by ERP per week and work centre."""
    released = orders[(orders.release_date >= start) & (orders.release_date < end)]
    merged = add_week(released, "release_date").merge(routing, on="part_number")
    merged["hours"] = merged.quantity * merged.std_hours_per_unit
    return merged.groupby(["week_start", "work_center_id"]).hours.sum().unstack(fill_value=0)


def trend_forecast(history, horizon=HORIZON, level=0.80):
    """Straight line through the history. Returns forecast with a prediction interval."""
    y = np.asarray(history, dtype=float)
    model = sm.OLS(y, sm.add_constant(np.arange(len(y)))).fit()
    future = sm.add_constant(np.arange(len(y), len(y) + horizon), has_constant="add")
    frame = model.get_prediction(future).summary_frame(alpha=1 - level)
    return pd.DataFrame({"forecast_h": frame["mean"], "low_h": frame["obs_ci_lower"],
                         "high_h": frame["obs_ci_upper"]}).clip(lower=0)


def moving_average_forecast(history, horizon=HORIZON, window=4):
    return np.repeat(np.mean(np.asarray(history, dtype=float)[-window:]), horizon)


def backtest(history, holdout=6):
    """Hide the last weeks, forecast them, and measure the mean absolute error (MAE)."""
    train, test = np.asarray(history[:-holdout]), np.asarray(history[-holdout:])
    trend = trend_forecast(train, horizon=holdout).forecast_h.to_numpy()
    average = moving_average_forecast(train, horizon=holdout)
    return {"mae_trend_h": float(np.abs(test - trend).mean()),
            "mae_moving_average_h": float(np.abs(test - average).mean())}


def add_backlog(required, effective):
    """Unfinished hours carried from week to week. Spare hours cannot be stored for later."""
    backlog, result = 0.0, []
    for need, have in zip(required, effective):
        backlog = max(0.0, backlog + need - have)
        result.append(backlog)
    return result


def open_hours(orders, routing, operations):
    """Standard hours still to do on orders that are already released (work in progress)."""
    done = set(zip(operations.order_id, operations.work_center_id))
    pending = orders[orders.status == "OPEN"].merge(routing, on="part_number")
    pending = pending[[(o, w) not in done for o, w in zip(pending.order_id, pending.work_center_id)]]
    return (pending.quantity * pending.std_hours_per_unit).groupby(pending.work_center_id).sum()


def weekly_capacity_plan(plan_hours, history, work_centres, oee_by_wc, oee_range):
    """12 weeks x work centres: required, forecast, available, effective, gap, backlog."""
    tables = []
    for wc in work_centres.itertuples():
        key = wc.work_center_id
        rows = plan_hours[plan_hours.work_center_id == key].sort_values("week_start").copy()
        forecast = trend_forecast(history[key], horizon=len(rows))
        for column in forecast.columns:
            rows[column] = forecast[column].to_numpy()
        rows["moving_average_h"] = moving_average_forecast(history[key], horizon=len(rows))
        rows["available_h"] = wc.weekly_capacity_hours
        rows["effective_h"] = wc.weekly_capacity_hours * oee_by_wc[key]
        rows["effective_low_h"] = wc.weekly_capacity_hours * oee_range.loc[key, "low"]
        rows["effective_high_h"] = wc.weekly_capacity_hours * oee_range.loc[key, "high"]
        rows["gap_h"] = rows.required_h - rows.effective_h
        rows["backlog_h"] = add_backlog(rows.required_h, rows.effective_h)
        tables.append(rows)
    return pd.concat(tables, ignore_index=True)


def scenarios(required, capacity_hours, availability, performance, quality):
    """What-if on the bottleneck: end-of-horizon backlog (h) under different actions."""
    cases = {
        "Today": (capacity_hours, availability, performance, quality),
        "Cut downtime by half": (capacity_hours, 1 - (1 - availability) / 2, performance, quality),
        "Performance +5 points": (capacity_hours, availability, performance + 0.05, quality),
        "Add a 3rd shift (x1.5 hours)": (capacity_hours * 1.5, availability, performance, quality),
        "Cut downtime by half + performance +5":
            (capacity_hours, 1 - (1 - availability) / 2, performance + 0.05, quality),
    }
    rows = []
    for name, (hours, a, p, q) in cases.items():
        effective = [hours * a * p * q] * len(required)
        rows.append({"scenario": name, "effective_h_per_week": effective[0],
                     "backlog_after_horizon_h": add_backlog(required, effective)[-1]})
    return pd.DataFrame(rows)
