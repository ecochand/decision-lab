import marimo

__generated_with = "0.24.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import duckdb
    import polars as pl
    import altair as alt

    database_path = mo.notebook_dir() / "db" / "database.duckdb"
    return alt, database_path, duckdb, mo, pl


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    # DecisionLab

    ### Business Performance and Decision Support

    DecisionLab helps café managers understand how sales and profitability are trending, and how external coffee pricing pressures might affect costs. Choose a month and a product category below to explore performance for that period.
    """)
    return


@app.cell
def _(database_path, duckdb):
    # Find every month that has at least one order, to build the month dropdown
    with duckdb.connect(database_path, read_only=True) as _con:
        available_months = _con.sql("""
            SELECT DISTINCT DATE_TRUNC('month', order_datetime) AS month
            FROM orders
            ORDER BY month
        """).pl()

    return (available_months,)


@app.cell
def _(available_months, mo):
    # Show each month as a readable label (e.g. "November 2025") but keep its
    # first-of-month date as the underlying value used in the SQL query below
    month_options = {
        month_value.strftime("%B %Y"): month_value.strftime("%Y-%m-%d")
        for month_value in available_months["month"].to_list()
    }

    month_dropdown = mo.ui.dropdown(
        options=month_options,
        value=list(month_options.keys())[-1],
        label="Month"
    )

    category_dropdown = mo.ui.dropdown(
        options=["All", "coffee", "tea", "food", "other"],
        value="All",
        label="Product Category"
    )

    mo.hstack([month_dropdown, category_dropdown])
    return category_dropdown, month_dropdown


@app.cell
def _(category_dropdown, database_path, duckdb, month_dropdown, pl):
    selected_month = month_dropdown.value
    selected_category = category_dropdown.value

    # This query follows the same logic as the order_line_financials view:
    # options are summed per order line first, then added to the product's own
    # price and cost, so a line with several options is not double counted.
    with duckdb.connect(database_path, read_only=True) as _con:
        sales_by_product = _con.execute(
            """
            SELECT
                p.product_name,
                p.category,
                ROUND(SUM(ol.quantity * (ol.price_charged + COALESCE(opt.option_revenue, 0))), 2) AS revenue,
                ROUND(SUM(ol.quantity * (p.cost + COALESCE(opt.option_cost, 0))), 2) AS cost
            FROM order_lines AS ol
            JOIN orders AS o
                ON ol.order_id = o.order_id
            JOIN products AS p
                ON ol.product_id = p.product_id
            LEFT JOIN (
                SELECT
                    lo.line_id,
                    SUM(lo.price_charged) AS option_revenue,
                    SUM(op.cost) AS option_cost
                FROM line_options AS lo
                JOIN options AS op
                    ON lo.option_id = op.option_id
                GROUP BY lo.line_id
            ) AS opt
                ON ol.line_id = opt.line_id
            WHERE DATE_TRUNC('month', o.order_datetime) = ?
              AND (? = 'All' OR p.category = ?)
            GROUP BY p.product_name, p.category
            ORDER BY revenue DESC
            """,
            [selected_month, selected_category, selected_category]
        ).pl()

    sales_by_product = sales_by_product.with_columns(
        (pl.col("revenue") - pl.col("cost")).alias("gross_profit")
    )

    return (sales_by_product,)


@app.cell
def _(sales_by_product):
    # Guard against an empty selection so the app never crashes or divides by zero
    if sales_by_product.is_empty():
        total_revenue = 0.0
        total_gross_profit = 0.0
        gross_profit_margin = 0.0
    else:
        total_revenue = float(sales_by_product["revenue"].sum())
        total_gross_profit = float(sales_by_product["gross_profit"].sum())
        gross_profit_margin = (
            total_gross_profit / total_revenue if total_revenue > 0 else 0.0
        )

    return gross_profit_margin, total_gross_profit, total_revenue


@app.cell
def _(gross_profit_margin, mo, total_gross_profit, total_revenue):
    mo.hstack([
        mo.stat(
            value=f"${total_revenue:,.2f}",
            label="Total Revenue",
            bordered=True
        ),
        mo.stat(
            value=f"${total_gross_profit:,.2f}",
            label="Estimated Gross Profit",
            bordered=True
        ),
        mo.stat(
            value=f"{gross_profit_margin:.1%}",
            label="Gross Profit Margin",
            bordered=True
        ),
    ])
    return


@app.cell
def _(alt, mo, sales_by_product):
    if sales_by_product.is_empty():
        revenue_profit_chart = mo.md("No sales were recorded for this selection.")
    else:
        _chart = alt.Chart(sales_by_product).transform_fold(
            ["revenue", "gross_profit"],
            as_=["metric", "amount"]
        ).mark_bar().encode(
            x=alt.X("product_name:N", title="Product", sort="-y"),
            y=alt.Y("amount:Q", title="Amount ($)"),
            color=alt.Color("metric:N", title="Metric"),
            xOffset="metric:N",
            tooltip=["product_name:N", "metric:N", "amount:Q"]
        ).properties(title="Revenue and Gross Profit by Product")

        revenue_profit_chart = mo.ui.altair_chart(_chart)

    revenue_profit_chart
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## External Economic Indicator: Roasted Coffee Prices

    The chart below is real-world data, not simulated café data. It is the monthly Producer Price Index for Roasted Coffee, published by the U.S. Bureau of Labor Statistics and retrieved from [FRED series WPU02630104](https://fred.stlouisfed.org/series/WPU02630104). A rising index suggests higher wholesale coffee prices, which can affect the café's ingredient costs.
    """)
    return


@app.cell
def _(database_path, duckdb):
    with duckdb.connect(database_path, read_only=True) as _con:
        coffee_ppi_data = _con.sql("""
            SELECT observation_date, coffee_ppi
            FROM coffee_ppi
            ORDER BY observation_date
        """).pl()

    return (coffee_ppi_data,)


@app.cell
def _(alt, coffee_ppi_data, mo):
    if coffee_ppi_data.is_empty():
        coffee_ppi_chart = mo.md("No coffee PPI data is available.")
    else:
        _chart = alt.Chart(coffee_ppi_data).mark_line(point=True).encode(
            x=alt.X("observation_date:T", title="Month"),
            y=alt.Y("coffee_ppi:Q", title="Producer Price Index"),
            tooltip=["observation_date:T", "coffee_ppi:Q"]
        ).properties(title="Producer Price Index: Roasted Coffee (FRED series WPU02630104)")

        coffee_ppi_chart = mo.ui.altair_chart(_chart)

    coffee_ppi_chart
    return


if __name__ == "__main__":
    app.run()
