# Rocket Component Manufacturing KPI Cockpit

> **SYNTHETIC DATA – generated for demo.** All parts, work centres and figures are invented. They do not describe any real company or process.

![Cockpit preview](docs/SYNTHETIC_cockpit.png)

*Python (matplotlib) preview. Tableau Public and Power BI versions are built from the same CSVs.*
**Tableau Public:** not published yet ([build guide](dashboards/tableau_guide.md)) · **Power BI:** [build guide](dashboards/powerbi_guide.md)

## Problem

A workshop must deliver a 12-week build plan of engine and stage sets. Which work centre limits output, and is there enough capacity?

## Result

| | |
|---|---|
| Bottleneck | **Composite layup (CMP)**: OEE **55 %**, utilisation **97.5 %** |
| 12-week demand vs effective capacity | 1,332 h required, 1,058 h effective |
| **Capacity gap** | **274 h** unfinished after week 12 (range 138–391 h), about 7 engine-plus-stage set pairs |
| Quality alert | Welding defect rate of 50 % in the week of 2 Nov 2026 |
| Main downtime cause at CMP | Breakdowns, then tooling (66 % together) |

Three actions: [recommendations](docs/recommendations.md).

## Approach

```
generate_data.py ─> ERP + MES CSVs ─> DuckDB: staging ─> star schema + dq_report
                                                   └─> KPIs, bottleneck, p-chart, capacity ─> CSVs ─> dashboards
```

1. **Data** – a small queue simulation over 26 weeks (plus 4 warm-up weeks), 5 work centres. Injected on purpose: a weak station, random downtime, a one-week defect spike, missing and reversed timestamps, orphan events.
2. **SQL** – [star schema](sql/01_star_schema.sql) joining ERP and MES on order and work centre; [data-quality checks](sql/02_dq_checks.sql).
3. **KPIs** – OEE, first-pass yield, scrap, throughput, queue and lead time ([definitions](docs/kpi_definitions.md)).
4. **Bottleneck** – highest utilisation, confirmed by queue time; downtime Pareto; p-chart with exact binomial limits.
5. **Capacity** – plan × BOM × routing, compared with calendar hours × recent OEE.

## Forecast and its limits

The headline gap uses the build plan. A linear trend and a 4-week moving average on past order releases give a second opinion, tested on 6 held-out weeks ([results](dashboards/data/SYNTHETIC_forecast_backtest.csv)). **The moving average had the lower error at every work centre**, so the trend is not proven better. If demand followed history instead of the plan, the CMP gap would be 133 h (moving average) to 313 h (trend). Every version shows a shortfall.

The model assumes OEE stays at its recent level, does not add rework time, and ignores holidays, operator skills and the 97 h of work already open at CMP.

## Run it (under 10 minutes)

Needs Python 3.10 or newer.

```bash
git clone https://github.com/lotfi8rbh/airoSpace.git
cd airoSpace
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_all.py                  # regenerates data, loads SQL, exports CSVs and PNG
pytest                             # 20 tests
```

Explore the database after a run: `data_gen/output/SYNTHETIC_cockpit.duckdb`.

## Layout

| Folder | Content |
|---|---|
| `data_gen/` | Seeded generator |
| `sql/` | Star schema and data-quality checks |
| `analysis/` | Loading, KPIs, bottleneck, control chart, capacity, exports, preview |
| `dashboards/` | CSV exports, Tableau and Power BI guides, DAX |
| `docs/` | [KPI definitions](docs/kpi_definitions.md), [recommendations](docs/recommendations.md), [concepts](docs/concepts.md) |
| `tests/` | pytest, including OEE computed by hand on 3 rows |
