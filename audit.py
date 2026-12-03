"""Kiểm lại dataset đã giữ bằng những DB verifier chưa từng thấy, và xuất mẫu để chấm tay.

1. Mỗi mẫu trong kept.jsonl chạy lại trên 20 DB mới (10 normal + 10 edge, mỗi DB cả id gốc lẫn
   id đảo). Mẫu nào lệch gold ở bất kỳ DB nào: verifier đã cho PASS sai (ước lượng false PASS).
2. Ghi data/audit_sample.md: 15 mẫu giữ + 15 mẫu loại chọn ngẫu nhiên (seed cố định) để người
   chấm tay, điền cột "Người chấm".

Chạy: python audit.py
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path

from sqlenv import make_task
from sqlenv.db import gen_data
from sqlenv.tasks import run_gold
from sqlenv.verifier import rows_match, run_guarded

N_EXTRA = 20


def extra_dbs(task_seed: int):
    return [(8_000_000 + task_seed * 100 + j, "normal" if j % 2 == 0 else "edge") for j in range(N_EXTRA)]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="data")
    d = Path(ap.parse_args().dir)
    kept = [json.loads(l) for l in (d / "kept.jsonl").read_text(encoding="utf-8").splitlines() if l]
    rejected = [json.loads(l) for l in (d / "rejected.jsonl").read_text(encoding="utf-8").splitlines() if l]

    tasks, flips, by_tpl = {}, [], Counter()
    for k in kept:
        s = k["task_seed"]
        task = tasks.setdefault(s, make_task(s))
        bad = None
        for seed, prof in extra_dbs(s):
            gold = run_gold(task.gold_sql, gen_data(seed, prof))
            for rev in (False, True):
                ncols, rows, code, reason = run_guarded(seed, k["sql"], prof, rev)
                if code or not rows_match(rows, gold, task.ordered):
                    bad = {"db": [seed, prof, "ids reversed" if rev else "ids original"],
                           "code": code, "expected": gold[:3], "got": rows[:3]}
                    break
            if bad:
                break
        by_tpl[task.template] += 1
        if bad:
            flips.append({"id": k["id"], "template": task.template, "sql": k["sql"], **bad})

    report = {"kept_checked": len(kept), "extra_dbs_per_sample": N_EXTRA * 2,
              "failed_on_extra_dbs": len(flips), "examples": flips}
    (d / "audit.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str),
                                       encoding="utf-8")
    print(f"{len(kept)} mẫu giữ, chạy lại trên {N_EXTRA * 2} DB mới mỗi mẫu: "
          f"{len(flips)} mẫu lệch gold (verifier đã PASS sai)")
    for f in flips[:10]:
        print(f"  {f['id']} {f['template']}: {f['sql'][:120]}")

    rng = random.Random(19)
    sample = rng.sample(kept, min(15, len(kept))) + rng.sample(
        [r for r in rejected if r["stage"] == "verifier"], min(15, len(rejected)))
    lines = ["# Mẫu để chấm tay", "",
             "15 mẫu giữ + 15 mẫu bị verifier loại, chọn ngẫu nhiên bằng `random.Random(19)`.",
             "Điền cột **Người chấm** (Đúng/Sai) rồi đếm số ca đồng ý với verifier.", "",
             "| # | id | template | verifier | lý do | SQL | Người chấm |", "|--:|--|--|--|--|--|--|"]
    for i, r in enumerate(sample, 1):
        sql = (r.get("sql") or r["messages"][2]["content"]).replace("|", "\\|").replace("\n", " ")
        verdict = "PASS" if r["verdict"]["passed"] else "FAIL"
        reason = "" if r["verdict"]["passed"] else r["verdict"]["code"]
        lines.append(f"| {i} | {r['id']} | {r['template']} | {verdict} | {reason} | `{sql[:220]}` | |")
    (d / "audit_sample.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"-> {d / 'audit.json'}, {d / 'audit_sample.md'}")


if __name__ == "__main__":
    main()
