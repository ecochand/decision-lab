import marimo

__generated_with = "0.24.2"
app = marimo.App(width="full", app_title="DecisionLab", css_file="decisionlab.css")


@app.cell
def _():
    import os
    import marimo as mo
    import duckdb
    import polars as pl
    import altair as alt
    import requests
    from dotenv import load_dotenv

    # Reads the .env file (if one exists) so OPENROUTER_API_KEY can be set locally
    load_dotenv()

    database_path = mo.notebook_dir() / "db" / "database.duckdb"
    return alt, database_path, duckdb, mo, os, pl, requests


@app.cell(hide_code=True)
def _(mo):
    mo.Html("""
    <header class="dl-hero">
      <div class="dl-brand">
        <div class="dl-mark" aria-hidden="true">DL</div>
        <div>
          <h1>DecisionLab<span>.</span></h1>
          <p>Business intelligence for café managers</p>
        </div>
      </div>
      <div class="dl-hero-copy">
        <h2>Make informed business decisions.</h2>
        <p>Explore sales, profitability and pricing scenarios using café transaction data and real-world coffee market data.</p>
      </div>
    </header>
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

    mo.vstack([
        mo.md("## Business Performance"),
        mo.md("Choose a month and category to explore the café's financial results."),
        mo.hstack([month_dropdown, category_dropdown], wrap=True),
    ]).style({
        "background": "#FFFFFF", "border": "1px solid #E4DCCF",
        "border-radius": "16px", "padding": "20px 24px",
    })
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

    return sales_by_product, selected_category, selected_month


@app.cell
def _(database_path, duckdb, selected_month):
    # The café's data starts partway through its first month and stops
    # partway through its most recent month, so both ends are incomplete.
    # Flag that here so the KPIs, chart, and AI advisor can all warn the user
    # instead of reading a partial month as a sales increase or decline.
    with duckdb.connect(database_path, read_only=True) as _con:
        earliest_order_date, most_recent_order_date = _con.sql(
            "SELECT MIN(order_datetime), MAX(order_datetime) FROM orders"
        ).fetchone()

    selected_month_is_partial = selected_month[:7] in (
        earliest_order_date.strftime("%Y-%m"),
        most_recent_order_date.strftime("%Y-%m"),
    )

    return (selected_month_is_partial,)


@app.cell
def _(mo, selected_month_is_partial):
    if selected_month_is_partial:
        partial_month_notice = mo.callout(
            "This month only contains partial-month sales, because it is "
            "either the first or the most recent month in the data. Do not "
            "compare it to a full month as if it were an increase or decline.",
            kind="warn"
        )
    else:
        partial_month_notice = mo.md("")

    partial_month_notice
    return (partial_month_notice,)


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
    mo.Html(f"""
    <div class="dl-kpis">
      <div class="dl-kpi">
        <div class="dl-kpi-label">Total Revenue</div>
        <div class="dl-kpi-value">${total_revenue:,.2f}</div>
        <div class="dl-kpi-detail">Product and option sales</div>
      </div>
      <div class="dl-kpi">
        <div class="dl-kpi-label">Estimated Gross Profit</div>
        <div class="dl-kpi-value">${total_gross_profit:,.2f}</div>
        <div class="dl-kpi-detail">Revenue less estimated costs</div>
      </div>
      <div class="dl-kpi">
        <div class="dl-kpi-label">Gross Profit Margin</div>
        <div class="dl-kpi-value">{gross_profit_margin:.1%}</div>
        <div class="dl-kpi-detail">Share of revenue retained</div>
      </div>
    </div>
    """)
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
            color=alt.Color(
                "metric:N",
                title=None,
                scale=alt.Scale(
                    domain=["revenue", "gross_profit"],
                    range=["#71866A", "#BC8268"],
                ),
                legend=alt.Legend(
                    orient="top",
                    labelExpr="datum.label === 'revenue' ? 'Revenue' : 'Gross Profit'",
                ),
            ),
            xOffset="metric:N",
            tooltip=["product_name:N", "metric:N", "amount:Q"]
        ).properties(
            title="Revenue and Gross Profit by Product",
            width="container",
            height=310,
        ).configure(background="#FFFFFF").configure_view(stroke=None).configure_axis(
            labelColor="#41352E", titleColor="#41352E", gridColor="#EEE9E0",
            domainColor="#DED7CA", labelFontSize=12, titleFontSize=12,
        ).configure_title(
            color="#41352E", fontSize=17, anchor="start", offset=16,
        ).configure_legend(labelColor="#41352E")

        revenue_profit_chart = mo.ui.altair_chart(_chart)

    mo.vstack([revenue_profit_chart]).style({
        "background": "#FFFFFF", "border": "1px solid #E4DCCF",
        "border-radius": "16px", "padding": "20px 24px",
    })
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Scenario Lab: Pricing Analysis

    Explore how a change in selling prices could affect revenue, gross profit and margin.

    **Assumptions:** This is an illustrative what-if scenario, not a forecast. Sales volume, product mix and costs stay constant; changes in customer demand are not modeled.
    """).style({
        "background": "#E9EEE4", "border": "1px solid #D3DDCD",
        "border-radius": "16px", "padding": "20px 24px", "color": "#41352E",
    })
    return


@app.cell
def _(mo):
    # Lets the user raise or lower every selling price by the same percentage
    price_adjustment_slider = mo.ui.slider(
        start=-10,
        stop=20,
        step=1,
        value=0,
        label="Price adjustment (%)",
        show_value=True
    )
    price_adjustment_slider.style({
        "background": "#FFFFFF", "border": "1px solid #E4DCCF",
        "border-radius": "16px", "padding": "20px 24px",
    })
    return (price_adjustment_slider,)


@app.cell
def _(
    price_adjustment_slider,
    sales_by_product,
    total_gross_profit,
    total_revenue,
):
    price_adjustment_percent = price_adjustment_slider.value

    if sales_by_product.is_empty():
        # Nothing to scale, so the projection is the same as the (zero) current figures
        current_cost = 0.0
        projected_revenue = 0.0
        projected_gross_profit = 0.0
        projected_gross_profit_margin = 0.0
    else:
        # Costs don't change with price, so back them out from revenue and gross profit
        current_cost = total_revenue - total_gross_profit

        # Raising price by x% multiplies revenue by (1 + x/100); cost is unchanged
        price_multiplier = 1 + (price_adjustment_percent / 100)
        projected_revenue = total_revenue * price_multiplier
        projected_gross_profit = projected_revenue - current_cost
        projected_gross_profit_margin = (
            projected_gross_profit / projected_revenue
            if projected_revenue > 0 else 0.0
        )

    gross_profit_change = projected_gross_profit - total_gross_profit

    return (
        gross_profit_change,
        projected_gross_profit,
        projected_gross_profit_margin,
        projected_revenue,
    )


@app.cell
def _(
    gross_profit_margin,
    gross_profit_change,
    mo,
    pl,
    projected_gross_profit,
    projected_gross_profit_margin,
    projected_revenue,
    total_gross_profit,
    total_revenue,
):
    scenario_comparison_table = pl.DataFrame({
        "Metric": ["Revenue", "Gross Profit", "Gross Profit Margin"],
        "Current Performance": [
            f"${total_revenue:,.2f}",
            f"${total_gross_profit:,.2f}",
            f"{gross_profit_margin:.1%}"
        ],
        "Projected Performance": [
            f"${projected_revenue:,.2f}",
            f"${projected_gross_profit:,.2f}",
            f"{projected_gross_profit_margin:.1%}"
        ]
    })

    mo.vstack([
        mo.ui.table(scenario_comparison_table, selection=None),
        mo.Html(f"""
        <div class="dl-scenario-result">
          <div>Estimated change in gross profit</div>
          <strong>${gross_profit_change:,.2f}</strong>
        </div>
        """)
    ]).style({
        "background": "#FFFFFF", "border": "1px solid #E4DCCF",
        "border-radius": "16px", "padding": "20px 24px",
    })
    return

@app.cell(hide_code=True)
def _(
    mo,
    price_adjustment_slider,
    total_revenue,
    total_gross_profit,
    projected_revenue,
    projected_gross_profit,
    projected_gross_profit_margin,
):
    _cost = total_revenue - total_gross_profit
    _multiplier = 1 + price_adjustment_slider.value / 100

    _margin_calculation = (
        f"${projected_gross_profit:,.2f} ÷ "
        f"${projected_revenue:,.2f} × 100"
        f" = {projected_gross_profit_margin:.1%}"
        if projected_revenue > 0
        else "No revenue available to calculate margin."
    )

    mo.Html(f"""
    <div style="background: white;
                border: 1px solid #E4DCCF;
                border-radius: 16px;
                padding: 24px;
                color: #41352E;">

        <h3>How Are These Figures Calculated?</h3>

        <p><b>Estimated Cost</b><br>
        ${total_revenue:,.2f} − ${total_gross_profit:,.2f}
        = ${_cost:,.2f}</p>

        <hr>

        <p><b>Projected Revenue</b><br>
        ${total_revenue:,.2f} × {_multiplier:.2f}
        = ${projected_revenue:,.2f}</p>

        <hr>

        <p><b>Projected Gross Profit</b><br>
        ${projected_revenue:,.2f} − ${_cost:,.2f}
        = ${projected_gross_profit:,.2f}</p>

        <hr>

        <p><b>Projected Gross Profit Margin</b><br>
        {_margin_calculation}</p>

    </div>
    """)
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
        _chart = alt.Chart(coffee_ppi_data).mark_line(
            point=True, color="#71866A", strokeWidth=3
        ).encode(
            x=alt.X("observation_date:T", title="Month"),
            y=alt.Y("coffee_ppi:Q", title="Producer Price Index"),
            tooltip=["observation_date:T", "coffee_ppi:Q"]
        ).properties(
            title="Producer Price Index: Roasted Coffee",
            width="container", height=240,
        ).configure(background="#FFFFFF").configure_view(stroke=None).configure_axis(
            labelColor="#41352E", titleColor="#41352E", gridColor="#EEE9E0",
            domainColor="#DED7CA", labelFontSize=12, titleFontSize=12,
        ).configure_title(
            color="#41352E", fontSize=17, anchor="start", offset=16,
        )

        coffee_ppi_chart = mo.ui.altair_chart(_chart)

    mo.vstack([coffee_ppi_chart]).style({
        "background": "#FFFFFF", "border": "1px solid #E4DCCF",
        "border-radius": "16px", "padding": "20px 24px",
    })
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## AI Business Advisor

    The advisor interprets the selected financial results and suggests a next step. It receives summary figures, not the raw database. Responses are AI-generated opinions, not verified facts.
    """).style({
        "background": "#E9EEE4", "border": "1px solid #D3DDCD",
        "border-radius": "16px", "padding": "20px 24px", "color": "#41352E",
    })
    return


@app.cell
def _(mo):
    # The AI call only runs when the manager clicks this button, so it is
    # never triggered just by changing the month or category dropdowns
    generate_insights_button = mo.ui.run_button(label="Generate Business Insights")
    generate_insights_button.style({
        "background": "#FFFFFF", "border": "1px solid #E4DCCF",
        "border-radius": "16px", "padding": "16px 24px",
    })
    return (generate_insights_button,)


@app.cell
def _(
    generate_insights_button,
    gross_profit_margin,
    mo,
    os,
    requests,
    sales_by_product,
    selected_category,
    selected_month,
    selected_month_is_partial,
    total_gross_profit,
    total_revenue,
):
    # mo.stop skips the rest of this cell until the button above is clicked
    mo.stop(not generate_insights_button.value, mo.md(""))

    api_key = os.environ.get("OPENROUTER_API_KEY")

    if not api_key:
        ai_advisor_output = mo.callout(
            "No OPENROUTER_API_KEY was found. Add it to a local .env file "
            "(as OPENROUTER_API_KEY=your_key_here) to enable the AI advisor. "
            "Never commit this key to the repository.",
            kind="warn"
        )
    elif sales_by_product.is_empty():
        ai_advisor_output = mo.callout(
            "There is no sales data for the selected month and category, so "
            "there is nothing for the AI advisor to analyze.",
            kind="warn"
        )
    else:
        # List each product's revenue and gross profit so the model can refer
        # to specific products instead of only the totals
        product_lines = [
            f"- {row['product_name']} ({row['category']}): "
            f"revenue ${row['revenue']:.2f}, gross profit ${row['gross_profit']:.2f}"
            for row in sales_by_product.to_dicts()
        ]
        product_performance_text = "\n".join(product_lines)

        partial_month_text = (
            "Yes, this is either the first or the most recent month in the "
            "data, so it only has partial-month sales. Do not describe it as "
            "an increase or a decline compared to a full month."
            if selected_month_is_partial else "No, this is a complete month."
        )

        prompt = f"""
You are a business analyst assistant for a small café. Use only the numbers
given below. Do not invent numbers, do not assume causation, and do not make
claims the data does not support.

Selected month: {selected_month}
Selected product category: {selected_category}
Is this a partial (in-progress) month: {partial_month_text}

Total revenue: ${total_revenue:.2f}
Total estimated gross profit: ${total_gross_profit:.2f}
Gross profit margin: {gross_profit_margin:.1%}

Revenue and gross profit by product:
{product_performance_text}

Reply with exactly these three sections:
1. Summary: one or two sentences on overall performance.
2. Key Observation: one observation that is directly supported by the numbers above.
3. Recommendation: one actionable suggestion for the café manager.
"""

        request_body = {
            # The class API key's teaching-workspace guardrails only allow this model
            "model": "deepseek/deepseek-v4.1-flash-1017",
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }

        try:
            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=request_body,
                timeout=30
            )
            response.raise_for_status()
            ai_message = response.json()["choices"][0]["message"]["content"]

            # Escape $ so mo.md doesn't mistake dollar amounts for KaTeX math
            ai_message_display = ai_message.replace("$", "\\$")

            ai_advisor_output = mo.callout(
                mo.md(f"**AI-generated insight (not verified by a human):**\n\n{ai_message_display}"),
                kind="info"
            )
        except requests.exceptions.RequestException as request_error:
            ai_advisor_output = mo.callout(
                f"The AI request failed: {request_error}",
                kind="danger"
            )

    ai_advisor_output
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    ## Future Development Roadmap

    This is a functional first version of DecisionLab. Planned future features include customizable date-range filters, quarterly performance reporting and multi-month trend analysis, expanded product-level opportunity analysis, a Scenario Lab that also adjusts costs and sales volume with breakeven analysis, demand forecasting, and the ability for businesses to upload their own sales data.
    """)
    return


if __name__ == "__main__":
    app.run()
