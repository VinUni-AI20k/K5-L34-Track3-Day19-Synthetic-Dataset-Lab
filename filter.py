"""Chấm lại toàn bộ rollout bằng verifier v2, lọc, dedupe, xuất dataset và số liệu.
Không cần model: chỉ đọc file rollout thô. Ai cũng chạy lại được và ra đúng các con số này.

Chạy: python filter.py --rollouts data/rollouts.jsonl --outdir data
Ra: kept.jsonl, rejected.jsonl, pairs.jsonl, stats.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from sqlenv import make_task, render_prompt, verify, verify_v1
from sqlenv.db import build_db, gen_data


def norm_sql(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip().rstrip(";").strip().lower()


def v1_replay(task, completion):
    """v1 trên DB mới cho mỗi lượt. Thêm giới hạn 10^8 lệnh VM chỉ để script không treo
    (v1 gốc không có); nếu chạm giới hạn thì v1 tính là lỗi SQL."""
    conn = build_db(gen_data(task.db_seed))
    n = [0]

    def ph():
        n[0] += 1
        return 1 if n[0] > 100_000 else 0

    conn.set_progress_handler(ph, 1000)
    try:
        return verify_v1(task, completion, conn)
    finally:
        conn.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--rollouts", default="data/rollouts.jsonl")
    ap.add_argument("--outdir", default="data")
    ap.add_argument("--prefix", default="")
    args = ap.parse_args()

    rows = [json.loads(l) for l in Path(args.rollouts).read_text(encoding="utf-8").splitlines() if l.strip()]
    rows.sort(key=lambda r: (r["task_seed"], r["rollout"]))
    tasks = {}
    kept, rejected = [], []
    seen = {}                                   # (task_seed, sql chuẩn hoá) -> id mẫu đã giữ
    per_task = defaultdict(list)                # task_seed -> [passed...]
    by_tpl = defaultdict(lambda: Counter())
    fail_codes = Counter()
    v1_vs_v2 = Counter()
    v1_only_codes = Counter()
    first_pass, first_fail = {}, {}

    for r in rows:
        s = r["task_seed"]
        if s not in tasks:
            tasks[s] = make_task(s)
        task = tasks[s]
        if render_prompt(task) != r["prompt"]:  # task đổi so với lúc sinh thì không được chấm
            sys.exit(f"rollout {s}-{r['rollout']}: prompt khác task hiện tại, dừng.")
        v = verify(task, r["completion"])
        v1 = v1_replay(task, r["completion"])
        v1_vs_v2[f"v1_{'PASS' if v1.passed else 'FAIL'}__v2_{'PASS' if v.passed else 'FAIL'}"] += 1
        if v1.passed and not v.passed:
            v1_only_codes[v.code] += 1

        rid = f"{s}-{r['rollout']}"
        base = {"id": rid, "task_seed": s, "rollout": r["rollout"], "template": task.template,
                "difficulty": task.difficulty, "question": task.question,
                "messages": [{"role": "system", "content": r["system"]},
                             {"role": "user", "content": r["prompt"]},
                             {"role": "assistant", "content": r["completion"]}],
                "sql": v.sql, "verdict": v.to_dict(), "model": r["model"],
                "rollout_seed": r["rollout_seed"]}
        per_task[s].append(v.passed)
        by_tpl[task.template]["rollouts"] += 1
        if v.passed:
            by_tpl[task.template]["pass"] += 1
            key = (s, norm_sql(v.sql))
            if key in seen:
                rejected.append({**base, "stage": "dedupe", "code": "duplicate",
                                 "reason": f"same normalized SQL as kept sample {seen[key]}"})
                continue
            seen[key] = rid
            kept.append(base)
            first_pass.setdefault(s, base)
        else:
            fail_codes[v.code] += 1
            rejected.append({**base, "stage": "verifier", "code": v.code, "reason": v.reason})
            first_fail.setdefault(s, base)

    pairs = [{"task_seed": s, "template": first_pass[s]["template"],
              "prompt": first_pass[s]["messages"][:2],
              "chosen": first_pass[s]["messages"][2]["content"],
              "rejected": first_fail[s]["messages"][2]["content"],
              "rejected_code": first_fail[s]["verdict"]["code"]}
             for s in sorted(per_task) if s in first_pass and s in first_fail]

    n_roll = len(rows)
    n_pass = sum(sum(v) for v in per_task.values())
    stats = {
        "rollouts_file": args.rollouts,
        "tasks": len(per_task),
        "rollouts": n_roll,
        "rollouts_per_task": dict(Counter(len(v) for v in per_task.values())),
        "verifier_pass": n_pass,
        "verifier_fail": n_roll - n_pass,
        "pass_rate": round(n_pass / n_roll, 4) if n_roll else None,
        "kept_after_dedupe": len(kept),
        "removed_duplicates": n_pass - len(kept),
        "fail_codes": dict(fail_codes.most_common()),
        "tasks_with_any_pass": sum(1 for v in per_task.values() if any(v)),
        "tasks_mixed_pass_fail": sum(1 for v in per_task.values() if any(v) and not all(v)),
        "tasks_all_pass": sum(1 for v in per_task.values() if all(v)),
        "tasks_all_fail": sum(1 for v in per_task.values() if not any(v)),
        "dpo_pairs": len(pairs),
        "by_template": {t: {"rollouts": c["rollouts"], "pass": c["pass"],
                            "pass_rate": round(c["pass"] / c["rollouts"], 3)}
                        for t, c in sorted(by_tpl.items())},
        "v1_vs_v2": dict(sorted(v1_vs_v2.items())),
        "v1_pass_but_v2_fail_codes": dict(v1_only_codes.most_common()),
        "generation_tokens": sum(r.get("eval_count") or 0 for r in rows),
        "truncated_outputs": sum(1 for r in rows if r.get("done_reason") == "length"),
    }

    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    p = args.prefix
    for name, data in ((f"{p}kept.jsonl", kept), (f"{p}rejected.jsonl", rejected), (f"{p}pairs.jsonl", pairs)):
        (out / name).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in data), encoding="utf-8")
    (out / f"{p}stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{stats['tasks']} task, {n_roll} lượt -> PASS {n_pass} ({stats['pass_rate']:.1%}), "
          f"giữ {len(kept)} sau dedupe (bỏ {stats['removed_duplicates']} trùng), loại {n_roll - n_pass}")
    print(f"task: >=1 PASS {stats['tasks_with_any_pass']}, có cả PASS lẫn FAIL {stats['tasks_mixed_pass_fail']}, "
          f"toàn PASS {stats['tasks_all_pass']}, toàn FAIL {stats['tasks_all_fail']}; cặp DPO {len(pairs)}")
    print("lý do loại:", stats["fail_codes"])
    print("v1 vs v2:", stats["v1_vs_v2"], " v1 PASS nhưng v2 FAIL vì:", stats["v1_pass_but_v2_fail_codes"])
    for t, c in stats["by_template"].items():
        print(f"  {t:22} {c['pass']:>3}/{c['rollouts']:<3} {c['pass_rate']:.0%}")
    print(f"-> {out}/{p}kept.jsonl, {p}rejected.jsonl, {p}pairs.jsonl, {p}stats.json")


if __name__ == "__main__":
    main()
