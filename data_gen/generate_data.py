"""SYNTHETIC DATA - generated for demo. Nothing here describes a real company or process.

Simulates an ERP (orders, BOM, routing, work centres) and an MES (operation events,
quality inspections) for a fictional rocket-component workshop.

How the simulation works: each order visits the work centres listed in its routing.
Every work centre has a few identical stations and serves orders first-come-first-served.
Queues appear by themselves when a work centre receives more work than it can process.
"""
import heapq
import json
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.calendar_utils import from_working_hours, to_working_hours

SEED = 42
OUTPUT = Path(__file__).parent / "output"
WARMUP_START = pd.Timestamp("2026-05-25")   # 4 weeks to fill the workshop
HISTORY_START = pd.Timestamp("2026-06-22")  # 26 weeks of history analysed
PLAN_START = pd.Timestamp("2026-12-21")     # 12-week build plan
CUTOFF = PLAN_START                         # nothing after this has happened yet
SPIKE_WEEK = pd.Timestamp("2026-11-02")
SPIKE_WORK_CENTRE = "WLD"

WORK_CENTRES = pd.DataFrame(
    [("CNC", "CNC machining", 3, 2), ("WLD", "Welding", 2, 2), ("CMP", "Composite layup", 2, 2),
     ("NDT", "NDT inspection", 1, 2), ("ASM", "Assembly", 3, 1)],
    columns=["work_center_id", "work_center_name", "stations", "shifts_per_day"])
WORK_CENTRES["hours_per_shift"] = 8
WORK_CENTRES["days_per_week"] = 5
WORK_CENTRES["weekly_capacity_hours"] = (WORK_CENTRES.stations * WORK_CENTRES.shifts_per_day
                                         * WORK_CENTRES.hours_per_shift * WORK_CENTRES.days_per_week)

# part number -> (set it belongs to, quantity per set, {work centre: standard hours per unit})
# The dictionary order of the work centres is the routing sequence.
PARTS = {
    "PN-101 Chamber liner":   ("ENG-SET", 1, {"CNC": 16, "WLD": 9, "NDT": 2, "ASM": 7}),
    "PN-102 Pump housing":    ("ENG-SET", 2, {"CNC": 9, "NDT": 1, "ASM": 3}),
    "PN-103 Injector plate":  ("ENG-SET", 1, {"CNC": 10, "WLD": 6, "NDT": 1.5}),
    "PN-104 Nozzle skirt":    ("ENG-SET", 1, {"CMP": 10, "NDT": 1.5, "ASM": 4}),
    "PN-201 Tank dome":       ("STG-SET", 2, {"WLD": 6, "NDT": 1.5}),
    "PN-202 Interstage ring": ("STG-SET", 1, {"CMP": 13, "NDT": 2, "ASM": 5}),
    "PN-203 Thrust frame":    ("STG-SET", 1, {"CNC": 9, "WLD": 8, "NDT": 2, "ASM": 5}),
    "PN-204 Fairing panel":   ("STG-SET", 4, {"CMP": 3.5, "NDT": 0.5}),
}

# Behaviour of each work centre. CMP is deliberately the weak one (the injected bottleneck).
DEFAULT = {"perf": 0.90, "dt_prob": 0.40, "dt_range": (0.10, 0.55), "fail": 0.04}
BEHAVIOUR = {wc: dict(DEFAULT) for wc in WORK_CENTRES.work_center_id}
BEHAVIOUR["CMP"] = {"perf": 0.82, "dt_prob": 0.65, "dt_range": (0.20, 0.80), "fail": 0.07}

REASONS = ["BREAKDOWN", "CHANGEOVER", "MATERIAL_SHORTAGE", "OPERATOR_UNAVAILABLE", "TOOLING"]
REASON_WEIGHTS = {"default": [0.20, 0.30, 0.20, 0.15, 0.15], "CMP": [0.40, 0.15, 0.10, 0.10, 0.25]}
DEFECT_CODES = ["DIMENSIONAL", "SURFACE", "POROSITY", "DELAMINATION"]

# 12-week build plan: number of sets per week
BUILD_PLAN_SETS = {"ENG-SET": [3, 2, 3, 3, 3, 3, 3, 3, 3, 4, 3, 3],
                   "STG-SET": [3, 3, 3, 3, 2, 3, 3, 4, 3, 3, 3, 3]}


def master_data():
    bom = pd.DataFrame([(s, p, q) for p, (s, q, _) in PARTS.items()],
                       columns=["set_type", "part_number", "qty_per_set"])
    routing = pd.DataFrame(
        [(p, seq, wc, hours) for p, (_, _, ops) in PARTS.items()
         for seq, (wc, hours) in enumerate(ops.items(), start=1)],
        columns=["part_number", "op_seq", "work_center_id", "std_hours_per_unit"])
    weeks = pd.date_range(PLAN_START, periods=12, freq="7D")
    plan = pd.DataFrame([(w, s, n) for s, qty in BUILD_PLAN_SETS.items() for w, n in zip(weeks, qty)],
                        columns=["week_start", "set_type", "sets"])
    return bom, routing, plan


def make_orders(rng):
    """Weekly demand ramps from 2.0 to 2.7 sets of each type; orders hold at most 2 units."""
    weeks = pd.date_range(WARMUP_START, CUTOFF - pd.Timedelta(days=7), freq="7D")
    rows = []
    for week in weeks:
        progress = max((week - HISTORY_START).days, 0) / (CUTOFF - HISTORY_START).days
        sets = {s: int(2.0 + 0.7 * progress + rng.random()) for s in ("ENG-SET", "STG-SET")}
        for part, (set_type, per_set, ops) in PARTS.items():
            remaining = sets[set_type] * per_set
            while remaining > 0:
                qty = min(remaining, 2)
                remaining -= qty
                release = week + pd.Timedelta(days=int(rng.integers(0, 5)), hours=int(rng.integers(6, 15)))
                rows.append((part, qty, release, release + pd.Timedelta(days=21),
                             qty * sum(ops.values())))
    orders = pd.DataFrame(rows, columns=["part_number", "quantity", "release_date",
                                         "due_date", "planned_hours"])
    orders = orders.sort_values("release_date", kind="stable").reset_index(drop=True)
    orders.insert(0, "order_id", [f"PO-{i:05d}" for i in range(1, len(orders) + 1)])
    return orders


def simulate(orders, rng):
    """Run orders through their routings. Returns MES events and inspections."""
    wc_info = WORK_CENTRES.set_index("work_center_id")
    free_at = {wc: [0.0] * int(wc_info.stations[wc]) for wc in wc_info.index}  # in working hours
    # Priority queue of (arrival time, order index, operation number, quantity)
    queue = [(o.release_date, i, 0, o.quantity) for i, o in enumerate(orders.itertuples())]
    heapq.heapify(queue)
    events, inspections = [], []

    while queue:
        arrival, i, op, qty = heapq.heappop(queue)
        order = orders.iloc[i]
        route = list(PARTS[order.part_number][2].items())
        wc, std_hours = route[op]
        day_hours = int(wc_info.shifts_per_day[wc]) * 8
        behaviour = BEHAVIOUR[wc]

        station = int(np.argmin(free_at[wc]))
        start_wh = max(free_at[wc][station], to_working_hours(arrival, day_hours))
        performance = np.clip(rng.normal(behaviour["perf"], 0.04), 0.6, 1.0)
        run = std_hours * qty / performance
        downtime, reason = 0.0, ""
        if rng.random() < behaviour["dt_prob"]:
            downtime = run * rng.uniform(*behaviour["dt_range"])
            reason = rng.choice(REASONS, p=REASON_WEIGHTS.get(wc, REASON_WEIGHTS["default"]))
        end_wh = start_wh + run + downtime
        free_at[wc][station] = end_wh
        start = from_working_hours(start_wh, day_hours)
        end = from_working_hours(end_wh, day_hours, is_end=True)
        if end > CUTOFF:  # not finished yet: no MES record, the order stays open
            continue

        spike = wc == SPIKE_WORK_CENTRE and SPIKE_WEEK <= end < SPIKE_WEEK + pd.Timedelta(days=7)
        fail_rate = 0.55 if spike else behaviour["fail"]
        counts = {"good": 0, "rework": 0, "scrap": 0}
        for _ in range(qty):
            outcome, code = "good", ""
            if rng.random() < fail_rate:
                outcome = "scrap" if rng.random() < 0.35 else "rework"
                code = "POROSITY" if spike else rng.choice(DEFECT_CODES)
            counts[outcome] += 1
            inspections.append((order.order_id, wc, end, "PASS" if outcome == "good" else "FAIL",
                                "" if outcome == "good" else outcome.upper(), code))
        events.append((order.order_id, wc, start, end, counts["good"], counts["rework"],
                       counts["scrap"], round(downtime * 60), reason))
        remaining = qty - counts["scrap"]
        if remaining and op + 1 < len(route):
            heapq.heappush(queue, (end, i, op + 1, remaining))

    events = pd.DataFrame(events, columns=["order_id", "work_center_id", "start_time", "end_time",
                                           "good_qty", "rework_qty", "scrap_qty",
                                           "downtime_minutes", "downtime_reason"])
    events = events.sort_values("start_time", kind="stable").reset_index(drop=True)
    events.insert(0, "event_id", [f"EV-{i:06d}" for i in range(1, len(events) + 1)])
    inspections = pd.DataFrame(inspections, columns=["order_id", "work_center_id", "inspected_at",
                                                     "result", "disposition", "defect_code"])
    inspections.insert(0, "inspection_id", [f"QI-{i:06d}" for i in range(1, len(inspections) + 1)])
    return events, inspections


def inject_data_problems(events, rng):
    """Break a few MES records on purpose and remember which ones (used only by tests)."""
    events = events.copy()
    picked = rng.choice(len(events), size=int(len(events) * 0.015) + 4, replace=False)
    missing, negative = picked[:-4], picked[-4:]
    for n, row in enumerate(missing):
        events.loc[row, "start_time" if n % 2 else "end_time"] = pd.NaT
    events.loc[negative, ["start_time", "end_time"]] = events.loc[negative, ["end_time", "start_time"]].to_numpy()
    orphans = events.drop(index=picked).sample(5, random_state=SEED).copy()
    orphans["order_id"] = [f"PO-99{i:03d}" for i in range(1, 6)]
    orphans["event_id"] = [f"EV-9{i:05d}" for i in range(1, 6)]
    manifest = {"missing_timestamp": sorted(events.event_id[missing]),
                "negative_duration": sorted(events.event_id[negative]),
                "orphan_event": sorted(orphans.event_id),
                "bottleneck": "CMP",
                "defect_spike": {"work_center_id": SPIKE_WORK_CENTRE, "week_start": str(SPIKE_WEEK.date())}}
    return pd.concat([events, orphans], ignore_index=True), manifest


def generate(output=OUTPUT, seed=SEED):
    rng = np.random.default_rng(seed)
    bom, routing, plan = master_data()
    orders = make_orders(rng)
    events, inspections = simulate(orders, rng)
    ops_needed = orders.part_number.map(routing.groupby("part_number").size())
    ops_done = orders.order_id.map(events.groupby("order_id").size()).fillna(0)
    orders["status"] = np.where(ops_done >= ops_needed, "COMPLETED", "OPEN")
    events, manifest = inject_data_problems(events, rng)

    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    tables = {"erp_work_centres": WORK_CENTRES, "erp_bill_of_materials": bom, "erp_routing": routing,
              "erp_production_orders": orders, "erp_build_plan": plan,
              "mes_operation_events": events, "mes_quality_inspections": inspections}
    for name, table in tables.items():
        table.to_csv(output / f"SYNTHETIC_{name}.csv", index=False)
    (output / "SYNTHETIC_injected_issues.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    generate()
