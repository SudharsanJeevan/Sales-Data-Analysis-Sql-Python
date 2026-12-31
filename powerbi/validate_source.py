"""Profile the original CSV and reconcile the notebook's SQL in memory."""

import ast
import csv
import json
import math
import re
import sqlite3
from collections import Counter
from contextlib import closing
from decimal import Decimal
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1]
DIMENSIONS = ("Region", "Category", "Sub-Category", "Segment", "Discount")
NUMERIC = ("Sales", "Profit", "Quantity", "Discount")


def summarize(rows):
    sales = sum(row["Sales"] for row in rows)
    profit = sum(row["Profit"] for row in rows)
    return {
        "rows": len(rows),
        "sales": sales,
        "profit": profit,
        "margin": profit / sales if sales else None,
        "quantity": sum(row["Quantity"] for row in rows),
        "average_row_discount": sum(row["Discount"] for row in rows) / len(rows),
    }


def sql_column(name):
    return name.lower().replace(" ", "_").replace("-", "_")


def main():
    with (SOURCE / "SampleSuperstore.csv").open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        fields = reader.fieldnames
        raw = list(reader)
    if any(None in row or None in row.values() for row in raw):
        raise ValueError("The CSV has rows whose field count differs from the header.")

    blanks = {
        name: sum(not row[name].strip() for row in raw)
        for name in fields
    }
    frequencies = Counter(tuple(row[name] for name in fields) for row in raw)
    rows = [
        {name: Decimal(value) if name in NUMERIC else value for name, value in row.items()}
        for row in raw
    ]
    unique_rows = list({tuple(row.values()): row for row in rows}.values())

    notebook = json.loads((SOURCE / "sales_data_analysis.ipynb").read_text(encoding="utf-8"))
    queries = {}
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        for node in ast.parse("".join(cell["source"])).body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if re.fullmatch(r"q[1-4]", name):
                    queries[name] = ast.literal_eval(node.value)

    totals = summarize(rows)
    groups = {
        field: {
            str(value): summarize([row for row in rows if row[field] == value])
            for value in sorted({row[field] for row in rows})
        }
        for field in DIMENSIONS
    }
    df_columns = ", ".join(
        f'"{sql_column(name)}" {"REAL" if name in NUMERIC else "TEXT"}'
        for name in fields
    )
    placeholders = ", ".join("?" for _ in fields)
    with closing(sqlite3.connect(":memory:")) as connection:
        connection.execute(f"CREATE TABLE Sample_Super_Store ({df_columns})")
        connection.executemany(
            f"INSERT INTO Sample_Super_Store VALUES ({placeholders})",
            (tuple(float(row[name]) if name in NUMERIC else row[name] for name in fields)
             for row in rows),
        )
        sql_totals = connection.execute(
            "SELECT COUNT(*), SUM(sales), SUM(profit), SUM(quantity), AVG(discount) "
            "FROM Sample_Super_Store"
        ).fetchone()
        for name, observed in zip(
            ("rows", "sales", "profit", "quantity", "average_row_discount"),
            sql_totals,
            strict=True,
        ):
            if not math.isclose(observed, totals[name], rel_tol=0, abs_tol=1e-7):
                raise ValueError(f"SQLite and CSV totals differ for {name}.")

        query_dimensions = {
            "q1": ("Region", "sales"),
            "q2": ("Category", "profit"),
            "q3": ("Segment", "sales"),
            "q4": ("Sub-Category", "profit"),
        }
        for query, (field, metric) in query_dimensions.items():
            observed = dict(connection.execute(queries[query]))
            reference = groups[field]
            if observed.keys() != reference.keys() or any(
                not math.isclose(value, reference[key][metric], rel_tol=0, abs_tol=1e-7)
                for key, value in observed.items()
            ):
                raise ValueError(f"{query} does not match the CSV aggregation.")

    audit = {
        "fields": fields,
        "blank_by_field": blanks,
        "exact_repeat_rows_after_first": sum(count - 1 for count in frequencies.values()),
        "exact_repeat_groups": sum(count > 1 for count in frequencies.values()),
        "out_of_range_discounts": sum(not 0 <= row["Discount"] <= 1 for row in rows),
        "nonpositive_sales_rows": sum(row["Sales"] <= 0 for row in rows),
        "invalid_quantities": sum(
            row["Quantity"] <= 0 or row["Quantity"] % 1 != 0 for row in rows
        ),
        "negative_profit_rows": sum(row["Profit"] < 0 for row in rows),
        "totals": totals,
        "remove_equal_rows_sensitivity": summarize(unique_rows),
        "groups": groups,
        "sql_reconciled": ["overall totals", *query_dimensions],
    }
    print(json.dumps(audit, indent=2, default=str))


if __name__ == "__main__":
    main()
