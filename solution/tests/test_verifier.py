"""Test tự động cho verifier.py. Chạy trong thư mục solution: python -m pytest -v"""

import copy

import pytest

import verifier
from verifier import solve_reference, validate_answer, validate_coefficients, validate_schema, verify


def make_sample(a=1, b=-3, c=2, status="hai_nghiem", x1=1, x2=2):
    """Tạo mẫu đúng contract; truyền tham số để đổi từng phần khi cần."""
    return {"a": a, "b": b, "c": c, "answer": {"status": status, "x1": x1, "x2": x2}}


# ---------------------------------------------------------------------------
# Nhóm 1: validate_schema
# ---------------------------------------------------------------------------


def test_schema_valid_sample():
    """Mẫu đúng contract phải trả về valid=True, reason="ok"."""
    assert validate_schema(make_sample()) == {"valid": True, "reason": "ok"}


def test_schema_not_a_dict():
    """Đầu vào không phải dict (list, chuỗi, None, số) phải bị loại với not_a_dict."""
    for bad in ([1, 2, 3], "hello", None, 5):
        result = validate_schema(bad)
        assert result["valid"] is False
        assert result["reason"].startswith("not_a_dict")


def test_schema_missing_or_extra_keys():
    """Thiếu hoặc thừa trường ở mẫu ngoài và trong answer phải bị loại, ghi rõ tên trường."""
    thieu_c = make_sample()
    del thieu_c["c"]
    assert validate_schema(thieu_c)["reason"] == "missing_keys: ['c']"

    thua_note = {**make_sample(), "note": "x"}
    assert validate_schema(thua_note)["reason"] == "extra_keys: ['note']"

    answer_thieu_x2 = make_sample()
    del answer_thieu_x2["answer"]["x2"]
    assert validate_schema(answer_thieu_x2)["reason"] == "answer_missing_keys: ['x2']"

    answer_thua = make_sample()
    answer_thua["answer"]["delta"] = 1
    assert validate_schema(answer_thua)["reason"] == "answer_extra_keys: ['delta']"


def test_schema_answer_not_a_dict():
    """Trường answer là chuỗi thay vì object phải bị loại với answer_not_a_dict."""
    sample = {**make_sample(), "answer": "hai_nghiem"}
    assert validate_schema(sample) == {"valid": False, "reason": "answer_not_a_dict: str"}


def test_schema_wrong_coefficient_type():
    """Hệ số là bool, chuỗi, float hoặc None phải bị loại với coefficient_not_int."""
    for name, bad_value in (("a", True), ("b", "-3"), ("c", 2.0), ("a", None)):
        sample = {**make_sample(), name: bad_value}
        result = validate_schema(sample)
        assert result["valid"] is False, (name, bad_value)
        assert result["reason"].startswith(f"coefficient_not_int: {name}="), result


# ---------------------------------------------------------------------------
# Nhóm 2: validate_coefficients
# ---------------------------------------------------------------------------


def test_coef_valid():
    """Hệ số hợp lệ phải trả về ok, kể cả a âm và b, c bằng 0."""
    for coefs in ((1, -3, 2), (-5, 3, 1), (1, 0, 0)):
        assert validate_coefficients(*coefs) == {"valid": True, "reason": "ok"}, coefs


def test_coef_boundary_100():
    """Giá trị biên -100 và 100 vẫn nằm trong phạm vi cho phép."""
    for coefs in ((-100, 100, -100), (100, -100, 100)):
        assert validate_coefficients(*coefs) == {"valid": True, "reason": "ok"}, coefs


def test_coef_a_is_zero():
    """a = 0 không còn là phương trình bậc hai, phải bị loại với a_is_zero."""
    assert validate_coefficients(0, 2, 1) == {"valid": False, "reason": "a_is_zero"}


def test_coef_out_of_range():
    """Hệ số 101 hoặc -101 ở bất kỳ vị trí a, b, c đều bị loại, ghi rõ tên hệ số."""
    for bad_value in (101, -101):
        for index, name in enumerate(("a", "b", "c")):
            coefs = [1, 1, 1]
            coefs[index] = bad_value
            result = validate_coefficients(*coefs)
            assert result == {"valid": False, "reason": f"out_of_range: {name}={bad_value}"}, coefs


def test_coef_wrong_type():
    """Gọi trực tiếp với bool, float hoặc chuỗi phải bị loại với coefficient_not_int."""
    for coefs in ((True, 0, 1), (1, 2.0, 1), (1, 0, "1")):
        result = validate_coefficients(*coefs)
        assert result["valid"] is False, coefs
        assert result["reason"].startswith("coefficient_not_int"), result


# ---------------------------------------------------------------------------
# Nhóm 3: solve_reference
# ---------------------------------------------------------------------------


def test_solve_two_roots():
    """Delta > 0: hai nghiệm phân biệt, sắp tăng dần."""
    assert solve_reference(1, -3, 2) == {"status": "hai_nghiem", "x1": 1.0, "x2": 2.0}


def test_solve_negative_a_sorted():
    """a âm làm công thức ra thứ tự ngược; kết quả vẫn phải x1 < x2."""
    assert solve_reference(-1, 3, -2) == {"status": "hai_nghiem", "x1": 1.0, "x2": 2.0}


def test_solve_double_root():
    """Delta = 0: nghiệm kép, x1 bằng x2."""
    assert solve_reference(1, -2, 1) == {"status": "nghiem_kep", "x1": 1.0, "x2": 1.0}


def test_solve_no_root():
    """Delta < 0: vô nghiệm thực, x1 và x2 đều là None."""
    assert solve_reference(1, 0, 1) == {"status": "vo_nghiem", "x1": None, "x2": None}


def test_solve_irrational_roots():
    """Nghiệm không nguyên (±căn 2 / 2) phải đúng tới sai số rất nhỏ."""
    result = solve_reference(2, 0, -1)
    assert result["status"] == "hai_nghiem"
    assert abs(result["x1"] - (-(2 ** 0.5) / 2)) <= 1e-12
    assert abs(result["x2"] - (2 ** 0.5) / 2) <= 1e-12


def test_solve_roots_satisfy_equation():
    """Thay nghiệm vào a*x^2 + b*x + c phải xấp xỉ 0, đúng loại theo delta và x1 <= x2."""
    cases = [
        (1, -3, 2), (-1, 3, -2), (2, 0, -1), (3, -6, 0), (1, 100, 1),
        (100, 100, -100), (-100, -100, 100), (7, -13, 5), (1, -2, 1), (4, 4, 1),
    ]
    for a, b, c in cases:
        result = solve_reference(a, b, c)
        delta = b * b - 4 * a * c
        expected_status = "hai_nghiem" if delta > 0 else "nghiem_kep" if delta == 0 else "vo_nghiem"
        assert result["status"] == expected_status, (a, b, c)
        assert result["x1"] <= result["x2"], (a, b, c)
        for x in (result["x1"], result["x2"]):
            assert abs(a * x * x + b * x + c) <= 1e-9, (a, b, c, x)


# ---------------------------------------------------------------------------
# Nhóm 4: validate_answer
# ---------------------------------------------------------------------------

REF_TWO = {"status": "hai_nghiem", "x1": 1.0, "x2": 2.0}       # từ (1, -3, 2)
REF_DOUBLE = {"status": "nghiem_kep", "x1": 1.0, "x2": 1.0}    # từ (1, -2, 1)
REF_NONE = {"status": "vo_nghiem", "x1": None, "x2": None}     # từ (1, 0, 1)


def make_answer(status="hai_nghiem", x1=1, x2=2):
    """Tạo phần answer của mẫu; mặc định là nhãn đúng cho (1, -3, 2)."""
    return {"status": status, "x1": x1, "x2": x2}


def reason_of(answer, reference):
    """Trả về mã reason của validate_answer để test viết gọn."""
    return validate_answer(answer, reference)["reason"]


def test_answer_correct():
    """Nhãn đúng cho cả ba loại nghiệm và nghiệm không nguyên đều trả về ok."""
    assert reason_of(make_answer(), REF_TWO) == "ok"
    assert reason_of(make_answer("nghiem_kep", 1, 1.0), REF_DOUBLE) == "ok"
    assert reason_of(make_answer("vo_nghiem", None, None), REF_NONE) == "ok"
    ref_irrational = solve_reference(2, 0, -1)
    assert reason_of(make_answer("hai_nghiem", -0.7071068, 0.7071068), ref_irrational) == "ok"


def test_answer_wrong_status():
    """Sai loại nghiệm, status lạ hoặc status không phải chuỗi đều là wrong_status."""
    assert reason_of(make_answer("nghiem_kep", 1, 1), REF_TWO) == "wrong_status"
    assert reason_of(make_answer("abc"), REF_TWO) == "wrong_status"
    assert reason_of(make_answer(1), REF_TWO) == "wrong_status"
    assert reason_of(make_answer("hai_nghiem", 1, 2), REF_NONE) == "wrong_status"


def test_answer_bad_root_values():
    """Nghiệm là chuỗi, bool, null, NaN, vô cực hoặc số quá lớn đều là invalid_roots."""
    for bad in ("1", True, None, float("nan"), float("inf"), float("-inf"), 10 ** 400):
        assert reason_of(make_answer(x1=bad), REF_TWO) == "invalid_roots", bad
        assert reason_of(make_answer(x2=bad), REF_TWO) == "invalid_roots", bad


def test_answer_wrong_order_or_double():
    """Đảo thứ tự, nghiệm kép không bằng nhau, vô nghiệm mà ghi số đều là invalid_roots."""
    assert reason_of(make_answer(x1=2, x2=1), REF_TWO) == "invalid_roots"
    assert reason_of(make_answer("nghiem_kep", 1, 1.0000001), REF_DOUBLE) == "invalid_roots"
    assert reason_of(make_answer("vo_nghiem", 0, None), REF_NONE) == "invalid_roots"
    assert reason_of(make_answer("vo_nghiem", None, 0), REF_NONE) == "invalid_roots"


def test_answer_wrong_values():
    """Nghiệm đúng kiểu, đúng thứ tự nhưng sai giá trị là wrong_roots."""
    assert reason_of(make_answer(x2=2.5), REF_TWO) == "wrong_roots"
    assert reason_of(make_answer(x1=0, x2=3), REF_TWO) == "wrong_roots"
    assert reason_of(make_answer("nghiem_kep", 2, 2), REF_DOUBLE) == "wrong_roots"


def test_answer_tolerance():
    """Lệch trong ngưỡng 1e-6 vẫn ok, vượt ngưỡng là wrong_roots."""
    assert reason_of(make_answer(x1=1.0000004), REF_TWO) == "ok"
    assert reason_of(make_answer(x2=1.9999996), REF_TWO) == "ok"
    assert reason_of(make_answer(x1=1.00001), REF_TWO) == "wrong_roots"
    assert reason_of(make_answer(x2=2.00001), REF_TWO) == "wrong_roots"


# ---------------------------------------------------------------------------
# Nhóm 5: verify
# ---------------------------------------------------------------------------

ALLOWED_REASONS = {
    "ok", "invalid_schema", "invalid_coefficients", "wrong_status", "invalid_roots", "wrong_roots",
}


def test_verify_contract_examples():
    """Ba mẫu ví dụ trong DATA-CONTRACT phải PASS với solution_type đúng."""
    examples = [
        (make_sample(1, -3, 2, "hai_nghiem", 1, 2), "hai_nghiem"),
        (make_sample(1, -2, 1, "nghiem_kep", 1, 1), "nghiem_kep"),
        (make_sample(1, 0, 1, "vo_nghiem", None, None), "vo_nghiem"),
    ]
    for sample, solution_type in examples:
        assert verify(sample) == {"passed": True, "reason": "ok", "solution_type": solution_type}


def test_verify_output_shape():
    """Kết quả luôn đúng 3 khóa theo contract và reason nằm trong danh sách cho phép."""
    samples = [
        make_sample(), [1, 2], make_sample(a=0), make_sample(status="vo_nghiem"),
        make_sample(x1=2, x2=1), make_sample(x2=3), {**make_sample(), "note": 1},
    ]
    for sample in samples:
        result = verify(sample)
        assert set(result) == {"passed", "reason", "solution_type"}, result
        assert isinstance(result["passed"], bool), result
        assert result["reason"] in ALLOWED_REASONS, result
        assert result["passed"] == (result["reason"] == "ok"), result


def test_verify_fail_reasons():
    """Mỗi loại lỗi ra đúng mã; solution_type None khi hệ số chưa hợp lệ, là loại thật khi nhãn sai."""
    cases = [
        ([1, 2], "invalid_schema", None),
        (make_sample(a=True), "invalid_schema", None),
        ({**make_sample(), "note": 1}, "invalid_schema", None),
        (make_sample(a=0), "invalid_coefficients", None),
        (make_sample(b=200), "invalid_coefficients", None),
        (make_sample(status="nghiem_kep", x1=1, x2=1), "wrong_status", "hai_nghiem"),
        (make_sample(x1=2, x2=1), "invalid_roots", "hai_nghiem"),
        (make_sample(x1="1"), "invalid_roots", "hai_nghiem"),
        (make_sample(x2=3), "wrong_roots", "hai_nghiem"),
        (make_sample(1, 0, 1, "hai_nghiem", 1, 2), "wrong_status", "vo_nghiem"),
    ]
    for sample, reason, solution_type in cases:
        expected = {"passed": False, "reason": reason, "solution_type": solution_type}
        assert verify(sample) == expected, sample


def test_verify_does_not_modify_input():
    """verify chỉ đọc mẫu, không được sửa dữ liệu gốc (kể cả mẫu sai)."""
    for sample in (make_sample(), make_sample(x1=2, x2=1), make_sample(a=0)):
        original = copy.deepcopy(sample)
        verify(sample)
        assert sample == original


def test_verify_does_not_swallow_errors(monkeypatch):
    """Lỗi lập trình bất ngờ phải lộ ra ngoài (để ghi ERROR), không bị đổi thành FAIL."""

    def broken_solver(a, b, c):
        """Hàm giả cố tình gây lỗi để mô phỏng bug trong verifier."""
        raise RuntimeError("bug gia lap")

    monkeypatch.setattr(verifier, "solve_reference", broken_solver)
    with pytest.raises(RuntimeError, match="bug gia lap"):
        verify(make_sample())


def test_verifier_version():
    """Phiên bản verifier là v1; đổi quy tắc chấm thì phải tăng và chấm lại dữ liệu."""
    assert verifier.VERIFIER_VERSION == "v1"
