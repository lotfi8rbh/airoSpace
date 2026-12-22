# Build the Tableau Public dashboard

*SYNTHETIC DATA – generated for demo.* Run `python run_all.py` first. Tableau Public (free) is available for Windows and macOS.

**Warning:** anything you publish to Tableau Public is visible to everyone. Publish only this synthetic data.

## Connect

*Connect > Text file* and add each CSV from `dashboards/data/` as a **separate data source** (do not join them: they have different grains). Check that `week_start` is a Date and `work_center_id` a string.

## View 1 – KPI overview (`kpi_summary`, `kpi_weekly`)

1. Sheet "OEE by station": `work_center_id` to Rows, `oee` to Columns, `is_bottleneck` to Colour (red/grey), `oee` and `utilisation` to Label. Sort descending.
2. Sheet "KPI table": `work_center_id` to Rows, *Measure Names* to Columns, *Measure Values* to Text. Keep availability, performance, quality, OEE, first-pass yield, scrap rate. Format as %.
3. Sheet "OEE trend" (`kpi_weekly`): `week_start` (exact date, continuous) to Columns, `oee` to Rows, `work_center_id` to Detail; highlight CMP.

## View 2 – Bottleneck and downtime (`downtime_pareto`, `kpi_weekly`, `defect_control_chart`)

1. Pareto: filter `work_center_id = CMP`. `downtime_reason` to Columns (sorted by `downtime_h` descending), `SUM(downtime_h)` to Rows as bars. Put cumulative share in the label. (A second axis is the classic Pareto, but labels are easier to read.)
2. Queue: `week_start` to Columns, `avg_queue_h` to Rows, `work_center_id` to Colour.
3. Control chart: filter `work_center_id = WLD`. `week_start` to Columns, `p` to Rows; drag `ucl` and `centre` onto the same axis (*Measure Values*, synchronised). `out_of_control` to Colour on the points.

## View 3 – Capacity vs demand (`capacity_forecast`)

1. `week_start` (exact date) to Columns, *Measure Values* to Rows with `required_h`, `forecast_h`, `effective_h`, `available_h`; *Measure Names* to Colour. All share one axis.
2. Add `work_center_id` as a single-value filter, default CMP, shown on the dashboard.
3. Calculated field `Gap (h) = SUM([required_h]) - SUM([effective_h])`; put it on the tooltip.
4. Add a text tile with the final `backlog_h` (week 2027-03-08).

## Finish

- Each view is a dashboard; combine them in a *Story* or three dashboard tabs.
- Footer text object on every dashboard: **SYNTHETIC DATA – generated for demo**.
- *File > Save to Tableau Public*, then paste the link into the README.
- Save screenshots as `docs/SYNTHETIC_tableau_*.png`.

## Check your numbers

CMP OEE 55 %, utilisation 97 %; CMP downtime led by breakdown (438 h); WLD spike week 2026-11-02 at 50 %; CMP final backlog 274 h.
