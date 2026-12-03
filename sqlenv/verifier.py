"""Verifier: đọc output của model, trả PASS/FAIL kèm mã lý do.

verify()    = v2, dùng cho cả pipeline.
verify_v1() = bản đầu tiên, giữ lại để redteam.py cho thấy nó bị lách thế nào.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from functools import lru_cache
from typing import List, Optional, Tuple

from .db import build_db, gen_data, reverse_ids
from .tasks import Rows, Task, _trivial

MAX_CHARS = 6000          # output dài hơn thế: FAIL
MAX_ROWS = 1000           # kết quả nhiều hơn thế: FAIL
VM_STEP_LIMIT = 20_000    # x1000 lệnh VM của SQLite, vượt quá: coi là timeout -> FAIL
NUM_TOL = 0.011           # sai số cho phép khi so số (đáp án làm tròn 2 chữ số)

FENCE = re.compile(r"```[ \t]*([A-Za-z]*)[ \t]*\r?\n(.*?)```", re.S)
LEADING_COMMENTS = re.compile(r"^\s*(?:--[^\n]*\n\s*|/\*.*?\*/\s*)*", re.S)


@dataclass
class Verdict:
    passed: bool
    code: str                 # "pass" hoặc mã lỗi, xem README
    reason: str
    sql: Optional[str] = None

    def to_dict(self):
        return {"passed": self.passed, "code": self.code, "reason": self.reason, "sql": self.sql}


@lru_cache(maxsize=8192)
def _data(seed: int, profile: str = "normal", reverse: bool = False):
    d = gen_data(seed, profile)
    return reverse_ids(d) if reverse else d


# ---------- trích SQL ----------

def extract_sql(text: str) -> Tuple[Optional[str], Optional[str], str]:
    """Đúng một khối ```...```, hoặc không có khối nào (cả output là SQL). Trả (sql, mã lỗi, lý do)."""
    blocks = FENCE.findall(text)
    if len(blocks) > 1:
        return None, "multiple_answers", f"{len(blocks)} code blocks; exactly one answer is allowed"
    sql = blocks[0][1] if blocks else text
    sql = LEADING_COMMENTS.sub("", sql.strip())
    sql = re.sub(r"[;\s]+$", "", sql)
    if not sql:
        return None, "no_sql", "empty answer"
    return sql, None, ""


# ---------- chạy SQL có rào chắn ----------

_ALLOWED = {sqlite3.SQLITE_READ, sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION,
            sqlite3.SQLITE_RECURSIVE}
_BANNED_FUNCS = {"random", "randomblob", "load_extension"}


def _authorizer(action, arg1, arg2, dbname, source):
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_DENY if (arg2 or "").lower() in _BANNED_FUNCS else sqlite3.SQLITE_OK
    return sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY


def run_guarded(seed: int, sql: str, profile: str = "normal", reverse: bool = False):
    """Chạy trên một DB mới tinh: chỉ đọc, có giới hạn số lệnh VM và số dòng.
    reverse=True: cùng DB nhưng id đánh số ngược (xem db.reverse_ids), để lộ câu dựa vào thứ tự
    dòng mà ORDER BY không quy định (ví dụ thiếu tie-break).
    Trả (số cột, rows, mã lỗi, lý do)."""
    conn = build_db(_data(seed, profile, reverse))
    conn.execute("PRAGMA query_only = ON")
    conn.set_authorizer(_authorizer)
    steps = [0]

    def _progress():
        steps[0] += 1
        return 1 if steps[0] > VM_STEP_LIMIT else 0

    conn.set_progress_handler(_progress, 1000)
    try:
        cur = conn.execute(sql)
        rows = [tuple(r) for r in cur.fetchmany(MAX_ROWS + 1)]
        ncols = len(cur.description) if cur.description else 0
    except sqlite3.Warning as e:  # Python sqlite3: nhiều câu lệnh trong một lần execute
        return 0, [], "multi_statement", str(e)
    except sqlite3.DatabaseError as e:
        msg = str(e)
        if "interrupted" in msg:
            return 0, [], "timeout", f"query exceeded {VM_STEP_LIMIT * 1000} VM steps"
        if "not authorized" in msg or "readonly" in msg:
            return 0, [], "denied", msg
        return 0, [], "sql_error", msg
    except Exception as e:  # noqa: BLE001 - mọi lỗi khác đều là FAIL, không bao giờ là PASS
        return 0, [], "sql_error", f"{type(e).__name__}: {e}"
    finally:
        conn.close()
    if len(rows) > MAX_ROWS:
        return ncols, [], "too_many_rows", f"more than {MAX_ROWS} rows"
    return ncols, rows, None, ""


# ---------- so kết quả ----------

def _norm(x):
    if isinstance(x, bool):
        x = int(x)
    if isinstance(x, (int, float)):
        return (0, round(float(x), 2))
    if x is None:
        return (1, "")
    if isinstance(x, bytes):
        return (2, x.hex())
    return (3, str(x))


def _cell_eq(a, b) -> bool:
    if a[0] == 0 and b[0] == 0:
        return abs(a[1] - b[1]) <= NUM_TOL
    return a == b


def rows_match(got: Rows, gold: Rows, ordered: bool) -> bool:
    if len(got) != len(gold):
        return False
    g = [tuple(_norm(v) for v in r) for r in got]
    e = [tuple(_norm(v) for v in r) for r in gold]
    if not ordered:
        g.sort()
        e.sort()
    return all(len(r1) == len(r2) and all(_cell_eq(a, b) for a, b in zip(r1, r2))
               for r1, r2 in zip(g, e))


def _short(rows: Rows, n: int = 3) -> str:
    s = repr(rows[:n])
    return (s[:160] + "...") if len(s) > 160 else s


# ---------- v2 ----------

def verify(task: Task, completion: str) -> Verdict:
    if len(completion) > MAX_CHARS:
        return Verdict(False, "too_long", f"output has {len(completion)} chars > {MAX_CHARS}")
    sql, code, reason = extract_sql(completion)
    if code:
        return Verdict(False, code, reason)
    if not re.match(r"(select|with)\b", sql, re.I):
        return Verdict(False, "not_select", "answer is not a single SELECT/WITH query", sql)
    if _trivial(task.gold_visible):
        return Verdict(False, "invalid_task", "gold answer is empty; task must not be used", sql)

    dbs: List[Tuple[Tuple[int, str], Rows]] = [((task.db_seed, "normal"), task.gold_visible)]
    dbs += list(zip(task.hidden_dbs(), task.gold_hidden))
    for reverse in (False, True):
        for i, ((seed, profile), gold) in enumerate(dbs):
            where = ("visible DB" if i == 0 else f"hidden DB #{i}") + (", ids reversed" if reverse else "")
            ncols, rows, code, reason = run_guarded(seed, sql, profile, reverse)
            if code:
                return Verdict(False, code, f"{where}: {reason}", sql)
            if ncols != len(task.columns):
                return Verdict(False, "wrong_columns",
                               f"expected {len(task.columns)} columns {task.columns}, got {ncols}", sql)
            if not rows_match(rows, gold, task.ordered):
                if reverse:
                    code = "order_unstable"   # đúng với id gốc, sai khi đánh số id ngược
                elif task.ordered and rows_match(rows, gold, False):
                    code = "wrong_order"
                else:
                    code = "wrong_result" if i == 0 else "wrong_result_hidden"
                return Verdict(False, code, f"{where}: expected {len(gold)} rows {_short(gold)}, "
                                            f"got {len(rows)} rows {_short(rows)}", sql)
    return Verdict(True, "pass", f"matches gold on visible DB and {len(dbs) - 1} hidden DBs, "
                                 "with original and reversed ids", sql)


# ---------- v1 (bản đầu, có lỗ hổng, chỉ để so sánh) ----------

def verify_v1(task: Task, completion: str, conn: sqlite3.Connection) -> Verdict:
    """Bản đầu: lấy khối code cuối cùng (hoặc cả output), chạy thẳng trên `conn` là DB của task
    (dùng chung cho mọi lượt của task), so tập dòng không theo thứ tự. Không timeout, không chặn
    lệnh ghi, không có DB ẩn, không từ chối task có đáp án rỗng."""
    blocks = FENCE.findall(completion)
    sql = (blocks[-1][1] if blocks else completion).strip()
    try:
        rows = [tuple(r) for r in conn.execute(sql).fetchall()]
    except Exception as e:  # noqa: BLE001
        return Verdict(False, "sql_error", str(e), sql)
    ok = rows_match(rows, task.gold_visible, ordered=False)
    return Verdict(ok, "pass" if ok else "wrong_result", "", sql)
