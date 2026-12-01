# Business glossary (Kulhad & Co)

- **revenue**: money from delivered orders: SUM(order_items.quantity * order_items.unit_price) - orders.discount,
  only orders with status = 'delivered'. Shipping fees are not revenue.
- **gross merchandise value (GMV)**: the same sum for every order, whatever its status, before discounts.
- **order value / AOV**: revenue per delivered order.
- **profit**: revenue - SUM(order_items.quantity * products.cost).
- **units sold**: SUM(order_items.quantity) in delivered orders (returned and cancelled orders were not sold).
- **return rate**: share of orders with status = 'returned'.
- **new customer**: a customer in the month of their first order; **repeat customer**: has 2+ orders.
- **CAC (cost to get a customer)**: marketing_spend.amount for a channel and month / new customers from that channel
  that month (customers.channel, customers.signup_date).
- Money is in Indian rupees (₹). Dates are ISO text (YYYY-MM-DD): use strftime('%Y-%m', order_date) for months.
- Today is the end of the data: the data runs from 2025-01-01 to 2026-11-30.
