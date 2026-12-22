# KPI framework and data governance

*SYNTHETIC DATA – generated for demo. Owners are example roles.*

All ratios are computed as **sum first, then divide**. KPIs are calculated per work centre and ISO week (Monday start). Code: [`analysis/kpis.py`](../analysis/kpis.py).

| KPI | Formula | Source (table) | Owner (role) | Refresh |
|---|---|---|---|---|
| Availability | (loaded h − downtime h) / loaded h | MES `fact_operations` | Production lead | Weekly |
| Performance | Σ(standard h/unit × units) / run h | MES `fact_operations` + ERP routing | Industrial engineering | Weekly |
| Quality | first-pass good units / total units | MES `fact_operations` | Quality engineering | Weekly |
| OEE | Availability × Performance × Quality | derived | Production lead | Weekly |
| First-pass yield | units PASS first time / units inspected | `fact_inspections` | Quality engineering | Weekly |
| Scrap rate | units scrapped / units inspected | `fact_inspections` | Quality engineering | Weekly |
| Throughput | good + reworked units leaving the step | `fact_operations` | Production planning | Weekly |
| Utilisation | loaded h / calendar capacity h | `fact_operations`, `dim_work_centre` | Production planning | Weekly |
| Queue time | start − previous step's end (first step: start − release) | `fact_operations` | Production planning | Weekly |
| Lead time | last operation end − ERP release (completed orders) | ERP orders + MES | Production planning | Weekly |
| On-time delivery | completed orders finished by due date / completed orders | ERP orders + MES | Production planning | Weekly |
| Required hours | plan sets × BOM qty × routing standard h | ERP build plan, BOM, routing | Production planning | On plan change |
| Effective capacity | calendar h × OEE of the last 8 weeks | derived | Production planning | Weekly |
| Capacity gap | hours of plan demand still unfinished at week 12 (spare hours are not stored) | derived | Operations manager | Weekly |

## Definitions that need to be agreed

- **Loaded time** is the time an operation occupied a station, counted on the shift calendar. Idle time is excluded from OEE and shows up in utilisation.
- **Reworked units** are not "good" for Quality. Rework time is not simulated, so real load would be higher.
- **Changeovers** count as downtime (they lower Availability).
- **Week** of an operation = week of its start; of an inspection = week of the inspection.
- **Lead time and on-time delivery** cover completed orders only, so late orders still open are not counted.

## Data-quality rules

Checks are SQL ([`sql/02_dq_checks.sql`](../sql/02_dq_checks.sql)) and write to `dq_report`.

| Check | Treatment |
|---|---|
| Missing start or end time | Kept in the fact table, `is_valid = FALSE`, excluded from time-based KPIs |
| Negative duration | Same as above |
| Orphan event (order unknown in ERP) | Excluded from the star schema |
| MES quantity ≠ number of inspections | Reported for investigation |

Excluding records understates loaded hours slightly (under 2 % of events here). Fix the cause at the source (MES terminal, scanner, interface) rather than filling in values.

## Ownership and change control

The owner approves the definition and investigates deviations. A formula changes only through a reviewed commit that updates this table and its unit test.
