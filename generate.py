"""Sinh rollout: mỗi task chạy k lượt qua Ollama (model local), lưu output thô.
Chấm và lọc nằm ở filter.py (chấm lại từ output thô, nên không cần model để tính lại số liệu).

Chạy:
  python generate.py --seeds 1000-1019 --k 4 --out data/pilot_rollouts.jsonl   # chạy thử
  python generate.py --seeds 0-99 --k 4 --out data/rollouts.jsonl             # chạy chính
Chạy lại cùng lệnh sẽ bỏ qua các lượt đã có trong file (resume).
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from sqlenv import SQLEnv
from sqlenv.verifier import verify

OLLAMA = "http://localhost:11434"


def parse_seeds(s: str):
    out = []
    for part in s.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def post(path: str, payload: dict, timeout: int = 300) -> dict:
    req = urllib.request.Request(OLLAMA + path, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get(path: str) -> dict:
    with urllib.request.urlopen(OLLAMA + path, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="0-99")
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--num-predict", type=int, default=512)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", default="data/rollouts.jsonl")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["task_seed"], r["rollout"]))

    info = next((m for m in get("/api/tags")["models"] if m["name"] == args.model), None)
    if info is None:
        sys.exit(f"model {args.model} chưa có trong Ollama (ollama pull {args.model})")
    options = {"temperature": args.temperature, "top_p": args.top_p,
               "num_predict": args.num_predict, "num_ctx": 4096}
    meta = {"model": args.model, "digest": info["digest"], "details": info.get("details"),
            "ollama_version": get("/api/version").get("version"), "options": options,
            "seeds": args.seeds, "k": args.k, "workers": args.workers,
            "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    jobs = []
    for seed in parse_seeds(args.seeds):
        obs = SQLEnv().reset(seed)
        for j in range(args.k):
            if (seed, j) not in done:
                jobs.append((seed, j, obs))
    print(f"{len(jobs)} lượt cần sinh ({len(done)} đã có) -> {out}")

    lock = threading.Lock()
    stats = {"n": 0, "pass": 0, "t0": time.time()}

    def one(seed, j, obs):
        rseed = seed * 100 + j
        t = time.time()
        resp = post("/api/chat", {
            "model": args.model, "stream": False, "options": {**options, "seed": rseed},
            "messages": [{"role": "system", "content": obs["system"]},
                         {"role": "user", "content": obs["prompt"]}]})
        rec = {"task_seed": seed, "rollout": j, "rollout_seed": rseed, "template": obs["template"],
               "model": args.model, "options": {**options, "seed": rseed},
               "system": obs["system"], "prompt": obs["prompt"],
               "completion": resp["message"]["content"], "done_reason": resp.get("done_reason"),
               "eval_count": resp.get("eval_count"), "latency_s": round(time.time() - t, 2)}
        return rec

    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(one, *jb) for jb in jobs]
        for f in as_completed(futs):
            rec = f.result()
            env = SQLEnv()
            env.reset(rec["task_seed"])
            passed = verify(env.task, rec["completion"]).passed  # chỉ để xem tiến độ
            with lock:
                with out.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                stats["n"] += 1
                stats["pass"] += passed
                if stats["n"] % 20 == 0 or stats["n"] == len(jobs):
                    el = time.time() - stats["t0"]
                    print(f"  {stats['n']}/{len(jobs)}  pass {stats['pass']}/{stats['n']}  "
                          f"{el:.0f}s ({el / stats['n']:.1f}s/lượt)", flush=True)


if __name__ == "__main__":
    main()
