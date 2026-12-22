"""Write the dashboard-ready CSVs used by Tableau Public and Power BI."""
from pathlib import Path


def export(tables, output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(output / f"SYNTHETIC_{name}.csv", index=False, float_format="%.4f",
                     date_format="%Y-%m-%d")
