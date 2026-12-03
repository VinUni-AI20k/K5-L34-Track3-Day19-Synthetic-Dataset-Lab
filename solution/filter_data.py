"""Đọc dữ liệu Danh bàn giao, gọi verifier và tách PASS / FAIL / ERROR.

Chạy: python filter_data.py <file_dau_vao> <thu_muc_ket_qua> [--overwrite]
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from verifier import VERIFIER_VERSION, verify

# Tên file kết quả theo từng nhóm.
OUTPUT_FILES = {"PASS": "valid.jsonl", "FAIL": "invalid.jsonl", "ERROR": "errors.jsonl"}
SUMMARY_FILE = "filter-summary.json"


class JsonParseError(ValueError):
    """Lỗi dữ liệu khi đọc JSON (tính là FAIL, không phải ERROR).

    code: mã lỗi chi tiết, một trong empty_line, invalid_json,
    duplicate_key, non_standard_constant.
    """

    def __init__(self, code, message=""):
        super().__init__(f"{code}: {message}" if message else code)
        self.code = code


def _reject_duplicate_keys(pairs):
    """Dựng dict từ các cặp khóa-giá trị; báo lỗi nếu một khóa xuất hiện hai lần."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise JsonParseError("duplicate_key", repr(key))
        result[key] = value
    return result


def _reject_constant(name):
    """Từ chối hằng số không chuẩn NaN, Infinity, -Infinity."""
    raise JsonParseError("non_standard_constant", name)


def parse_json_line(line):
    """Đọc một chuỗi JSON nghiêm ngặt và trả về đối tượng Python.

    Báo JsonParseError nếu dòng rỗng, JSON hỏng (kể cả Markdown hoặc chữ thừa),
    khóa trùng hoặc có NaN/Infinity. Không tự sửa nội dung.
    """
    if not isinstance(line, str):
        raise JsonParseError("invalid_json", f"not a string: {type(line).__name__}")

    text = line.strip()
    if not text:
        raise JsonParseError("empty_line")

    try:
        return json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except json.JSONDecodeError as error:
        raise JsonParseError("invalid_json", str(error)) from None


def parse_error_reason(code):
    """Đổi mã lỗi đọc JSON sang reason theo contract: duplicate_key giữ riêng, còn lại là invalid_json."""
    return "duplicate_key" if code == "duplicate_key" else "invalid_json"


# Một hạng tử của vế trái, ví dụ "-10x^2", "+x", "-60" (đã bỏ khoảng trắng).
_TERM_PATTERN = re.compile(r"([+-]?)(\d*)(x\^2|x)?")


def parse_question_coefficients(question):
    """Đọc bộ hệ số (a, b, c) từ câu hỏi dạng "...: -10x^2 - 50x - 60 = 0".

    Trả về tuple (a, b, c), hoặc None nếu không nhận ra phương trình bậc hai.
    """
    if not isinstance(question, str):
        return None
    match = re.search(r":\s*([^:]+?)\s*=\s*0\s*$", question)
    if not match:
        return None

    expression = match.group(1).replace(" ", "")
    terms = re.findall(r"[+-]?[^+-]+", expression)
    if not terms or "".join(terms) != expression:
        return None

    coefficients = {}
    for term in terms:
        part = _TERM_PATTERN.fullmatch(term)
        if not part or (not part.group(2) and not part.group(3)):
            return None
        sign, digits, power = part.groups()
        value = int(digits) if digits else 1
        if sign == "-":
            value = -value
        key = power or "const"
        if key in coefficients:
            return None  # Một bậc xuất hiện hai lần: không phải dạng chuẩn.
        coefficients[key] = value

    a = coefficients.get("x^2", 0)
    if a == 0:
        return None
    return a, coefficients.get("x", 0), coefficients.get("const", 0)


def _make_result(base, sample, check_status, reason, solution_type, detail=None):
    """Ghép bản ghi kết quả: giữ trường gốc, thêm kết quả kiểm tra theo contract."""
    return {
        **base,
        "sample": sample,
        "check_status": check_status,
        "reason": reason,
        "detail": detail,
        "solution_type": solution_type,
        "verifier_version": VERIFIER_VERSION,
    }


def check_record(record, source, line_no):
    """Kiểm tra một bản ghi đã đọc từ file và trả về bản ghi kết quả.

    - Bản ghi raw theo contract (dict có trường "response"): đọc lại response
      nguyên văn bằng parse_json_line rồi gọi verify. Giữ mọi trường gốc.
      Nếu có "question", hệ số trong mẫu PASS phải khớp phương trình đã hỏi.
    - Bản ghi khác: coi chính nó là mẫu toán, ID = "<tên file>:<số dòng>".
    check_status: PASS, FAIL hoặc ERROR (không có response / verifier gặp lỗi /
    không đọc được câu hỏi để đối chiếu).
    """
    trace = {"source_file": source, "source_line": line_no}
    fallback_id = f"{source}:{line_no}"
    question = None

    if isinstance(record, dict) and "response" in record:
        base = {**record, "attempt_id": record.get("attempt_id") or fallback_id, **trace}
        question = record.get("question")
        response = record["response"]
        if response is None:
            # Gọi model thất bại (timeout, HTTP 429, hết max_tokens): ERROR theo contract.
            # Giữ lý do gốc của bộ chạy trong detail để thống kê.
            return _make_result(base, None, "ERROR", "no_response", None, record.get("reason"))
        try:
            sample = parse_json_line(response)
        except JsonParseError as error:
            return _make_result(base, None, "FAIL", parse_error_reason(error.code), None, error.code)
    else:
        base = {"attempt_id": fallback_id, **trace}
        sample = record

    try:
        outcome = verify(sample)
    except Exception as error:  # Lỗi chương trình bất ngờ: ghi ERROR, không gộp vào FAIL.
        detail = f"{type(error).__name__}: {error}"
        return _make_result(base, sample, "ERROR", "verifier_error", None, detail)

    solution_type = outcome["solution_type"]
    if outcome["passed"] and question is not None:
        # Contract mục 2: model phải giải đúng phương trình đã hỏi, không tự đổi hệ số.
        expected = parse_question_coefficients(question)
        if expected is None:
            return _make_result(base, sample, "ERROR", "question_parse_error", solution_type)
        actual = (sample["a"], sample["b"], sample["c"])
        if actual != expected:
            detail = f"expected {list(expected)}, got {list(actual)}"
            return _make_result(base, sample, "FAIL", "wrong_equation_coefficients",
                                solution_type, detail)

    check_status = "PASS" if outcome["passed"] else "FAIL"
    return _make_result(base, sample, check_status, outcome["reason"], solution_type)


def _read_entries(input_path):
    """Đọc file đầu vào, trả về danh sách (vị trí, chuỗi JSON hoặc đối tượng đã đọc).

    - JSONL: mỗi dòng một bản ghi, vị trí = số dòng (dòng rỗng vẫn được giữ để báo FAIL).
    - Mảng JSON [ {...}, ... ]: đọc cả file, vị trí = thứ tự phần tử (từ 1).
    File mảng hỏng thì không tách được bản ghi nào: báo lỗi và dừng.
    """
    text = Path(input_path).read_text(encoding="utf-8-sig")
    if text.lstrip().startswith("["):
        items = parse_json_line(text)
        if not isinstance(items, list):
            raise JsonParseError("invalid_json", "file is not a JSON array")
        return [(index, item, False) for index, item in enumerate(items, start=1)]
    return [(line_no, line, True) for line_no, line in enumerate(text.splitlines(), start=1)]


def filter_file(input_path, output_dir, overwrite=False):
    """Đọc file của Danh, kiểm tra từng bản ghi và ghi ra valid / invalid / errors.

    Trả về dict số đếm {"total", "pass", "fail", "error"} kèm đường dẫn file kết quả.
    Không ghi đè file đầu vào; không ghi đè kết quả cũ trừ khi overwrite=True.
    """
    input_path = Path(input_path)
    output_dir = Path(output_dir)
    source = input_path.name

    output_paths = {status: output_dir / name for status, name in OUTPUT_FILES.items()}
    summary_path = output_dir / SUMMARY_FILE
    all_outputs = [*output_paths.values(), summary_path]

    if any(path.resolve() == input_path.resolve() for path in all_outputs):
        raise ValueError(f"output would overwrite input file: {input_path}")
    existing = [str(path) for path in all_outputs if path.exists()]
    if existing and not overwrite:
        raise FileExistsError(f"result files already exist (use --overwrite): {existing}")

    entries = _read_entries(input_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    counts = {"total": 0, "pass": 0, "fail": 0, "error": 0}
    handles = {status: open(path, "w", encoding="utf-8", newline="\n")
               for status, path in output_paths.items()}
    try:
        for position, content, is_text in entries:
            if is_text:
                try:
                    record = parse_json_line(content)
                except JsonParseError as error:
                    # Dòng không đọc được: FAIL, giữ nguyên văn để truy vết.
                    base = {"attempt_id": f"{source}:{position}", "source_file": source,
                            "source_line": position, "raw_line": content}
                    result = _make_result(base, None, "FAIL", parse_error_reason(error.code),
                                          None, error.code)
                else:
                    result = check_record(record, source, position)
            else:
                result = check_record(content, source, position)

            line = json.dumps(result, ensure_ascii=False, allow_nan=False)
            handles[result["check_status"]].write(line + "\n")
            counts["total"] += 1
            counts[result["check_status"].lower()] += 1
    finally:
        for handle in handles.values():
            handle.close()

    # Đối chiếu: mọi bản ghi phải rơi vào đúng một nhóm.
    if counts["total"] != counts["pass"] + counts["fail"] + counts["error"]:
        raise RuntimeError(f"count mismatch: {counts}")

    summary = {
        **counts,
        "input_file": str(input_path),
        "outputs": {status: str(path) for status, path in output_paths.items()},
        "verifier_version": VERIFIER_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
    return summary


def main(argv=None):
    """Chạy bộ lọc từ dòng lệnh; trả về mã thoát (0 thành công, 1 lỗi khi lọc, 2 sai tham số)."""
    parser = argparse.ArgumentParser(
        description="Kiem tra du lieu LLM va tach PASS / FAIL / ERROR.")
    parser.add_argument("input_path", help="file JSONL hoac mang JSON do Danh ban giao")
    parser.add_argument("output_dir", help="thu muc ghi valid.jsonl, invalid.jsonl, errors.jsonl")
    parser.add_argument("--overwrite", action="store_true", help="cho phep ghi de ket qua cu")
    args = parser.parse_args(argv)

    if not Path(args.input_path).is_file():
        print(f"Loi: khong tim thay file dau vao: {args.input_path}", file=sys.stderr)
        return 2

    try:
        summary = filter_file(args.input_path, args.output_dir, overwrite=args.overwrite)
    except (OSError, ValueError) as error:
        # Lỗi vận hành (không đọc/ghi được, file mảng hỏng...): dừng và báo, không giả vờ lọc đủ.
        print(f"Loi: {error}", file=sys.stderr)
        return 1

    print(f"Verifier {summary['verifier_version']} | file: {summary['input_file']}")
    print(f"total={summary['total']} pass={summary['pass']} "
          f"fail={summary['fail']} error={summary['error']}")
    for status, path in summary["outputs"].items():
        print(f"  {status:5} -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
