"""Bộ kiểm tra (verifier) cho mẫu phương trình bậc hai a*x^2 + b*x + c = 0."""

import math

# Tăng phiên bản mỗi khi đổi quy tắc chấm; khi đó phải chấm lại toàn bộ dữ liệu gốc.
VERIFIER_VERSION = "v1"

SAMPLE_KEYS = {"a", "b", "c", "answer"}
ANSWER_KEYS = {"status", "x1", "x2"}
COEF_MIN = -100
COEF_MAX = 100


def _is_int(value):
    """Trả về True nếu value là số nguyên thật sự (không tính bool)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _check_keys(obj, expected, prefix):
    """Trả về chuỗi lỗi nếu thiếu/thừa trường, None nếu đủ và đúng."""
    keys = set(obj.keys())
    missing = expected - keys
    extra = keys - expected
    if missing:
        return f"{prefix}missing_keys: {sorted(missing)}"
    if extra:
        return f"{prefix}extra_keys: {sorted(extra, key=str)}"
    return None


def validate_schema(sample):
    """Kiểm tra cấu trúc mẫu và kiểu hệ số. Trả về {"valid": bool, "reason": str}."""
    if not isinstance(sample, dict):
        return {"valid": False, "reason": f"not_a_dict: {type(sample).__name__}"}

    problem = _check_keys(sample, SAMPLE_KEYS, "")
    if problem:
        return {"valid": False, "reason": problem}

    answer = sample["answer"]
    if not isinstance(answer, dict):
        return {"valid": False, "reason": f"answer_not_a_dict: {type(answer).__name__}"}

    problem = _check_keys(answer, ANSWER_KEYS, "answer_")
    if problem:
        return {"valid": False, "reason": problem}

    for name in ("a", "b", "c"):
        value = sample[name]
        if not _is_int(value):
            return {
                "valid": False,
                "reason": f"coefficient_not_int: {name}={value!r} ({type(value).__name__})",
            }

    return {"valid": True, "reason": "ok"}


def validate_coefficients(a, b, c):
    """Kiểm tra hệ số nguyên trong [-100, 100] và a != 0. Trả về {"valid": bool, "reason": str}."""
    for name, value in (("a", a), ("b", b), ("c", c)):
        if not _is_int(value):
            return {
                "valid": False,
                "reason": f"coefficient_not_int: {name}={value!r} ({type(value).__name__})",
            }
        if not COEF_MIN <= value <= COEF_MAX:
            return {"valid": False, "reason": f"out_of_range: {name}={value}"}

    if a == 0:
        return {"valid": False, "reason": "a_is_zero"}

    return {"valid": True, "reason": "ok"}


def solve_reference(a, b, c):
    """Tự giải phương trình để có đáp án tham chiếu (không dùng nhãn LLM).

    Đầu vào là hệ số đã qua validate_coefficients.
    Trả về {"status": str, "x1": float hoặc None, "x2": float hoặc None}.
    """
    # Delta tính bằng số nguyên nên phân loại chính xác, không lệch do làm tròn.
    delta = b * b - 4 * a * c

    if delta > 0:
        sqrt_delta = math.sqrt(delta)
        root_1 = (-b - sqrt_delta) / (2 * a)
        root_2 = (-b + sqrt_delta) / (2 * a)
        # Khi a âm, công thức cho thứ tự ngược nên luôn sắp xếp tăng dần.
        x1, x2 = sorted((root_1, root_2))
        return {"status": "hai_nghiem", "x1": x1, "x2": x2}

    if delta == 0:
        root = -b / (2 * a)
        return {"status": "nghiem_kep", "x1": root, "x2": root}

    return {"status": "vo_nghiem", "x1": None, "x2": None}


def _to_finite_float(value):
    """Đổi nghiệm sang float hữu hạn; trả về None nếu không phải số hợp lệ.

    Loại bool, chuỗi, None, NaN, vô cực và số nguyên quá lớn không đổi được sang float.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    if not math.isfinite(number):
        return None
    return number


def validate_answer(answer, reference, tolerance=1e-6):
    """So nhãn LLM với đáp án tham chiếu từ solve_reference.

    Trả về {"valid": bool, "reason": str}, reason là mã ổn định theo contract:
    ok, wrong_status, invalid_roots, wrong_roots.
    """
    # Bước 1: loại nghiệm phải khớp loại do code tính (status lạ cũng là sai).
    if answer["status"] != reference["status"]:
        return {"valid": False, "reason": "wrong_status"}

    status = reference["status"]

    # Bước 2: vô nghiệm thì cả hai nghiệm phải là null.
    if status == "vo_nghiem":
        if answer["x1"] is None and answer["x2"] is None:
            return {"valid": True, "reason": "ok"}
        return {"valid": False, "reason": "invalid_roots"}

    # Bước 3: các loại còn lại cần hai nghiệm là số hữu hạn.
    x1 = _to_finite_float(answer["x1"])
    x2 = _to_finite_float(answer["x2"])
    if x1 is None or x2 is None:
        return {"valid": False, "reason": "invalid_roots"}

    # Bước 4: đúng thứ tự (hai nghiệm) hoặc bằng nhau (nghiệm kép).
    if status == "hai_nghiem" and not x1 < x2:
        return {"valid": False, "reason": "invalid_roots"}
    if status == "nghiem_kep" and x1 != x2:
        return {"valid": False, "reason": "invalid_roots"}

    # Bước 5: mỗi nghiệm lệch tham chiếu không quá tolerance.
    if abs(x1 - reference["x1"]) > tolerance or abs(x2 - reference["x2"]) > tolerance:
        return {"valid": False, "reason": "wrong_roots"}

    return {"valid": True, "reason": "ok"}


def verify(sample):
    """Kiểm tra trọn vẹn một mẫu theo contract.

    Trả về {"passed": bool, "reason": str, "solution_type": str hoặc None}.
    solution_type do code tính, None khi hệ số chưa hợp lệ.
    Không bắt exception: lỗi lập trình bất ngờ phải lộ ra để bộ chạy ghi ERROR.
    """
    # Bước 1: cấu trúc mẫu và kiểu hệ số.
    if not validate_schema(sample)["valid"]:
        return {"passed": False, "reason": "invalid_schema", "solution_type": None}

    a, b, c = sample["a"], sample["b"], sample["c"]

    # Bước 2: phạm vi hệ số và a != 0.
    if not validate_coefficients(a, b, c)["valid"]:
        return {"passed": False, "reason": "invalid_coefficients", "solution_type": None}

    # Bước 3: đáp án tham chiếu do code tự tính.
    reference = solve_reference(a, b, c)
    solution_type = reference["status"]

    # Bước 4: so nhãn LLM với đáp án tham chiếu.
    result = validate_answer(sample["answer"], reference)
    return {
        "passed": result["valid"],
        "reason": result["reason"],
        "solution_type": solution_type,
    }
