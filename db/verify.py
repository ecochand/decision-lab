"""Independently verify DecisionLab's November 2025 figures.

Part 1 calculates total revenue, estimated cost, gross profit, and gross
profit margin directly from the original CSV files using Python and Polars,
with no SQL at all.

Part 2 runs the application's own SQL query separately, against the built
database, for the same month.

Part 3 compares the row counts and the two sets of results side by side.
"""

from pathlib import Path

import duckdb
import polars as pl

data_dir = Path(__file__).resolve().parent / "data"
database_path = Path(__file__).resolve().parent / "database.duckdb"

TARGET_MONTH = "2025-11"  # November 2025, in YYYY-MM form

# ----------------------------------------------------------------------
# Part 1: Independent calculation using Python and Polars (no SQL)
# ----------------------------------------------------------------------

orders = pl.read_csv(data_dir / "orders.csv", try_parse_dates=True)
order_lines = pl.read_csv(data_dir / "order_lines.csv")
products = pl.read_csv(data_dir / "products.csv")
line_options = pl.read_csv(data_dir / "line_options.csv")
options = pl.read_csv(data_dir / "options.csv")

total_order_lines = order_lines.height

# Keep only the orders placed in November 2025
orders_nov_2025 = orders.filter(
    pl.col("order_datetime").dt.strftime("%Y-%m") == TARGET_MONTH
)

# Keep only the order lines that belong to a November 2025 order
order_lines_nov_2025 = order_lines.join(
    orders_nov_2025.select("order_id"), on="order_id", how="inner"
)
order_lines_in_month = order_lines_nov_2025.height

# Bring in each product's cost (what the café paid), not its selling price
order_lines_nov_2025 = order_lines_nov_2025.join(
    products.select(["product_id", "cost"]), on="product_id", how="left"
)

# An order line can have several options (extra shot, oat milk, and so on).
# Add each option's cost first, then total both price and cost per line_id,
# so a line with two options is not counted twice later on.
line_options_with_cost = line_options.join(
    options.select(["option_id", "cost"]).rename({"cost": "option_unit_cost"}),
    on="option_id",
    how="left"
)

options_by_line = line_options_with_cost.group_by("line_id").agg([
    pl.col("price_charged").sum().alias("option_revenue"),
    pl.col("option_unit_cost").sum().alias("option_cost")
])

# Attach each line's option totals (lines with no options get 0, via fill_null)
order_lines_nov_2025 = order_lines_nov_2025.join(
    options_by_line, on="line_id", how="left"
).with_columns([
    pl.col("option_revenue").fill_null(0),
    pl.col("option_cost").fill_null(0)
])

# Revenue per line = quantity x (price charged for the product + its options)
# Cost per line = quantity x (the product's cost + its options' cost)
order_lines_nov_2025 = order_lines_nov_2025.with_columns([
    (pl.col("quantity") * (pl.col("price_charged") + pl.col("option_revenue")))
        .alias("line_revenue"),
    (pl.col("quantity") * (pl.col("cost") + pl.col("option_cost")))
        .alias("line_cost")
])

python_revenue = round(order_lines_nov_2025["line_revenue"].sum(), 2)
python_cost = round(order_lines_nov_2025["line_cost"].sum(), 2)
python_gross_profit = round(python_revenue - python_cost, 2)
python_margin = python_gross_profit / python_revenue if python_revenue else 0.0

# ----------------------------------------------------------------------
# Part 2: The application's own SQL query, run separately for comparison
# ----------------------------------------------------------------------

with duckdb.connect(database_path, read_only=True) as con:
    sql_revenue, sql_cost = con.execute("""
        SELECT
            ROUND(SUM(ol.quantity * (ol.price_charged + COALESCE(opt.option_revenue, 0))), 2) AS revenue,
            ROUND(SUM(ol.quantity * (p.cost + COALESCE(opt.option_cost, 0))), 2) AS cost
        FROM order_lines AS ol
        JOIN orders AS o ON ol.order_id = o.order_id
        JOIN products AS p ON ol.product_id = p.product_id
        LEFT JOIN (
            SELECT lo.line_id, SUM(lo.price_charged) AS option_revenue, SUM(op.cost) AS option_cost
            FROM line_options AS lo
            JOIN options AS op ON lo.option_id = op.option_id
            GROUP BY lo.line_id
        ) AS opt ON ol.line_id = opt.line_id
        WHERE DATE_TRUNC('month', o.order_datetime) = '2025-11-01'
    """).fetchone()

    # A line_id can only join to at most one row of the aggregated option
    # subquery, so if the join is correct, these two counts should match the
    # number of order lines in the month found in Part 1.
    sql_joined_row_count, sql_distinct_line_count = con.execute("""
        SELECT
            COUNT(*) AS joined_row_count,
            COUNT(DISTINCT ol.line_id) AS distinct_line_count
        FROM order_lines AS ol
        JOIN orders AS o ON ol.order_id = o.order_id
        JOIN products AS p ON ol.product_id = p.product_id
        LEFT JOIN (
            SELECT lo.line_id, SUM(lo.price_charged) AS option_revenue, SUM(op.cost) AS option_cost
            FROM line_options AS lo
            JOIN options AS op ON lo.option_id = op.option_id
            GROUP BY lo.line_id
        ) AS opt ON ol.line_id = opt.line_id
        WHERE DATE_TRUNC('month', o.order_datetime) = '2025-11-01'
    """).fetchone()

# DuckDB returns DECIMAL columns as Python Decimal objects, so convert to
# float here to match the Python-side numbers and allow the subtraction below
sql_revenue = float(sql_revenue)
sql_cost = float(sql_cost)
sql_gross_profit = round(sql_revenue - sql_cost, 2)
sql_margin = sql_gross_profit / sql_revenue if sql_revenue else 0.0

# ----------------------------------------------------------------------
# Part 3: Row counts, then the two sets of results side by side
# ----------------------------------------------------------------------

print("Row counts")
print(f"  Total order lines in order_lines.csv:              {total_order_lines}")
print(f"  Order lines in November 2025 (Python filter):      {order_lines_in_month}")
print(f"  SQL join row count (same month, same join logic):  {sql_joined_row_count}")
print(f"  SQL distinct line_id count in that join:           {sql_distinct_line_count}")

if order_lines_in_month == sql_joined_row_count == sql_distinct_line_count:
    print("  OK: all three counts match, so the SQL join neither duplicates nor drops order lines.")
else:
    print("  WARNING: the counts do not match, so the SQL join may be duplicating or dropping order lines.")

print()

comparison = pl.DataFrame({
    "Metric": ["Revenue", "Estimated Cost", "Gross Profit", "Gross Profit Margin"],
    "Python (no SQL)": [
        f"${python_revenue:,.2f}",
        f"${python_cost:,.2f}",
        f"${python_gross_profit:,.2f}",
        f"{python_margin:.1%}"
    ],
    "SQL Query": [
        f"${sql_revenue:,.2f}",
        f"${sql_cost:,.2f}",
        f"${sql_gross_profit:,.2f}",
        f"{sql_margin:.1%}"
    ],
    "Difference": [
        f"${python_revenue - sql_revenue:,.2f}",
        f"${python_cost - sql_cost:,.2f}",
        f"${python_gross_profit - sql_gross_profit:,.2f}",
        f"{(python_margin - sql_margin) * 100:.2f} pts"
    ]
})

with pl.Config(tbl_rows=-1, tbl_width_chars=100):
    print(comparison)
