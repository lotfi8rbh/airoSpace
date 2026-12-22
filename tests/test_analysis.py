import numpy as np
import pandas as pd
import pytest

from analysis import capacity, spc


def test_control_chart_flags_only_the_spike():
    weekly = pd.DataFrame({"defects": [1, 0, 1, 2, 1, 12], "inspected": [20] * 6})
    chart = spc.p_chart(weekly)
    assert chart.out_of_control.tolist() == [False] * 5 + [True]
    assert chart.centre.iloc[0] == pytest.approx(0.05)  # 5 / 100, spike excluded


def test_required_hours_from_bom_and_routing():
    plan = pd.DataFrame({"week_start": ["w1"], "set_type": ["S"], "sets": [3]})
    bom = pd.DataFrame({"set_type": ["S", "S"], "part_number": ["a", "b"], "qty_per_set": [2, 1]})
    routing = pd.DataFrame({"part_number": ["a", "b"], "op_seq": [1, 1],
                            "work_center_id": ["X", "X"], "std_hours_per_unit": [4, 5]})
    assert capacity.required_hours(plan, bom, routing).required_h.tolist() == [3 * (2 * 4 + 1 * 5)]


def test_backlog_does_not_bank_spare_hours():
    assert capacity.add_backlog([50, 120, 130], [100, 100, 100]) == [0, 20, 50]


def test_forecasts_on_known_series():
    history = np.arange(10, 30)  # straight line, one hour more each week
    assert capacity.trend_forecast(history, horizon=2).forecast_h.tolist() == pytest.approx([30, 31])
    assert capacity.moving_average_forecast(history, horizon=2).tolist() == [27.5, 27.5]


def test_injected_bottleneck_and_spike_are_detected(pipeline):
    assert pipeline["bottleneck"] == "CMP"
    spikes = pipeline["spikes"]
    assert [(r.work_center_id, f"{r.week_start:%Y-%m-%d}") for r in spikes.itertuples()] == [("WLD", "2026-11-02")]


def test_capacity_covers_12_weeks_with_a_gap(pipeline):
    plan = pipeline["capacity"]
    neck = plan[plan.work_center_id == "CMP"]
    assert len(neck) == 12 and neck.forecast_h.notna().all()
    assert pipeline["gap_h_12w"] > 0
    assert pipeline["gap_h_low"] <= pipeline["gap_h_12w"] <= pipeline["gap_h_high"]
    assert (pipeline["root"] / "cockpit.png").stat().st_size > 10_000
