"""Sinh một DB SQLite nhỏ (cửa hàng) từ seed. Cùng seed -> cùng dữ liệu."""
from __future__ import annotations

import random
import sqlite3
from typing import Dict, List, Tuple

SCHEMA = """CREATE TABLE customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,          -- unique
  city TEXT NOT NULL,
  signup_year INTEGER NOT NULL
);
CREATE TABLE products (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,          -- unique
  category TEXT NOT NULL,
  price INTEGER NOT NULL       -- USD, integer
);
CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  order_date TEXT NOT NULL,    -- 'YYYY-MM-DD'
  status TEXT NOT NULL         -- 'paid' | 'pending' | 'cancelled'
);
CREATE TABLE order_items (
  order_id INTEGER NOT NULL REFERENCES orders(id),
  product_id INTEGER NOT NULL REFERENCES products(id),
  quantity INTEGER NOT NULL
);"""

CITIES = ["Hanoi", "Da Nang", "Hue", "Can Tho", "Hai Phong"]
FIRST = ["An", "Binh", "Chi", "Dung", "Giang", "Ha", "Hung", "Khanh", "Lan", "Minh",
         "Nam", "Ngoc", "Phuong", "Quang", "Son", "Thao", "Trang", "Tuan", "Vy", "Yen"]
LAST = ["Nguyen", "Tran", "Le", "Pham", "Hoang", "Vu", "Dang", "Bui", "Do", "Ngo"]
CATALOG = {
    "books": ["Atlas", "Cookbook", "Novel", "Dictionary", "Comic", "Poetry"],
    "electronics": ["Headphones", "Charger", "Mouse", "Keyboard", "Speaker", "Webcam"],
    "toys": ["Puzzle", "Robot Kit", "Yo-yo", "Board Game", "Kite", "Blocks"],
    "sports": ["Football", "Yoga Mat", "Racket", "Water Bottle", "Jump Rope", "Gloves"],
}
CATEGORIES = sorted(CATALOG)
STATUSES = ["paid"] * 6 + ["pending"] * 2 + ["cancelled"] * 2
YEARS = [2023, 2024]

# "edge": DB ẩn dùng để bắt lỗi biên. Ít đơn, nhiều đơn không paid, dồn vào ít tháng (dễ hoà),
# nhiều khách/sản phẩm chỉ dính tới đơn pending/cancelled, giá trùng nhau.
PROFILES = {
    "normal": dict(statuses=STATUSES, n_orders=(30, 45), months=12, active=0.8, sellable=0.8,
                   prices=None),
    # prices: giá lấy từ vài mức cố định để có giá trùng nhau -> tie-break theo tên có tác dụng.
    "edge": dict(statuses=["paid"] * 3 + ["pending"] * 3 + ["cancelled"] * 4, n_orders=(12, 20),
                 months=3, active=0.7, sellable=0.7, prices=[10, 50, 100, 150, 200]),
    # "sparse": như normal nhưng mọi khách ở cùng 1 thành phố -> 4 thành phố còn lại 0 khách
    # (bắt câu SUM trả NULL thay vì 0).
    "sparse": dict(statuses=STATUSES, n_orders=(30, 45), months=12, active=0.8, sellable=0.8,
                   prices=None, n_cities=1),
}

Data = Dict[str, List[Tuple]]


def gen_data(seed: int, profile: str = "normal") -> Data:
    cfg = PROFILES[profile]
    rng = random.Random(f"db-{seed}" if profile == "normal" else f"db-{profile}-{seed}")
    n_cust = rng.randint(10, 14)
    names = rng.sample([f"{f} {l}" for f in FIRST for l in LAST], n_cust)
    cities = rng.sample(CITIES, cfg["n_cities"]) if cfg.get("n_cities") else CITIES
    customers = [(i + 1, names[i], rng.choice(cities), rng.randint(2019, 2024))
                 for i in range(n_cust)]

    pool = [(n, c) for c in CATEGORIES for n in CATALOG[c]]
    picked = rng.sample(pool, rng.randint(12, 16))
    products = [(i + 1, n, c, rng.choice(cfg["prices"]) if cfg["prices"] else rng.randint(5, 200))
                for i, (n, c) in enumerate(picked)]

    # Một số khách không mua gì, một số sản phẩm không ai mua: để các câu "never" có đáp án.
    active = rng.sample([c[0] for c in customers], max(1, int(n_cust * cfg["active"])))
    sellable = rng.sample([p[0] for p in products], max(1, int(len(products) * cfg["sellable"])))

    orders, items = [], []
    for oid in range(1, rng.randint(*cfg["n_orders"]) + 1):
        y = rng.choice(YEARS)
        date = f"{y}-{rng.randint(1, cfg['months']):02d}-{rng.randint(1, 28):02d}"
        orders.append((oid, rng.choice(active), date, rng.choice(cfg["statuses"])))
        for pid in rng.sample(sellable, rng.randint(1, min(3, len(sellable)))):
            items.append((oid, pid, rng.randint(1, 5)))
    return {"customers": customers, "products": products, "orders": orders, "order_items": items}



def reverse_ids(data: Data) -> Data:
    """Cùng dữ liệu, nhưng đánh số lại mọi id theo chiều ngược (1..n -> n..1) và đảo thứ tự chèn.
    Đề không bao giờ hỏi về id, nên câu SQL đúng cho cùng kết quả; câu dựa vào thứ tự dòng
    (thiếu tie-break, LIMIT không ORDER BY) sẽ đổi kết quả."""
    nc, np_, no = len(data["customers"]), len(data["products"]), len(data["orders"])
    return {
        "customers": sorted((nc + 1 - c[0],) + tuple(c[1:]) for c in data["customers"]),
        "products": sorted((np_ + 1 - p[0],) + tuple(p[1:]) for p in data["products"]),
        "orders": sorted((no + 1 - o[0], nc + 1 - o[1], o[2], o[3]) for o in data["orders"]),
        "order_items": [(no + 1 - o, np_ + 1 - p, q) for o, p, q in reversed(data["order_items"])],
    }

def build_db(data: Data) -> sqlite3.Connection:
    """DB trong bộ nhớ, mới hoàn toàn mỗi lần gọi (không chia sẻ state giữa các lượt chấm)."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    for table, rows in data.items():
        if rows:
            ph = ",".join("?" * len(rows[0]))
            conn.executemany(f"INSERT INTO {table} VALUES ({ph})", rows)
    conn.commit()
    return conn
