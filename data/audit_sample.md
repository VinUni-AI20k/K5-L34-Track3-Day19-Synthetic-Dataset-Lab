# Mẫu để chấm tay

15 mẫu giữ + 15 mẫu bị verifier loại, chọn ngẫu nhiên bằng `random.Random(19)`.
Điền cột **Người chấm** (Đúng/Sai) rồi đếm số ca đồng ý với verifier.

| # | id | template | verifier | lý do | SQL | Người chấm |
|--:|--|--|--|--|--|--|
| 1 | 94-0 | never_paid | PASS |  | `SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders WHERE status = 'paid') ORDER BY name ASC` | |
| 2 | 5-4 | never_ordered | PASS |  | `SELECT name FROM products EXCEPT SELECT T2.product_name FROM (SELECT product_id, name AS product_name FROM order_items JOIN products ON order_items.product_id = products.id) T2` | |
| 3 | 73-0 | top_customers | PASS |  | `SELECT c.name, COUNT(o.id) AS paid_orders FROM customers c JOIN orders o ON c.id = o.customer_id AND o.status = 'paid' GROUP BY c.id ORDER BY paid_orders DESC, c.name ASC LIMIT 4` | |
| 4 | 15-5 | never_ordered | PASS |  | `SELECT name FROM products WHERE id NOT IN (SELECT DISTINCT product_id FROM order_items) ORDER BY name` | |
| 5 | 72-2 | revenue_year | PASS |  | `SELECT SUM(quantity * price) as revenue FROM order_items INNER JOIN orders ON order_items.order_id = orders.id INNER JOIN products ON order_items.product_id = products.id WHERE orders.status = 'paid' AND order_date LIKE ` | |
| 6 | 25-4 | never_ordered | PASS |  | `SELECT name FROM products WHERE id NOT IN (SELECT product_id FROM order_items) ORDER BY name ASC` | |
| 7 | 57-1 | big_spenders | PASS |  | `SELECT c.name, SUM(i.quantity * p.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items i ON o.id = i.order_id JOIN products p ON i.product_id = p.id WHERE o.status = 'paid' GROUP ` | |
| 8 | 49-0 | category_customers | PASS |  | `SELECT p.category, COUNT(DISTINCT o.customer_id) AS n_customers FROM products p JOIN order_items oi ON p.id = oi.product_id JOIN orders o ON oi.order_id = o.id WHERE o.status = 'paid' GROUP BY p.category HAVING n_custome` | |
| 9 | 73-2 | top_customers | PASS |  | `SELECT c.name, COUNT(o.id) AS paid_orders FROM customers c JOIN orders o ON c.id = o.customer_id WHERE o.status = 'paid' GROUP BY c.id ORDER BY paid_orders DESC, c.name ASC LIMIT 4` | |
| 10 | 39-3 | category_customers | PASS |  | `SELECT T2.category, COUNT(DISTINCT T1.customer_id) AS n_customers FROM orders AS T1 JOIN customers AS T3 ON T1.customer_id = T3.id JOIN order_items AS T4 ON T1.id = T4.order_id JOIN products AS T2 ON T4.product_id = T2.i` | |
| 11 | 81-3 | products_by_price | PASS |  | `SELECT p.name, p.price FROM products AS p WHERE p.category = 'books' AND p.price > 185 ORDER BY p.price DESC, p.name ASC` | |
| 12 | 20-1 | count_city | PASS |  | `SELECT COUNT(id) AS n_customers FROM customers WHERE city = 'Hanoi'` | |
| 13 | 82-3 | revenue_year | PASS |  | `SELECT SUM(quantity * price) AS revenue  FROM order_items  JOIN orders ON order_items.order_id = orders.id  JOIN products ON order_items.product_id = products.id  WHERE orders.status = 'paid' AND orders.order_date LIKE '` | |
| 14 | 34-0 | never_paid | PASS |  | `SELECT name FROM customers WHERE id NOT IN (SELECT DISTINCT customer_id FROM orders WHERE status = 'paid') ORDER BY name` | |
| 15 | 15-0 | never_ordered | PASS |  | `SELECT name FROM products WHERE id NOT IN (SELECT product_id FROM order_items) ORDER BY name ASC` | |
| 16 | 33-3 | top_customers | FAIL | wrong_result | `SELECT c.name, COUNT(*) AS paid_orders FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oi ON o.id = oi.order_id WHERE o.status = 'paid' GROUP BY c.id ORDER BY paid_orders DESC, c.name ASC LIMIT 4` | |
| 17 | 49-1 | category_customers | FAIL | sql_error | `SELECT T2.category, COUNT(DISTINCT T1.customer_id) AS n_customers FROM order_items AS T1 JOIN orders AS T3 ON T1.order_id = T3.id JOIN products AS T2 ON T1.product_id = T2.id WHERE T3.status = 'paid' GROUP BY T2.category` | |
| 18 | 38-4 | busiest_month | FAIL | sql_error | `SELECT LEFT(order_date, 7) AS month, COUNT(*) AS n_orders FROM orders WHERE order_date LIKE '2023-%' GROUP BY LEFT(order_date, 7) ORDER BY n_orders ASC, order_date ASC LIMIT 1` | |
| 19 | 36-1 | avg_order_value_city | FAIL | sql_error | `SELECT      c.city,      AVG(oav.value) AS avg_order_value FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      (SELECT          oi.order_id,          SUM(i.quantity * p.price) AS value       FROM  ` | |
| 20 | 16-2 | avg_order_value_city | FAIL | wrong_result | `SELECT      c.city,      CAST(SUM(oq.quantity * p.price) AS REAL) / COUNT(oq.order_id) AS avg_order_value FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      order_items oq ON oq.order_id = o.id JO` | |
| 21 | 96-5 | avg_order_value_city | FAIL | sql_error | `SELECT      c.city,     CAST(SUM(o.quantity * p.price) AS REAL) / COUNT(o.id) AS avg_order_value FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      order_items oi ON o.id = oi.order_id JOIN      p` | |
| 22 | 38-0 | busiest_month | FAIL | sql_error | `SELECT LEFT(order_date, 7) AS month, COUNT(*) AS n_orders FROM orders WHERE order_date LIKE '2023-%' GROUP BY LEFT(order_date, 7) ORDER BY n_orders ASC, order_date ASC LIMIT 1` | |
| 23 | 5-5 | never_ordered | FAIL | sql_error | `SELECT name FROM products EXCEPT SELECT T2.product_name FROM (SELECT product_name FROM order_items AS T1 JOIN products AS T2 ON T1.product_id = T2.id) AS T3` | |
| 24 | 68-4 | busiest_month | FAIL | wrong_result | `SELECT strftime('%Y-%m', o.order_date) AS month, COUNT(*) AS n_orders FROM orders o JOIN customers c ON o.customer_id = c.id WHERE strftime('%Y', o.order_date) = '2023' GROUP BY strftime('%Y-%m', o.order_date) ORDER BY n` | |
| 25 | 77-0 | big_spenders | FAIL | sql_error | `SELECT c.name, SUM(o.quantity * p.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oi ON o.id = oi.order_id JOIN products p ON oi.product_id = p.id WHERE o.status = 'paid' GRO` | |
| 26 | 26-5 | avg_order_value_city | FAIL | wrong_result | `SELECT c.city, CAST(SUM(oiv.quantity * p.price) AS REAL) / COUNT(o.id) AS avg_order_value FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oiv ON o.id = oiv.order_id JOIN products p ON oiv.product_` | |
| 27 | 8-4 | busiest_month | FAIL | wrong_result | `SELECT strftime('%Y-%m', o.order_date) AS month, COUNT(*) AS n_orders FROM orders o JOIN customers c ON o.customer_id = c.id WHERE c.signup_year = 2023 GROUP BY strftime('%Y-%m', o.order_date) ORDER BY n_orders ASC, strf` | |
| 28 | 16-4 | avg_order_value_city | FAIL | wrong_result | `SELECT      c.city,      CAST(SUM(oiv.quantity * p.price) AS REAL) / COUNT(o.id) AS avg_order_value FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      order_items oiv ON o.id = oiv.order_id JOIN  ` | |
| 29 | 67-3 | big_spenders | FAIL | sql_error | `SELECT c.name, SUM(o.quantity * p.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oi ON o.id = oi.order_id JOIN products p ON oi.product_id = p.id WHERE o.status = 'paid' GRO` | |
| 30 | 56-3 | avg_order_value_city | FAIL | sql_error | `SELECT      c.city,     CAST(SUM(oiv.value) AS REAL) / COUNT(DISTINCT o.id) AS avg_order_value FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      order_items oiv ON o.id = oiv.order_id WHERE      ` | |
