# Build the Power BI page

*SYNTHETIC DATA – generated for demo.* Needs Power BI Desktop (Windows).

1. *Get data > Text/CSV*: load `kpi_summary`, `kpi_weekly`, `capacity_forecast` from `dashboards/data/`. Check types; if decimals look wrong, set the column type "Using locale: English".
2. Create the measures in [`powerbi_measures.dax`](powerbi_measures.dax).
3. One page:
   - Cards: `Bottleneck`, `Bottleneck OEE`, `Bottleneck Utilisation`, `Bottleneck Gap Hours`.
   - Clustered bar: OEE by `work_center_id` (`kpi_summary`).
   - Table: availability, performance, quality, OEE, first-pass yield, scrap rate per work centre.
   - Line chart: `week_start` vs `required_h`, `effective_h`, `available_h`, with a slicer on `capacity_forecast[work_center_id]` set to CMP.
   - Text box: **SYNTHETIC DATA – generated for demo**.
4. Screenshot to `docs/SYNTHETIC_powerbi.png`.

Expected: CMP, 55 %, 97 %, 274 h.
