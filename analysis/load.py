"""Load the CSVs into DuckDB, build the star schema and run the data-quality checks."""
from pathlib import Path

import duckdb
import pandas as pd

from analysis.calendar_utils import working_hours

ROOT = Path(__file__).resolve().parent.parent
TABLES = {
    "stg_work_centres": "erp_work_centres", "stg_bill_of_materials": "erp_bill_of_materials",
    "stg_routing": "erp_routing", "stg_production_orders": "erp_production_orders",
    "stg_build_plan": "erp_build_plan", "stg_operation_events": "mes_operation_events",
    "stg_quality_inspections": "mes_quality_inspections",
}
DATE_COLUMNS = ["release_date", "due_date", "start_time", "end_time", "inspected_at", "week_start"]


def read_csv(data_dir, name):
    table = pd.read_csv(Path(data_dir) / f"SYNTHETIC_{name}.csv")
    for column in set(DATE_COLUMNS) & set(table.columns):
        table[column] = pd.to_datetime(table[column], format="ISO8601")
    return table


def load(data_dir, database=":memory:"):
    """Return an open DuckDB connection with staging, star schema and dq_report tables."""
    frames = {staging: read_csv(data_dir, source) for staging, source in TABLES.items()}

    # Durations need the shift calendar, which is easier to express in Python than in SQL.
    events = frames["stg_operation_events"]
    wc = frames["stg_work_centres"].set_index("work_center_id")
    day_hours = (wc.shifts_per_day * wc.hours_per_shift).to_dict()
    events["duration_h"] = [working_hours(e.start_time, e.end_time, day_hours[e.work_center_id])
                            for e in events.itertuples()]
    events["downtime_reason"] = events.downtime_reason.fillna("")

    con = duckdb.connect(str(database))
    for name, frame in frames.items():
        con.register("frame", frame)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM frame")
        con.unregister("frame")
    for script in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(script.read_text())
    return con
