"""Test tự động cho filter_data.py. Chạy trong thư mục solution: python -m pytest -v"""

import copy
import json

import pytest

import filter_data
from filter_data import (
    JsonParseError,
    check_record,
    filter_file,
    main,
    parse_json_line,
    parse_question_coefficients,
)


def parse_error_code(line):
    """Gọi parse_json_line, kỳ vọng JsonParseError và trả về mã lỗi."""
    with pytest.raises(JsonParseError) as error_info:
        parse_json_line(line)
    return error_info.value.code


# ---------------------------------------------------------------------------
# Nhóm 6: parse_json_line
# ---------------------------------------------------------------------------


def test_parse_valid_line():
    """JSON đúng (kể cả có khoảng trắng, xuống dòng ở hai đầu) được đọc thành dict."""
    line = '  {"a":1,"b":-3,"c":2,"answer":{"status":"vo_nghiem","x1":null,"x2":null}}\r\n'
    assert parse_json_line(line) == {
        "a": 1, "b": -3, "c": 2,
        "answer": {"status": "vo_nghiem", "x1": None, "x2": None},
    }


def test_parse_non_object_is_returned():
    """JSON hợp lệ nhưng không phải object vẫn trả về; verify sẽ loại bằng invalid_schema."""
    assert parse_json_line("[1, 2]") == [1, 2]
    assert parse_json_line('"hai_nghiem"') == "hai_nghiem"


def test_parse_empty_line():
    """Dòng rỗng hoặc chỉ có khoảng trắng phải báo empty_line, không bỏ qua âm thầm."""
    for line in ("", "   ", "\n", "\t\r\n"):
        assert parse_error_code(line) == "empty_line", repr(line)


def test_parse_invalid_json():
    """JSON hỏng, bọc Markdown, có chữ thừa hoặc không phải chuỗi đều là invalid_json."""
    bad_lines = [
        '{"a":1,',
        '```json\n{"a":1}\n```',
        '{"a":1} xong',
        'Đây là đáp án: {"a":1}',
        "{'a': 1}",
        None,
        123,
    ]
    for line in bad_lines:
        assert parse_error_code(line) == "invalid_json", repr(line)


def test_parse_duplicate_key():
    """Khóa trùng ở ngoài hoặc trong answer đều bị từ chối, không lấy giá trị sau cùng."""
    assert parse_error_code('{"a":1,"a":2}') == "duplicate_key"
    assert parse_error_code('{"answer":{"x1":1,"x1":2}}') == "duplicate_key"


def test_parse_non_standard_constant():
    """NaN, Infinity, -Infinity không phải JSON chuẩn nên bị từ chối."""
    for constant in ("NaN", "Infinity", "-Infinity"):
        line = f'{{"x1": {constant}}}'
        assert parse_error_code(line) == "non_standard_constant", constant


def test_parse_error_is_value_error():
    """JsonParseError là lỗi dữ liệu (ValueError), để bộ lọc tách riêng khỏi lỗi chương trình."""
    assert issubclass(JsonParseError, ValueError)


# ---------------------------------------------------------------------------
# Nhóm 7: check_record
# ---------------------------------------------------------------------------

GOOD_RESPONSE = '{"a":1,"b":-3,"c":2,"answer":{"status":"hai_nghiem","x1":1,"x2":2}}'


GOOD_QUESTION = "Giải phương trình bậc hai trên tập số thực: x^2 - 3x + 2 = 0"


def make_raw(response=GOOD_RESPONSE, attempt_id="run-001-0001", question=GOOD_QUESTION, reason=None):
    """Tạo bản ghi raw theo mục 4 của DATA-CONTRACT (có question như run.py của Danh)."""
    return {"run_id": "run-001", "attempt_id": attempt_id, "model": "demo",
            "target_type": None, "question": question, "response": response, "reason": reason}


def test_check_record_raw_pass():
    """Bản ghi raw có response đúng: PASS, giữ trường gốc, sample đọc lại từ response."""
    result = check_record(make_raw(), "raw.jsonl", 1)
    assert result["check_status"] == "PASS"
    assert result["reason"] == "ok"
    assert result["solution_type"] == "hai_nghiem"
    assert result["verifier_version"] == "v1"
    assert result["attempt_id"] == "run-001-0001"
    assert result["run_id"] == "run-001" and result["response"] == GOOD_RESPONSE
    assert result["sample"]["a"] == 1
    assert (result["source_file"], result["source_line"]) == ("raw.jsonl", 1)


def test_check_record_raw_fail_label():
    """Nhãn LLM sai: FAIL với mã của verify, solution_type là loại thật."""
    response = '{"a":1,"b":-3,"c":2,"answer":{"status":"nghiem_kep","x1":1,"x2":1}}'
    result = check_record(make_raw(response), "raw.jsonl", 2)
    assert (result["check_status"], result["reason"], result["solution_type"]) == (
        "FAIL", "wrong_status", "hai_nghiem")


def test_check_record_raw_unparseable_response():
    """Response không phải JSON chuẩn: FAIL invalid_json, sample null, detail là mã chi tiết."""
    result = check_record(make_raw('```json\n{"a":1}\n```'), "raw.jsonl", 3)
    assert (result["check_status"], result["reason"], result["detail"]) == (
        "FAIL", "invalid_json", "invalid_json")
    assert result["sample"] is None
    dup = check_record(make_raw('{"a":1,"a":2}'), "raw.jsonl", 4)
    assert (dup["reason"], dup["detail"]) == ("duplicate_key", "duplicate_key")
    nan = check_record(make_raw('{"x1": NaN}'), "raw.jsonl", 4)
    assert (nan["reason"], nan["detail"]) == ("invalid_json", "non_standard_constant")


def test_check_record_no_response_is_error():
    """response null (gọi model thất bại) là ERROR no_response; lý do gốc giữ trong detail."""
    record = make_raw(None, reason="model_error:HTTP 429: Rate limit exceeded")
    result = check_record(record, "raw.jsonl", 5)
    assert (result["check_status"], result["reason"]) == ("ERROR", "no_response")
    assert result["detail"] == "model_error:HTTP 429: Rate limit exceeded"


def test_check_record_plain_sample_uses_line_id():
    """Bản ghi chỉ là mẫu toán (không có response): ID = tên file + số dòng."""
    sample = json.loads(GOOD_RESPONSE)
    result = check_record(sample, "data.jsonl", 7)
    assert result["attempt_id"] == "data.jsonl:7"
    assert result["check_status"] == "PASS"
    missing_id = check_record(make_raw(attempt_id=None), "raw.jsonl", 9)
    assert missing_id["attempt_id"] == "raw.jsonl:9"


def test_check_record_does_not_modify_input():
    """check_record không sửa bản ghi gốc."""
    record = make_raw()
    original = copy.deepcopy(record)
    check_record(record, "raw.jsonl", 1)
    assert record == original


def test_check_record_verifier_crash_is_error(monkeypatch):
    """verify gặp lỗi bất ngờ: ghi ERROR verifier_error kèm loại lỗi, không gộp vào FAIL."""

    def broken_verify(sample):
        """Hàm giả cố tình gây lỗi để mô phỏng bug trong verifier."""
        raise RuntimeError("bug gia lap")

    monkeypatch.setattr(filter_data, "verify", broken_verify)
    result = check_record(make_raw(), "raw.jsonl", 1)
    assert (result["check_status"], result["reason"]) == ("ERROR", "verifier_error")
    assert result["detail"] == "RuntimeError: bug gia lap"


def test_question_coefficients_parsed():
    """Đọc được hệ số từ câu hỏi theo định dạng của run.py, kể cả hệ số 1, -1 và 0."""
    prefix = "Giải phương trình bậc hai trên tập số thực: "
    assert parse_question_coefficients(prefix + "-10x^2 - 50x - 60 = 0") == (-10, -50, -60)
    assert parse_question_coefficients(prefix + "x^2 - 3x + 2 = 0") == (1, -3, 2)
    assert parse_question_coefficients(prefix + "-x^2 + x = 0") == (-1, 1, 0)
    assert parse_question_coefficients(prefix + "5x^2 - 7 = 0") == (5, 0, -7)


def test_question_coefficients_unrecognized():
    """Câu hỏi không phải phương trình bậc hai dạng chuẩn thì trả về None."""
    for question in (None, "khong co phuong trinh", "q: 2x + 1 = 0", "q: x^3 + 1 = 0",
                     "q: x^2 + x^2 = 0", "q: 0x^2 + 1 = 0"):
        assert parse_question_coefficients(question) is None, question


def test_check_record_wrong_equation_coefficients():
    """Model tự đổi hệ số so với câu hỏi: FAIL wrong_equation_coefficients dù tự giải đúng."""
    changed = '{"a":1,"b":-5,"c":6,"answer":{"status":"hai_nghiem","x1":2,"x2":3}}'
    result = check_record(make_raw(changed), "raw.jsonl", 1)
    assert (result["check_status"], result["reason"]) == ("FAIL", "wrong_equation_coefficients")
    assert result["detail"] == "expected [1, -3, 2], got [1, -5, 6]"
    assert result["solution_type"] == "hai_nghiem"


def test_check_record_without_question_skips_equation_check():
    """question null (model tự sinh đề) thì không đối chiếu hệ số."""
    changed = '{"a":1,"b":-5,"c":6,"answer":{"status":"hai_nghiem","x1":2,"x2":3}}'
    assert check_record(make_raw(changed, question=None), "raw.jsonl", 1)["check_status"] == "PASS"


def test_check_record_unreadable_question_is_error():
    """Có question nhưng không đọc được phương trình: ERROR, không tự cho PASS."""
    result = check_record(make_raw(question="Giải giúp tôi phương trình trên"), "raw.jsonl", 1)
    assert (result["check_status"], result["reason"]) == ("ERROR", "question_parse_error")


# ---------------------------------------------------------------------------
# Nhóm 8: filter_file
# ---------------------------------------------------------------------------


def read_jsonl(path):
    """Đọc file JSONL kết quả thành danh sách dict."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write_mixed_input(path):
    """Tạo file JSONL thử gồm PASS, FAIL nhãn, FAIL JSON, ERROR, dòng rỗng và mẫu thuần."""
    lines = [
        json.dumps(make_raw(attempt_id="a1")),
        json.dumps(make_raw('{"a":0,"b":1,"c":1,"answer":{"status":"vo_nghiem","x1":null,"x2":null}}',
                            attempt_id="a2")),
        json.dumps(make_raw("khong phai json", attempt_id="a3")),
        json.dumps(make_raw(None, attempt_id="a4")),
        "",
        GOOD_RESPONSE,
        "day khong phai json",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_filter_file_splits_and_counts(tmp_path):
    """Mỗi dòng rơi vào đúng một file; số đếm khớp total = pass + fail + error."""
    input_path = tmp_path / "raw.jsonl"
    write_mixed_input(input_path)
    summary = filter_file(input_path, tmp_path / "out")

    assert (summary["total"], summary["pass"], summary["fail"], summary["error"]) == (7, 2, 4, 1)
    valid = read_jsonl(tmp_path / "out" / "valid.jsonl")
    invalid = read_jsonl(tmp_path / "out" / "invalid.jsonl")
    errors = read_jsonl(tmp_path / "out" / "errors.jsonl")
    assert [r["attempt_id"] for r in valid] == ["a1", "raw.jsonl:6"]
    assert [r["reason"] for r in invalid] == [
        "invalid_coefficients", "invalid_json", "invalid_json", "invalid_json"]
    assert [r["source_line"] for r in invalid] == [2, 3, 5, 7]
    assert invalid[-1]["raw_line"] == "day khong phai json"
    assert [r["reason"] for r in errors] == ["no_response"]

    saved = json.loads((tmp_path / "out" / "filter-summary.json").read_text(encoding="utf-8"))
    assert saved["total"] == 7 and saved["verifier_version"] == "v1"


def test_filter_file_keeps_input_unchanged(tmp_path):
    """Bộ lọc không ghi đè hay sửa file đầu vào."""
    input_path = tmp_path / "raw.jsonl"
    write_mixed_input(input_path)
    before = input_path.read_bytes()
    filter_file(input_path, tmp_path / "out")
    assert input_path.read_bytes() == before


def test_filter_file_json_array(tmp_path):
    """File dạng mảng JSON cũng đọc được; vị trí là thứ tự phần tử."""
    input_path = tmp_path / "raw.json"
    input_path.write_text(json.dumps([make_raw(attempt_id="b1"), make_raw(None, attempt_id="b2")]),
                          encoding="utf-8")
    summary = filter_file(input_path, tmp_path / "out")
    assert (summary["total"], summary["pass"], summary["error"]) == (2, 1, 1)
    assert read_jsonl(tmp_path / "out" / "errors.jsonl")[0]["source_line"] == 2


def test_filter_file_refuses_overwrite(tmp_path):
    """Đã có kết quả cũ thì từ chối ghi đè, trừ khi overwrite=True."""
    input_path = tmp_path / "raw.jsonl"
    write_mixed_input(input_path)
    filter_file(input_path, tmp_path / "out")
    with pytest.raises(FileExistsError):
        filter_file(input_path, tmp_path / "out")
    assert filter_file(input_path, tmp_path / "out", overwrite=True)["total"] == 7


def test_filter_file_refuses_output_equal_input(tmp_path):
    """Nếu file kết quả trùng file đầu vào thì dừng, không ghi đè dữ liệu gốc."""
    input_path = tmp_path / "valid.jsonl"
    write_mixed_input(input_path)
    with pytest.raises(ValueError):
        filter_file(input_path, tmp_path, overwrite=True)


# ---------------------------------------------------------------------------
# Nhóm 9: main
# ---------------------------------------------------------------------------


def test_main_success(tmp_path, capsys):
    """Chạy thành công: mã thoát 0 và in số đếm."""
    input_path = tmp_path / "raw.jsonl"
    write_mixed_input(input_path)
    assert main([str(input_path), str(tmp_path / "out")]) == 0
    assert "total=7 pass=2 fail=4 error=1" in capsys.readouterr().out


def test_main_missing_input(tmp_path, capsys):
    """Không có file đầu vào: mã thoát 2 và báo lỗi rõ."""
    assert main([str(tmp_path / "khong_co.jsonl"), str(tmp_path / "out")]) == 2
    assert "khong tim thay" in capsys.readouterr().err


def test_main_existing_results(tmp_path, capsys):
    """Chạy lại khi đã có kết quả: mã thoát 1; thêm --overwrite thì chạy được."""
    input_path = tmp_path / "raw.jsonl"
    write_mixed_input(input_path)
    args = [str(input_path), str(tmp_path / "out")]
    assert main(args) == 0
    assert main(args) == 1
    assert "--overwrite" in capsys.readouterr().err
    assert main([*args, "--overwrite"]) == 0
