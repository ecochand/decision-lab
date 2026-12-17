# Decision Lab

## The Plan
Product Purpose:
My product is DecisionLab, a interactive business intelligence and strategic decision support platform. This is designed for business owners, managers, and operations professionals in hopes to help translate business data into informed operational and financial decisions. I chose this project as I aim to improve decision making skills and create a marketable project for myself as I apply for jobs post Babson. This project will build off of the existing Babson Bean Cafe database I previously worked on this semester. 

User Experience:
There are three main components to my project that help support user experience and functionality. There is a business overview, product intelligence, and a scenario lab. The business overview will have users enter date ranges and categories to create an output of revenue, gross profit, and performance trends. The product intelligence feature will create sales volume, profitability, and product opporutnities when the user inputs products and their corresponding categories. Finally, the scenerio lab presents an area to review projected finanical performance and breakeven requirments by adjusting price, cost, and sales volume inputs.

Data:
As previously stated, I plan to use the existing Babson Bean Cafe database. However to incorporate real world data into Decision Lab I plan to create an additional table called economic_indicators. This table will contain monthly data from the Producer Price Index for Roaster Cofee, which was collected by the US Bureau of Labor Statistics and was publically accessible throuhg the FRED site. 

https://fred.stlouisfed.org/series/WPU02630104

I will use python to retrive and load this data into my existing database. The data will provide users with broader economic context as they evaluate pricing strategies and potential increases in product costs within component three the Scenario Lab. Incorporating this real economic data will allow users to consider actual market conditions when evaluating hypothetical business decisions. 

Database Relationships:
The existing Babson Bean Cafe database contains seven tables: order_lines, products, line_options, options, order_line_financials, line_id, and option_id. For this application the primary tables used will be orders, order_lines, products, line_options, and options. The orders and order_lines tables will connect through order_id while order_lines and products tables connect through product_id. Line_options will connect to order_lines through line_id and to optins through option_id. 

These relationships will allow me to analyze sales volume, revenue, costs, and profitability at the category and product level. 

AI Function:
Decision Lab will incorporate a decision maker that run by AI. This will help users translate the analytical findings into actionable business recommendations. The feature will do this by interpreting financial results and identify opportunities for profitability improvements while also explaining the implications to the user. 

Within the Scenario Lab users will be able to recieve feedback on hypothetical changes to product pricing, costs, and sales volume. SQl and Python will perform the underlying financial calculations but AI will assist users with interpreting the results and understanding potential outcomes. The goal to present users who may not have an extensive anlytical background with accessible data driven decision making. 

## 2. How to Use It

DecisionLab is a single marimo app ([app.py](app.py)) that a café manager opens in a web browser.

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run marimo run app.py`

**Filters.** Two dropdowns at the top of the page, Month and Product Category, control everything below them. Choosing a month and a category (or "All") re-runs the sales query and updates every chart, metric, and table on the page for that selection.

**Financial metrics.** Three cards show Total Revenue, Estimated Gross Profit, and Gross Profit Margin for the selected month and category.

**Charts.** A bar chart compares revenue and gross profit by product. Below it, a line chart shows the Producer Price Index for Roasted Coffee over time, as real-world context for the café's own ingredient costs.

**Scenario Lab.** A slider lets the manager raise or lower every selling price by a percentage (-10% to +20%) and see projected revenue, gross profit, and margin next to the current figures, assuming sales volume, product mix, and costs stay the same.

**AI Business Advisor.** A button sends the selected month's summary figures to an AI model and displays a short, clearly labeled AI-generated summary, observation, and recommendation. It requires an `OPENROUTER_API_KEY` in a local `.env` file and is never called automatically.

**Live and recorded demo:**
- Render deployment: [https://decision-lab-wka5.onrender.com/](https://decision-lab-wka5.onrender.com/)
- Walkthrough video: (https://babson.webex.com/babson/ldr.php?RCID=6e0d4813b2bd3b772d4f5d4a3b3207d4)

## 3. The Person Who Tried It

I asked my dad, who is an experienced computer programmer, to test DecisionLab. I was interested in gaining his perspective on the product's functionality and ease of use. He explored the dashboard, adjusted the filters and tested the Scenario Lab. He asked about the source of my data and how the product could be adapted to accommodate actual business data rather than simulated data.

## 4. How I Know These Numbers Are Right

I wrote an independent verification script, [db/verify.py](db/verify.py), that checks the application's November 2025 figures two different ways:

1. **A Python-only calculation**, using Polars, that reads the original CSV files directly and never uses SQL or the `order_line_financials` view. It joins order lines to orders, products, and options by hand, sums each order line's revenue and cost, and totals the results.
2. **The application's own SQL query**, run separately against the built database, for the same month.

Row counts confirm the SQL join does not duplicate or drop data: `order_lines.csv` has 2,376 rows in total, and 114 of them belong to November 2025. Both the SQL join's row count and its count of distinct `line_id` values are also 114, so every November 2025 order line appears in the result exactly once.

| Metric | Python (no SQL) | SQL Query | Difference |
|---|---|---|---|
| Revenue | $1,072.50 | $1,072.50 | $0.00 |
| Estimated Cost | $364.72 | $364.72 | $0.00 |
| Gross Profit | $707.78 | $707.78 | $0.00 |
| Gross Profit Margin | 66.0% | 66.0% | 0.00 pts |

The two independent methods agree exactly, which supports the application's SQL calculations.

November 2025 is a partial month: the café's order data begins on November 9, 2025, so this month has no sales for November 1-8. It should not be read as a full month of performance, and the application labels it as such (see Section 5).

## 5. Your SQL Join and Your AI Step

**The SQL join**, in the [main sales query cell](app.py#L75), joins `order_lines` to `orders` (on `order_id`) and `products` (on `product_id`), then uses a `LEFT JOIN` to a subquery that sums each order line's options first (grouped by `line_id`) before adding them to the line's own price and cost. Summing the options separately, before the join, is what keeps an order line with several options from being counted more than once.

**The partial-month check**, in [this cell](app.py#L122), queries the earliest and latest `order_datetime` in the `orders` table and flags the selected month as partial if it matches either one. This flag is used by the warning banner, and is also passed into the AI prompt below.

**The AI step**, in [this cell](app.py#L372), only runs after the manager clicks "Generate Business Insights." It builds a text prompt containing the selected month, category, partial-month status, the three summary metrics, and a per-product list of revenue and gross profit, then sends that prompt to the OpenRouter API (model `deepseek/deepseek-v4.1-flash-1017`) and displays the model's response inside a callout labeled as AI-generated. The model never sees the database directly, only the summary figures already computed by SQL and Python.

Technical notes for your own write-up:
- The option subquery's `GROUP BY lo.line_id` is what prevents double-counting when an order line has more than one option.
- `COALESCE(opt.option_revenue, 0)` and `COALESCE(opt.option_cost, 0)` handle order lines that have no options at all (the `LEFT JOIN` would otherwise leave those as `NULL`).
- The AI prompt explicitly instructs the model not to invent numbers or assume causation, and the response is wrapped in `mo.callout(..., kind="info")` with a "not verified by a human" label.

## 6. The Verification Question

This application was built with AI-assisted coding (GitHub Copilot). During development, a bug was found and corrected: the partial-month check originally compared the selected month only to the most recent order date, so it correctly flagged November 2026 (the most recent month) as partial but did not flag November 2025 (the first month, which only has data from November 9 onward). This was corrected by checking the selected month against both the earliest and latest order dates, and the fix was verified by selecting both November 2025 and November 2026 in the running app and confirming the partial-month warning appeared for each one, and did not appear for a full month (December 2025).

The independent verification described in Section 4 was also performed with AI assistance, comparing a from-scratch Python calculation against the application's SQL query.

Throughout the development of DecisionLab, I gained a greater appreciation for the importance of verifying AI-generated code. Although AI assistance allowed me to build a product beyond my existing technical capabilities, I recognize that a functioning application does not necessarily mean that the underlying logic is correct. The partial-month issue demonstrated the importance of testing different scenarios rather than relying on a single successful result. I also learned the value of independently verifying calculations, particularly when the information presented could influence business decisions. Moving forward, I feel more confident using AI as a development tool, but recognize that I am ultimately responsible for understanding, testing and validating the outputs of my product.

## 7. Going Further

The Going Further feature is the **Scenario Lab: Pricing Analysis**, a pricing scenario calculator in [app.py](app.py#L217). It lets a manager choose a price adjustment from -10% to +20% (defaulting to 0%) and see projected revenue, gross profit, and gross profit margin next to the current figures for the selected month and category.

**Calculation:** revenue is scaled by `(1 + adjustment / 100)`. Cost is held constant and backed out as `current_cost = total_revenue - total_gross_profit`, so `projected_gross_profit = projected_revenue - current_cost`.

**Assumptions:** sales volume, product mix, and product costs are all assumed to stay the same as they actually occurred; the calculator does not model how customers might respond to a price change, so it is illustrative, not a forecast.

**Tests performed during development**, for November 2025, All categories:
- At 0% adjustment, the projected figures matched the current figures exactly ($1,072.50 revenue, $707.78 gross profit, 66.0% margin, $0.00 change).
- At +5% adjustment, projected revenue was $1,126.12, projected gross profit was $761.40, and the estimated change in gross profit was +$53.62, which matches $1,072.50 x 1.05 calculated by hand.


## 8. Future Development Roadmap

The current application is a functional first version of DecisionLab that aligns with the overarching purpose of my original project plan. The application incorporates business performance analysis, product-level financial insights, a pricing Scenario Lab, an AI Business Advisor and real-world economic data. During development, I narrowed the scope of certain features to prioritize functionality, accuracy and usability. Following peer feedback, I also improved the visual design of the application and incorporated a breakdown of the underlying Scenario Lab calculations to improve transparency.

Based on my original project plan and peer feedback, opportunities for future development include:

- Expanded business performance analysis: Incorporating customizable date ranges, quarterly performance reporting, multi-month trend charts and period-over-period comparisons.

- Expanded product intelligence: Building upon the existing product-level financial analysis to identify underperforming products, sales volume trends and opportunities for profitability improvements.

- Advanced scenario modeling: Allowing users to adjust costs and sales volume in addition to pricing, as well as incorporating breakeven analysis.

- AI-assisted scenario interpretation: Extending the AI Business Advisor to interpret hypothetical financial outcomes generated within the Scenario Lab.

Additional opportunities for future development include demand forecasting and allowing users to upload their own business data rather than relying on the existing simulated café dataset.
