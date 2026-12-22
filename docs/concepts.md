# Manufacturing concepts used in this project

*SYNTHETIC DATA – generated for demo.*

**ERP vs MES.** The ERP (Enterprise Resource Planning) system holds the plan: what to build, how many, by when, and the standard time. The MES (Manufacturing Execution System) records what actually happened on the shop floor: start, end, quantities and stoppages for each step.

**BOM and routing.** The bill of materials lists which parts, and how many, make up one set. The routing lists the work centres each part visits, in order, with the standard hours at each.

**OEE** (Overall Equipment Effectiveness) = Availability × Performance × Quality. It is the share of loaded time spent making good parts at standard speed. A station at 55 % delivers about 55 standard hours for every 100 hours it is loaded.

**First-pass yield.** The share of units that pass inspection the first time, with no rework. Rolled throughput yield multiplies it across all steps of a routing.

**Utilisation.** Loaded hours divided by calendar capacity. Unlike OEE it also shows idle time, which is why both are needed.

**Bottleneck / theory of constraints.** The station that limits the output of the whole line. An hour lost there is lost for the plant; an hour saved elsewhere changes nothing.

**Takt time.** Available time divided by demand: the pace at which a unit must be finished. Here, CMP has 160 calendar hours a week and the plan averages about 18 CMP parts a week, so its takt is roughly 160 / 18 ≈ 9 station-open hours per part. It is explained here but is not a cockpit KPI.

**Control chart (p-chart).** A plot of the weekly defect rate with a limit that chance alone would rarely cross. A point above it signals a real change worth investigating.

**Pareto chart.** Causes sorted from largest to smallest with a running total, to show which few causes make up most of the loss.
