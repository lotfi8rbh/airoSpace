import json

import pandas as pd

from analysis.load import load, read_csv
from data_gen.generate_data import generate


def manifest(pipeline):
    return json.loads((pipeline["root"] / "raw" / "SYNTHETIC_injected_issues.json").read_text())


def test_events_reference_existing_orders_and_routing(pipeline):
    raw = pipeline["root"] / "raw"
    events = read_csv(raw, "mes_operation_events")
    orders = read_csv(raw, "erp_production_orders")
    routing = read_csv(raw, "erp_routing")
    orphans = ~events.order_id.isin(orders.order_id)
    assert sorted(events.event_id[orphans]) == manifest(pipeline)["orphan_event"]
    steps = events[~orphans].merge(orders[["order_id", "part_number"]]).merge(
        routing, on=["part_number", "work_center_id"], how="left")
    assert steps.op_seq.notna().all()


def test_generation_is_reproducible(tmp_path):
    generate(tmp_path / "a")
    generate(tmp_path / "b")
    name = "SYNTHETIC_mes_operation_events.csv"
    assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_dq_report_finds_exactly_the_injected_problems(pipeline):
    found = pipeline["dq"].groupby("check_name").record_id.apply(sorted).to_dict()
    expected = manifest(pipeline)
    for check in ("missing_timestamp", "negative_duration", "orphan_event"):
        assert found[check] == expected[check]
    assert "qty_mismatch" not in found  # MES quantities reconcile with inspections


def test_star_schema_excludes_orphans_and_flags_bad_rows(pipeline):
    con = load(pipeline["root"] / "raw")
    facts = con.execute("SELECT * FROM fact_operations").df()
    con.close()
    bad = manifest(pipeline)
    assert not set(facts.event_id) & set(bad["orphan_event"])
    assert set(bad["missing_timestamp"] + bad["negative_duration"]) <= set(facts.event_id[~facts.is_valid])
    assert (facts[facts.is_valid].queue_h.dropna() >= 0).all()


def test_exports_are_marked_synthetic(pipeline):
    files = list((pipeline["root"] / "dashboards").glob("*.csv"))
    assert files and all(f.name.startswith("SYNTHETIC_") for f in files)
    weekly = pd.read_csv(pipeline["root"] / "dashboards" / "SYNTHETIC_kpi_weekly.csv")
    assert weekly.oee.between(0, 1.2).all()
