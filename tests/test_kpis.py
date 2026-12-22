"""Every KPI formula, checked against numbers computed by hand."""
import pandas as pd
import pytest

from analysis import bottleneck, kpis
from analysis.calendar_utils import working_hours

THREE_ROWS = pd.DataFrame({
    "duration_h": [10, 6, 4], "downtime_h": [2, 1, 0], "ideal_h": [6, 4.5, 3],
    "total_qty": [2, 3, 1], "good_qty": [2, 2, 1]})


def test_oee_on_three_rows():
    result = kpis.oee(THREE_ROWS)
    # loaded 20 h, downtime 3 h -> run 17 h; ideal 13.5 h; 5 good of 6
    assert result["availability"] == pytest.approx(17 / 20)
    assert result["performance"] == pytest.approx(13.5 / 17)
    assert result["quality"] == pytest.approx(5 / 6)
    assert result["oee"] == pytest.approx(0.5625)  # = 13.5 / 20 * 5 / 6


def inspections():
    return pd.DataFrame({"result": ["PASS", "PASS", "PASS", "FAIL", "FAIL"],
                         "disposition": ["", "", "", "REWORK", "SCRAP"]})


def test_first_pass_yield():
    assert kpis.first_pass_yield(inspections()) == pytest.approx(3 / 5)


def test_scrap_rate():
    assert kpis.scrap_rate(inspections()) == pytest.approx(1 / 5)


def test_rolled_throughput_yield():
    assert kpis.rolled_throughput_yield([0.9, 0.8, 0.5]) == pytest.approx(0.36)


def test_throughput_counts_good_and_rework():
    events = pd.DataFrame({"good_qty": [2, 1], "rework_qty": [0, 1]})
    assert kpis.throughput(events) == 4


def test_utilisation():
    assert kpis.utilisation(120, 160) == 0.75


def test_lead_time_and_on_time():
    orders = pd.DataFrame({"order_id": ["A", "B"], "status": ["COMPLETED", "OPEN"],
                           "release_date": pd.to_datetime(["2026-07-06", "2026-07-06"]),
                           "due_date": pd.to_datetime(["2026-07-27", "2026-07-27"])})
    operations = pd.DataFrame({"order_id": ["A", "A"],
                               "end_time": pd.to_datetime(["2026-07-07 00:00", "2026-07-09 12:00"])})
    done = kpis.lead_times(orders, operations)
    assert done.order_id.tolist() == ["A"]
    assert done.lead_time_days.iloc[0] == pytest.approx(3.5)
    assert bool(done.on_time.iloc[0])


def test_downtime_pareto_is_sorted_with_cumulative_share():
    ops = pd.DataFrame({"is_valid": True, "work_center_id": "X",
                        "downtime_reason": ["TOOLING", "BREAKDOWN", "BREAKDOWN"], "downtime_h": [1, 2, 1]})
    table = bottleneck.downtime_pareto(ops)
    assert table.downtime_reason.tolist() == ["BREAKDOWN", "TOOLING"]
    assert table.cumulative_share.tolist() == [0.75, 1.0]


def test_working_hours_skips_nights_and_weekends():
    # 2 shifts (06:00-22:00): Friday 20:00 to Monday 08:00 = 2 h Friday + 2 h Monday
    start, end = pd.Timestamp("2026-07-03 20:00"), pd.Timestamp("2026-07-06 08:00")
    assert working_hours(start, end, 16) == pytest.approx(4)
    assert working_hours(end, start, 16) == pytest.approx(-4)
