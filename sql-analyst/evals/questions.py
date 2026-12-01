"""20 questions with SQL we checked by hand. The analyst passes a question when its result holds the same values."""
REV = "SUM(i.quantity * i.unit_price)"   # item total; revenue per order = items - discount, delivered only
ORDER_REV = ("(SELECT o.*, t.items - o.discount AS revenue FROM orders o JOIN (SELECT order_id, SUM(quantity * unit_price) "
             "AS items FROM order_items GROUP BY order_id) t ON t.order_id = o.id WHERE o.status = 'delivered')")

QUESTIONS = [
    ("How many customers do we have?", "SELECT COUNT(*) FROM customers"),
    ("How many products do we sell?", "SELECT COUNT(*) FROM products"),
    ("How many orders were placed in October 2026?",
     "SELECT COUNT(*) FROM orders WHERE order_date BETWEEN '2026-10-01' AND '2026-10-31'"),
    ("What was total revenue in 2025?", f"SELECT SUM(revenue) FROM {ORDER_REV} WHERE order_date LIKE '2025%'"),
    ("Which city has the most customers?",
     "SELECT city FROM customers GROUP BY city ORDER BY COUNT(*) DESC LIMIT 1"),
    ("What is the most expensive product?", "SELECT name FROM products ORDER BY price DESC LIMIT 1"),
    ("How many orders were returned in total?", "SELECT COUNT(*) FROM orders WHERE status = 'returned'"),
    ("What share of orders are paid by cash on delivery, in percent?",
     "SELECT ROUND(100.0 * AVG(payment_method = 'COD'), 1) FROM orders"),
    ("Which product sold the most units in 2026?",
     "SELECT p.name FROM order_items i JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id "
     "WHERE o.order_date LIKE '2026%' GROUP BY p.name ORDER BY SUM(i.quantity) DESC LIMIT 1"),
    ("What was the average order value of delivered orders in November 2026?",
     f"SELECT ROUND(AVG(revenue), 0) FROM {ORDER_REV} WHERE order_date LIKE '2026-11%'"),
    ("How many orders used the FIRST50 coupon?", "SELECT COUNT(*) FROM orders WHERE coupon = 'FIRST50'"),
    ("Which acquisition channel brought the most customers?",
     "SELECT channel FROM customers GROUP BY channel ORDER BY COUNT(*) DESC LIMIT 1"),
    ("How much did we spend on marketing in 2025?", "SELECT SUM(amount) FROM marketing_spend WHERE month LIKE '2025%'"),
    ("Which category brought the most revenue in 2026?",
     "SELECT p.category FROM order_items i JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id "
     "WHERE o.status = 'delivered' AND o.order_date LIKE '2026%' GROUP BY p.category ORDER BY SUM(i.quantity * i.unit_price) DESC LIMIT 1"),
    ("What is the return rate of COD orders, in percent?",
     "SELECT ROUND(100.0 * AVG(status = 'returned'), 1) FROM orders WHERE payment_method = 'COD'"),
    ("How many customers placed more than one order?",
     "SELECT COUNT(*) FROM (SELECT customer_id FROM orders GROUP BY customer_id HAVING COUNT(*) > 1)"),
    ("Which month of 2026 had the highest revenue?",
     f"SELECT strftime('%Y-%m', order_date) FROM {ORDER_REV} WHERE order_date LIKE '2026%' GROUP BY 1 ORDER BY SUM(revenue) DESC LIMIT 1"),
    ("How many units of Masala Chai were sold in July 2026?",
     "SELECT SUM(i.quantity) FROM order_items i JOIN orders o ON o.id = i.order_id JOIN products p ON p.id = i.product_id "
     "WHERE p.name = 'Masala Chai' AND o.status = 'delivered' AND o.order_date LIKE '2026-07%'"),
    ("Which state has the highest return rate?",
     "SELECT c.state FROM orders o JOIN customers c ON c.id = o.customer_id GROUP BY c.state ORDER BY AVG(o.status = 'returned') DESC LIMIT 1"),
    ("How many new customers signed up through Instagram in 2026?",
     "SELECT COUNT(*) FROM customers WHERE channel = 'Instagram' AND signup_date LIKE '2026%'"),
]
