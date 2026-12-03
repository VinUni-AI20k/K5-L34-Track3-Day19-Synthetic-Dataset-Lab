# Mẫu để chấm tay

15 mẫu giữ + 15 mẫu bị verifier loại, chọn ngẫu nhiên bằng `random.Random(19)`.
Điền cột **Người chấm** (Đúng/Sai) rồi đếm số ca đồng ý với verifier.

| # | id | template | verifier | lý do | SQL | Người chấm |
|--:|--|--|--|--|--|--|
| 1 | 1013-0 | top_customers | PASS |  | `SELECT c.name, COUNT(*) AS paid_orders FROM customers c JOIN orders o ON c.id = o.customer_id AND o.status = 'paid' GROUP BY c.id ORDER BY paid_orders DESC, c.name ASC LIMIT 2` | |
| 2 | 1000-3 | count_city | PASS |  | `SELECT COUNT(id) AS n_customers  FROM customers  WHERE city = 'Can Tho'` | |
| 3 | 1015-1 | never_ordered | PASS |  | `SELECT name FROM products WHERE id NOT IN (SELECT product_id FROM order_items) ORDER BY name` | |
| 4 | 1010-2 | count_city | PASS |  | `SELECT COUNT(*) AS n_customers FROM customers WHERE city = 'Hue'` | |
| 5 | 1001-1 | products_by_price | PASS |  | `SELECT p.name, p.price FROM products AS p JOIN (SELECT name, price FROM products WHERE category = 'sports' AND price > 104) AS filtered_products ON p.name = filtered_products.name ORDER BY p.price DESC, p.name ASC` | |
| 6 | 1017-1 | big_spenders | PASS |  | `SELECT c.name, SUM(i.quantity * p.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items i ON o.id = i.order_id JOIN products p ON i.product_id = p.id WHERE o.status = 'paid' GROUP ` | |
| 7 | 1003-0 | top_customers | PASS |  | `SELECT c.name, COUNT(o.id) AS paid_orders FROM customers c JOIN orders o ON c.id = o.customer_id AND o.status = 'paid' GROUP BY c.id ORDER BY paid_orders DESC, c.name ASC LIMIT 3` | |
| 8 | 1007-2 | big_spenders | PASS |  | `SELECT c.name, SUM(i.quantity * p.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items i ON o.id = i.order_id JOIN products p ON i.product_id = p.id WHERE o.status = 'paid' GROUP ` | |
| 9 | 1005-2 | never_ordered | PASS |  | `SELECT name FROM products WHERE id NOT IN (SELECT DISTINCT product_id FROM order_items) ORDER BY name ASC` | |
| 10 | 1017-3 | big_spenders | PASS |  | `SELECT c.name, SUM(i.quantity * p.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items i ON o.id = i.order_id JOIN products p ON i.product_id = p.id WHERE o.status = 'paid' GROUP ` | |
| 11 | 1005-0 | never_ordered | PASS |  | `SELECT name FROM products WHERE id NOT IN (SELECT product_id FROM order_items) ORDER BY name ASC` | |
| 12 | 1011-1 | products_by_price | PASS |  | `SELECT p.name, p.price FROM products p WHERE p.category = 'electronics' AND p.price > 82 ORDER BY p.price DESC, p.name ASC` | |
| 13 | 1002-0 | revenue_year | PASS |  | `SELECT SUM(quantity * p.price) AS revenue FROM order_items oi JOIN orders o ON oi.order_id = o.id JOIN products p ON oi.product_id = p.id WHERE o.status = 'paid' AND strftime('%Y', o.order_date) = '2024'` | |
| 14 | 1004-1 | never_paid | PASS |  | `SELECT name FROM customers WHERE id NOT IN (SELECT DISTINCT customer_id FROM orders WHERE status = 'paid') ORDER BY name` | |
| 15 | 1015-3 | never_ordered | PASS |  | `SELECT name FROM products WHERE id NOT IN (SELECT DISTINCT product_id FROM order_items) ORDER BY name` | |
| 16 | 1007-1 | big_spenders | FAIL | sql_error | `SELECT c.name, SUM(order_items.quantity * products.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oi ON o.id = oi.order_id JOIN products p ON oi.product_id = p.id WHERE o.st` | |
| 17 | 1008-3 | busiest_month | FAIL | wrong_result | `SELECT order_date AS month, COUNT(*) AS n_orders  FROM orders  WHERE order_date LIKE '2024-%'  GROUP BY order_date  ORDER BY order_date ASC  LIMIT 1` | |
| 18 | 1008-0 | busiest_month | FAIL | wrong_result | `SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) AS n_orders FROM orders WHERE strftime('%Y', order_date) = '2024' GROUP BY strftime('%Y-%m', order_date) ORDER BY n_orders ASC, strftime('%Y-%m', order_date) ASC LI` | |
| 19 | 1019-3 | category_customers | FAIL | sql_error | `SELECT category, COUNT(DISTINCT customer_id) AS n_customers FROM (   SELECT o.product_id, c.id AS customer_id   FROM orders o   JOIN order_items oi ON o.id = oi.order_id   JOIN products p ON oi.product_id = p.id   JOIN c` | |
| 20 | 1006-0 | avg_order_value_city | FAIL | wrong_result | `SELECT c.city, CAST(SUM(oq.quantity * p.price) AS REAL) / COUNT(oq.order_id) AS avg_order_value FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oq ON o.id = oq.order_id JOIN products p ON oq.produ` | |
| 21 | 1017-2 | big_spenders | FAIL | sql_error | `SELECT      c.name,      SUM(o.quantity * p.price) AS total_spent FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      order_items oi ON o.id = oi.order_id JOIN      products p ON oi.product_id = p.` | |
| 22 | 1018-2 | busiest_month | FAIL | sql_error | `SELECT LEFT(order_date, 7) AS month, COUNT(*) AS n_orders FROM orders WHERE order_date >= '2023-01-01' AND order_date < '2024-01-01' GROUP BY month ORDER BY n_orders ASC, month ASC LIMIT 1` | |
| 23 | 1007-3 | big_spenders | FAIL | sql_error | `SELECT c.name, SUM(o.quantity * p.price) AS total_spent FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oi ON o.id = oi.order_id JOIN products p ON oi.product_id = p.id WHERE o.status = 'paid' GRO` | |
| 24 | 1001-3 | products_by_price | FAIL | sql_error | `SELECT p.name, p.price FROM products p JOIN categories c ON p.category_id = c.id WHERE c.name = 'sports' AND p.price > 104 ORDER BY p.price DESC, p.name ASC` | |
| 25 | 1012-3 | revenue_year | FAIL | wrong_result | `SELECT SUM(OI.quantity * P.price) AS revenue FROM orders O JOIN order_items OI ON O.id = OI.order_id JOIN products P ON OI.product_id = P.id JOIN customers C ON O.customer_id = C.id WHERE O.status = 'paid' AND O.order_da` | |
| 26 | 1016-0 | avg_order_value_city | FAIL | sql_error | `SELECT c.city, CAST(SUM(oiv.value) AS REAL) / COUNT(o.id) AS avg_order_value FROM customers c JOIN orders o ON c.id = o.customer_id JOIN order_items oiv ON o.id = oiv.order_id WHERE o.status = 'paid' GROUP BY c.city HAVI` | |
| 27 | 1006-3 | avg_order_value_city | FAIL | sql_error | `SELECT      c.city,     CAST(SUM(o.value) AS REAL) / COUNT(o.id) AS avg_order_value FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      order_items oi ON o.id = oi.order_id JOIN      products p ON ` | |
| 28 | 1002-3 | revenue_year | FAIL | wrong_result | `SELECT SUM(quantity * price) AS revenue FROM orders JOIN order_items ON orders.id = order_items.order_id JOIN products ON order_items.product_id = products.id WHERE orders.status = 'paid' AND orders.order_date LIKE '%-04` | |
| 29 | 1016-1 | avg_order_value_city | FAIL | wrong_result | `SELECT      c.city,      CAST(SUM(oiv.quantity * p.price) AS REAL) / COUNT(o.id) AS avg_order_value FROM      customers c JOIN      orders o ON c.id = o.customer_id JOIN      order_items oiv ON o.id = oiv.order_id JOIN  ` | |
| 30 | 1018-0 | busiest_month | FAIL | wrong_result | `SELECT '2023-' \|\| SUBSTR(order_date, 6, 7) AS month, COUNT(*) AS n_orders FROM orders WHERE order_date LIKE '2023-%' GROUP BY SUBSTR(order_date, 6, 7) ORDER BY n_orders ASC, order_date ASC LIMIT 1` | |
