"""One command: regenerate data, load SQL, compute KPIs, export dashboard CSVs and the preview PNG.

SYNTHETIC DATA - generated for demo.
"""
from pathlib import Path

import pandas as pd

from analysis import bottleneck, capacity, kpis, preview, spc
from analysis.export import export
from analysis.load import load
from data_gen.generate_data import HISTORY_START, PLAN_START, generate

ROOT = Path(__file__).resolve().parent


def run(data_dir=ROOT / "data_gen" / "output", dashboard_dir=ROOT / "dashboards" / "data",
        png=ROOT / "docs" / "SYNTHETIC_cockpit.png"):
    generate(data_dir)
    con = load(data_dir, Path(data_dir) / "SYNTHETIC_cockpit.duckdb")
    table = lambda name: con.execute(f"SELECT * FROM {name}").df()
    operations, inspections = table("fact_operations"), table("fact_inspections")
    work_centres, orders = table("dim_work_centre"), table("stg_production_orders")
    routing, bom, plan = table("stg_routing"), table("stg_bill_of_materials"), table("stg_build_plan")
    dq_report = table("dq_report")
    con.close()

    # KPIs on the 26 weeks of history (the 4 warm-up weeks are excluded)
    history_ops = operations[operations.start_time >= HISTORY_START]
    history_checks = inspections[inspections.inspected_at >= HISTORY_START]
    weekly = kpis.weekly_kpis(history_ops, history_checks, work_centres)
    summary = bottleneck.summarise(operations, work_centres, PLAN_START)
    summary["first_pass_yield"] = summary.work_center_id.map(
        {wc: kpis.first_pass_yield(g) for wc, g in history_checks.groupby("work_center_id")})
    summary["scrap_rate"] = summary.work_center_id.map(
        {wc: kpis.scrap_rate(g) for wc, g in history_checks.groupby("work_center_id")})
    pareto = bottleneck.downtime_pareto(history_ops)
    control = spc.defect_control_chart(inspections, HISTORY_START, PLAN_START)
    orders_done = kpis.lead_times(orders[orders.release_date >= HISTORY_START], operations)

    # Capacity: build plan vs effective capacity, plus a trend forecast as a second opinion
    plan_hours = capacity.required_hours(plan, bom, routing)
    demand = capacity.released_hours(orders, routing, HISTORY_START, PLAN_START)
    weeks13 = weekly[weekly.week_start >= PLAN_START - pd.Timedelta(weeks=13)]
    oee_range = weeks13.groupby("work_center_id").oee.quantile([0.1, 0.9]).unstack()
    oee_range.columns = ["low", "high"]
    oee_now = summary.set_index("work_center_id").oee
    cap = capacity.weekly_capacity_plan(plan_hours, demand, work_centres, oee_now, oee_range)
    backtest = pd.DataFrame([{"work_center_id": wc, **capacity.backtest(demand[wc].to_numpy())}
                             for wc in demand.columns])

    worst = summary.iloc[0]
    wc = worst.work_center_id
    neck = cap[cap.work_center_id == wc]
    capacity_h = work_centres.set_index("work_center_id").weekly_capacity_hours[wc]
    scenarios = capacity.scenarios(neck.required_h.tolist(), capacity_h, worst.availability,
                                   worst.performance, worst.quality)
    result = {
        "bottleneck": wc,
        "bottleneck_oee": float(worst.oee),
        "bottleneck_utilisation": float(worst.utilisation),
        "required_h_12w": float(neck.required_h.sum()),
        "effective_h_12w": float(neck.effective_h.sum()),
        "gap_h_12w": float(neck.backlog_h.iloc[-1]),
        "gap_h_low": capacity.add_backlog(neck.required_h, neck.effective_high_h)[-1],
        "gap_h_high": capacity.add_backlog(neck.required_h, neck.effective_low_h)[-1],
        # units: one "set pair" = 1 engine set + 1 stage set
        "gap_set_pairs": float(neck.backlog_h.iloc[-1]
                               / bom.merge(routing[routing.work_center_id == wc], on="part_number")
                               .eval("qty_per_set * std_hours_per_unit").sum()),
        "gap_h_if_trend": capacity.add_backlog(neck.forecast_h, neck.effective_h)[-1],
        "gap_h_if_moving_average": capacity.add_backlog(neck.moving_average_h, neck.effective_h)[-1],
        "carry_in_h": float(capacity.open_hours(orders, routing, operations).get(wc, 0)),
        "spikes": control[control.out_of_control],
        "completed_orders": len(orders_done),
        "median_lead_time_days": float(orders_done.lead_time_days.median()),
        "on_time_share": float(orders_done.on_time.mean()),
    }

    export({"kpi_weekly": weekly, "kpi_summary": summary, "downtime_pareto": pareto,
            "capacity_forecast": cap, "defect_control_chart": control, "order_lead_times": orders_done,
            "forecast_backtest": backtest, "scenarios": scenarios, "dq_report": dq_report},
           dashboard_dir)

    headline = (f"Bottleneck: {wc}, OEE {worst.oee:.0%}. Build plan exceeds its effective capacity "
                f"by {result['gap_h_12w']:.0f} h over 12 weeks.")
    spike_wc = result["spikes"].sort_values("p").work_center_id.iloc[-1] if len(result["spikes"]) else wc
    preview.draw(summary, pareto, cap, control, spike_wc, headline, png)
    result.update(summary=summary, scenarios=scenarios, backtest=backtest, dq=dq_report, capacity=cap)
    return result


if __name__ == "__main__":
    r = run()
    print("SYNTHETIC DATA - generated for demo\n")
    print(r["summary"].round(3).to_string(index=False), "\n")
    print(f"Bottleneck            : {r['bottleneck']} (OEE {r['bottleneck_oee']:.1%}, "
          f"utilisation {r['bottleneck_utilisation']:.1%})")
    print(f"12-week required      : {r['required_h_12w']:.0f} h")
    print(f"12-week effective cap.: {r['effective_h_12w']:.0f} h")
    print(f"Gap                   : {r['gap_h_12w']:.0f} h (range {r['gap_h_low']:.0f} to {r['gap_h_high']:.0f} h)")
    print(f"Gap in units          : {r['gap_set_pairs']:.1f} set pairs (1 engine set + 1 stage set)")
    print(f"Gap if demand follows : trend {r['gap_h_if_trend']:.0f} h, moving average {r['gap_h_if_moving_average']:.0f} h")
    print(f"Already-open work     : {r['carry_in_h']:.0f} h (not included in the gap)")
    print(f"Defect spikes         :\n{r['spikes'][['work_center_id', 'week_start', 'p', 'ucl']].to_string(index=False)}")
    print(f"Lead time / on-time   : {r['median_lead_time_days']:.1f} days median, {r['on_time_share']:.0%}")
    print(f"DQ issues             : {r['dq'].check_name.value_counts().to_dict()}\n")
    print(r["scenarios"].round(0).to_string(index=False))
    print(r["backtest"].round(1).to_string(index=False))
