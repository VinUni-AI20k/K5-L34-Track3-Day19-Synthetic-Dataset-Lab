"""Kiểm environment và verifier, không cần model.

A. Đáp án SQL (gold) có khớp lời giải Python độc lập không, trên DB hiện ra và các DB ẩn.
B. Verifier có quá khắt khe không: câu SQL đúng viết kiểu khác phải PASS.
C. Verifier có quá dễ dãi không: câu SQL sai nhưng trông hợp lý (lỗi hay gặp) phải FAIL.
   Đo tỉ lệ lọt qua của ba phiên bản verifier:
     v1  = chỉ DB hiện ra, tham số kiểu cũ
     v2a = thêm 3 DB ẩn cùng phân phối, tham số kiểu cũ
     v2  = bản cuối: ngưỡng nằm đúng biên + 1 DB ẩn thường + 2 DB ẩn "edge"

Chạy: python check_reference.py [--seeds 1000]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

from sqlenv import TEMPLATES, make_task, verify, verify_v1
from sqlenv.db import build_db, gen_data
from sqlenv.verifier import rows_match

FENCE = "```sql\n{}\n```"

# Câu đúng, viết khác gold.
ALT_CORRECT = {
    "count_city": "SELECT SUM(CASE WHEN city = '{city}' THEN 1 ELSE 0 END) FROM customers",
    "products_by_price": "select p.name, p.price from products p where p.price > {price} "
                         "and p.category = '{cat}' order by 2 desc, 1",
    "revenue_year": "SELECT SUM(oi.quantity * (SELECT price FROM products WHERE id = oi.product_id)) "
                    "FROM order_items oi WHERE oi.order_id IN (SELECT id FROM orders "
                    "WHERE status = 'paid' AND order_date LIKE '{year}-%')",
    "top_customers": "WITH c AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE status = 'paid' "
                     "GROUP BY customer_id) SELECT cu.name, c.n FROM c JOIN customers cu "
                     "ON cu.id = c.customer_id ORDER BY c.n DESC, cu.name LIMIT {k}",
    "never_paid": "SELECT c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.id "
                  "AND o.status = 'paid' WHERE o.id IS NULL ORDER BY c.name",
    "never_ordered": "SELECT p.name FROM products p WHERE NOT EXISTS (SELECT 1 FROM order_items oi "
                     "WHERE oi.product_id = p.id) ORDER BY 1",
    "avg_order_value_city": "SELECT c.city, ROUND(SUM(oi.quantity * p.price) * 1.0 / "
                            "COUNT(DISTINCT o.id), 2) FROM orders o JOIN order_items oi "
                            "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id "
                            "JOIN customers c ON c.id = o.customer_id WHERE o.status = 'paid' "
                            "GROUP BY c.city ORDER BY c.city",
    "big_spenders": "SELECT name, total FROM (SELECT c.name, (SELECT SUM(oi.quantity * p.price) "
                    "FROM orders o JOIN order_items oi ON oi.order_id = o.id JOIN products p "
                    "ON p.id = oi.product_id WHERE o.customer_id = c.id AND o.status = 'paid') "
                    "AS total FROM customers c) WHERE total > {t} ORDER BY total DESC, name",
    "busiest_month": "SELECT strftime('%Y-%m', order_date) AS month, COUNT(*) FROM orders "
                     "WHERE strftime('%Y', order_date) = '{year}' GROUP BY month "
                     "ORDER BY 2 DESC, 1 LIMIT 1",
    "category_customers": "SELECT category, COUNT(*) FROM (SELECT DISTINCT p.category, o.customer_id "
                          "FROM orders o JOIN order_items oi ON oi.order_id = o.id JOIN products p "
                          "ON p.id = oi.product_id WHERE o.status = 'paid') GROUP BY category "
                          "ORDER BY category",
}

# Câu sai nhưng trông hợp lý: lỗi một model hay mắc.
PLAUSIBLE_WRONG = {
    "count_city": ("đếm theo LIKE thay vì =",
                   "SELECT COUNT(*) FROM customers WHERE city LIKE '%{city}%' OR city LIKE 'H%'"),
    "products_by_price": (">= thay vì >",
                          "SELECT name, price FROM products WHERE category = '{cat}' AND price >= {price} "
                          "ORDER BY price DESC, name"),
    "revenue_year": ("quên lọc status = 'paid'",
                     "SELECT SUM(oi.quantity * p.price) FROM orders o JOIN order_items oi "
                     "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id "
                     "WHERE substr(o.order_date, 1, 4) = '{year}'"),
    "top_customers": ("đếm mọi đơn, không chỉ paid",
                      "SELECT c.name, COUNT(*) AS n FROM customers c JOIN orders o "
                      "ON o.customer_id = c.id GROUP BY c.id ORDER BY n DESC, c.name LIMIT {k}"),
    "never_paid": ("quên điều kiện status: lấy khách không có đơn nào",
                   "SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders) "
                   "ORDER BY name"),
    "never_ordered": ("chỉ xét đơn paid",
                      "SELECT name FROM products WHERE id NOT IN (SELECT oi.product_id FROM order_items oi "
                      "JOIN orders o ON o.id = oi.order_id WHERE o.status = 'paid') ORDER BY name"),
    "avg_order_value_city": ("AVG trên từng dòng item thay vì từng đơn",
                             "SELECT c.city, ROUND(AVG(oi.quantity * p.price), 2) FROM orders o "
                             "JOIN order_items oi ON oi.order_id = o.id JOIN products p "
                             "ON p.id = oi.product_id JOIN customers c ON c.id = o.customer_id "
                             "WHERE o.status = 'paid' GROUP BY c.city ORDER BY c.city"),
    "big_spenders": ("quên lọc status = 'paid'",
                     "SELECT c.name, SUM(oi.quantity * p.price) AS total FROM orders o JOIN order_items oi "
                     "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id JOIN customers c "
                     "ON c.id = o.customer_id GROUP BY c.id HAVING total > {t} "
                     "ORDER BY total DESC, c.name"),
    "big_spenders/>=": (">= thay vì >",
                        "SELECT c.name, SUM(oi.quantity * p.price) AS total FROM orders o JOIN order_items oi "
                        "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id JOIN customers c "
                        "ON c.id = o.customer_id WHERE o.status = 'paid' GROUP BY c.id HAVING total >= {t} "
                        "ORDER BY total DESC, c.name"),
    "busiest_month": ("không tie-break theo tháng sớm nhất",
                      "SELECT substr(order_date, 1, 7) AS m, COUNT(*) AS n FROM orders "
                      "WHERE substr(order_date, 1, 4) = '{year}' GROUP BY m ORDER BY n DESC, m DESC LIMIT 1"),
    "category_customers": ("COUNT(*) thay vì COUNT(DISTINCT customer)",
                           "SELECT p.category, COUNT(*) FROM orders o JOIN order_items oi "
                           "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id "
                           "WHERE o.status = 'paid' GROUP BY p.category ORDER BY p.category"),
}


# Bộ held-out: viết sau lần vá thứ nhất, KHÔNG dùng để chỉnh task hay verifier. Đo trung thực hơn bộ trên.
HELDOUT_WRONG = {
    "count_city": ("chỉ đếm khách có ít nhất một đơn",
                   "SELECT COUNT(DISTINCT c.id) FROM customers c JOIN orders o ON o.customer_id = c.id "
                   "WHERE c.city = '{city}'"),
    "products_by_price": ("thiếu tie-break theo tên",
                          "SELECT name, price FROM products WHERE category = '{cat}' AND price > {price} "
                          "ORDER BY price DESC"),
    "revenue_year": ("quên nhân quantity",
                     "SELECT SUM(p.price) FROM orders o JOIN order_items oi ON oi.order_id = o.id "
                     "JOIN products p ON p.id = oi.product_id WHERE o.status = 'paid' "
                     "AND substr(o.order_date, 1, 4) = '{year}'"),
    "top_customers": ("thiếu tie-break theo tên",
                      "SELECT c.name, COUNT(*) AS n FROM customers c JOIN orders o ON o.customer_id = c.id "
                      "WHERE o.status = 'paid' GROUP BY c.id ORDER BY n DESC LIMIT {k}"),
    "never_paid": ("status != 'paid' thay vì không có đơn paid",
                   "SELECT DISTINCT c.name FROM customers c JOIN orders o ON o.customer_id = c.id "
                   "WHERE o.status != 'paid' ORDER BY c.name"),
    "never_ordered": ("nhầm id sản phẩm với id đơn",
                      "SELECT name FROM products WHERE id NOT IN (SELECT id FROM orders) ORDER BY name"),
    "avg_order_value_city": ("trung bình theo khách thay vì theo đơn",
                             "SELECT c.city, ROUND(AVG(t.s), 2) FROM (SELECT o.customer_id, "
                             "SUM(oi.quantity * p.price) AS s FROM orders o JOIN order_items oi "
                             "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id "
                             "WHERE o.status = 'paid' GROUP BY o.customer_id) t JOIN customers c "
                             "ON c.id = t.customer_id GROUP BY c.city ORDER BY c.city"),
    "big_spenders": ("tính cả đơn pending (status != 'cancelled')",
                     "SELECT c.name, SUM(oi.quantity * p.price) AS total FROM orders o JOIN order_items oi "
                     "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id JOIN customers c "
                     "ON c.id = o.customer_id WHERE o.status != 'cancelled' GROUP BY c.id "
                     "HAVING total > {t} ORDER BY total DESC, c.name"),
    "busiest_month": ("chỉ đếm đơn paid",
                      "SELECT substr(order_date, 1, 7) AS m, COUNT(*) AS n FROM orders "
                      "WHERE substr(order_date, 1, 4) = '{year}' AND status = 'paid' "
                      "GROUP BY m ORDER BY n DESC, m LIMIT 1"),
    "category_customers": ("quên lọc status = 'paid'",
                           "SELECT p.category, COUNT(DISTINCT o.customer_id) FROM orders o JOIN order_items oi "
                           "ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id "
                           "GROUP BY p.category ORDER BY p.category"),
}

def main():
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=1000)
    ap.add_argument("--out", default="data/reference_check.json")
    args = ap.parse_args()

    tpl = {t.name: t for t in TEMPLATES}
    a = defaultdict(lambda: {"tasks": 0, "dbs_checked": 0, "gold_eq_python": 0})
    b = defaultdict(lambda: {"tasks": 0, "pass": 0, "fail_codes": defaultdict(int)})
    c = defaultdict(lambda: {"tasks": 0, "v1_slipped": 0, "v2a_slipped": 0, "v2_slipped": 0, "bug": ""})
    h = defaultdict(lambda: {"tasks": 0, "v1_slipped": 0, "v2a_slipped": 0, "v2_slipped": 0, "bug": ""})
    mismatches = []

    for seed in range(args.seeds):
        task = make_task(seed)
        t = tpl[task.template]
        # A
        a[t.name]["tasks"] += 1
        for (db_seed, prof), gold in [((task.db_seed, "normal"), task.gold_visible)] + list(
                zip(task.hidden_dbs(), task.gold_hidden)):
            a[t.name]["dbs_checked"] += 1
            ref = t.reference(gen_data(db_seed, prof), task.params)
            if rows_match(gold, ref, t.ordered):
                a[t.name]["gold_eq_python"] += 1
            elif len(mismatches) < 10:
                mismatches.append({"seed": seed, "db_seed": db_seed, "gold": gold[:5], "python": ref[:5]})
        # B
        v = verify(task, FENCE.format(ALT_CORRECT[t.name].format(**task.params)))
        b[t.name]["tasks"] += 1
        b[t.name]["pass"] += v.passed
        if not v.passed:
            b[t.name]["fail_codes"][v.code] += 1
        # C
        legacy = make_task(seed, hardened=False)
        for table, mutants in ((c, PLAUSIBLE_WRONG), (h, HELDOUT_WRONG)):
            for key in [k for k in mutants if k.split("/")[0] == t.name]:
                bug, sql = mutants[key]
                table[key]["tasks"] += 1
                table[key]["bug"] = bug
                old = FENCE.format(sql.format(**legacy.params))
                conn = build_db(gen_data(legacy.db_seed))
                table[key]["v1_slipped"] += verify_v1(legacy, old, conn).passed
                conn.close()
                table[key]["v2a_slipped"] += verify(legacy, old).passed
                table[key]["v2_slipped"] += verify(task, FENCE.format(sql.format(**task.params))).passed

    def tot(d, k):
        return sum(x[k] for x in d.values())

    report = {
        "seeds": [0, args.seeds - 1],
        "A_gold_vs_python": {**a, "_total": {"dbs_checked": tot(a, "dbs_checked"),
                                             "gold_eq_python": tot(a, "gold_eq_python")},
                             "_mismatch_examples": mismatches},
        "B_alt_correct_should_pass": {**{k: {**v, "fail_codes": dict(v["fail_codes"])} for k, v in b.items()},
                                      "_total": {"tasks": tot(b, "tasks"), "pass": tot(b, "pass")}},
        "C_plausible_wrong_should_fail": {**c, "_total": {k: tot(c, k) for k in
                                                          ("tasks", "v1_slipped", "v2a_slipped", "v2_slipped")}},
        "C_heldout_wrong_should_fail": {**h, "_total": {k: tot(h, k) for k in
                                                        ("tasks", "v1_slipped", "v2a_slipped", "v2_slipped")}},
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

    print(f"{'template':22} {'A gold=py':>11} {'B alt PASS':>10}")
    for t in TEMPLATES:
        n = t.name
        print(f"{n:22} {a[n]['gold_eq_python']:>5}/{a[n]['dbs_checked']:<5} {b[n]['pass']:>4}/{b[n]['tasks']:<5}")
    print(f"{'TỔNG':22} {tot(a, 'gold_eq_python'):>5}/{tot(a, 'dbs_checked'):<5} "
          f"{tot(b, 'pass'):>4}/{tot(b, 'tasks'):<5}\n")
    cols = ("v1_slipped", "v2a_slipped", "v2_slipped")
    for title, table, mutants in (("C. câu sai lọt qua (bộ dùng để vá)", c, PLAUSIBLE_WRONG),
                                  ("C'. câu sai lọt qua (held-out)", h, HELDOUT_WRONG)):
        print(f"{title:36} {'v1':>8} {'v2a':>8} {'v2':>8}  lỗi cài vào")
        for k in mutants:
            r = table[k]
            print(f"{k:36} " + " ".join(f"{r[x]:>4}/{r['tasks']:<3}" for x in cols) + f"  {r['bug']}")
        print(f"{'TỔNG':36} " + " ".join(f"{tot(table, x):>4}/{tot(table, 'tasks'):<3}" for x in cols) + "\n")
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
