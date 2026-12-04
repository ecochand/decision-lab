# Your project's name

## The Plan
Product Purpose 
My product is DecisionLab, a interactive business intelligence and strategic decision support platform. This is designed for business owners, managers, and operations professionals in hopes to help translate business data into informed operational and financial decisions. I chose this project as I aim to improve decision making skills and create a marketable project for myself as I apply for jobs post Babson. This project will build off of the existing Babson Bean Cafe database I previously worked on this semester. 

User Experience 
There are three main components to my project that help support user experience and functionality. There is a business overview, product intelligence, and a scenario lab. The business overview will have users enter date ranges and categories to create an output of revenue, gross profit, and performance trends. The product intelligence feature will create sales volume, profitability, and product opporutnities when the user inputs products and their corresponding categories. Finally, the scenerio lab presents an area to review projected finanical performance and breakeven requirments by adjusting price, cost, and sales volume inputs.

Data 
As previously stated, I plan to use the existing Babson Bean Cafe database. However to incorporate real world data into Decision Lab I plan to create an additional table called economic_indicators. This table will contain monthly data from the Producer Price Index for Roaster Cofee, which was collected by the US Bureau of Labor Statistics and was publically accessible throuhg the FRED site. 

https://fred.stlouisfed.org/series/WPU02630104

I will use python to retrive and load this data into my existing database. The data will provide users with broader economic context as they evaluate pricing strategies and potential increases in product costs within component three the Scenario Lab. Incorporating this real economic data will allow users to consider actual market conditions when evaluating hypothetical business decisions. 

Database Relationships 
The existing Babson Bean Cafe database contains seven tables: order_lines, products, line_options, options, order_line_financials, line_id, and option_id. For this application the primary tables used will be orders, order_lines, products, line_options, and options. The orders and order_lines tables will connect through order_id while order_lines and products tables connect through product_id. Line_options will connect to order_lines through line_id and to optins through option_id. 

These relationships will allow me to analyze sales volume, revenue, costs, and profitability at the category and product level. 

AI Function 
Decision Lab will incorporate a decision maker that run by AI. This will help users translate the analytical findings into actionable business recommendations. The feature will do this by interpreting financial results and identify opportunities for profitability improvements while also explaining the implications to the user. 

Within the Scenario Lab users will be able to recieve feedback on hypothetical changes to product pricing, costs, and sales volume. SQl and Python will perform the underlying financial calculations but AI will assist users with interpreting the results and understanding potential outcomes. The goal to present users who may not have an extensive anlytical background with accessible data driven decision making. 

## How to use it

1. Open this folder in a terminal.
2. `uv sync`
3. `uv run marimo run <your-notebook>.py`, with the path to your notebook in place of `<your-notebook>.py`, angle brackets included.
