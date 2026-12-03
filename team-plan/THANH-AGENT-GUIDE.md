# Hướng dẫn agent đồng hành cùng Thành

Tài liệu bàn giao từ Toản (khuôn kiểm tra) cho agent hỗ trợ Thành. Đọc hết trước khi viết code.

## 1. Vai trò của Thành

Luồng: Danh sinh dữ liệu → Toản kiểm tra, tách PASS / FAIL / ERROR → **Thành bỏ trùng, thống kê, hoàn thiện dataset và README**.

Thành phụ trách trong `solution/`:

| File | Việc |
|---|---|
| `dataset.py` | `build_dataset(records)`: bỏ trùng PASS, tạo accepted / rejected |
| `summarize.py` | Tính thống kê theo công thức contract mục 6 |
| `data/accepted.jsonl` | PASS không trùng: dataset cuối |
| `data/rejected.jsonl` | Bản ghi FAIL kèm lý do |
| `reports/summary.json` | Số liệu tính từ log, không nhập tay |
| `README.md` | Tài liệu bài nộp (mục 6 bên dưới) |

Đọc trước: `team-plan/DATA-CONTRACT.md` (nhất là mục 4, 5, 6), `team-plan/THANH.md`, `solution/reports/verifier-checks.md`.

## 2. Hiện trạng (tại commit `1bd3d93` trên `main`)

Toản đã chạy:

```powershell
cd solution
python filter_data.py data/raw.jsonl data
```

| File đầu vào cho Thành | Số dòng | Nội dung |
|---|---|---|
| `solution/data/valid.jsonl` | 50 | PASS, **chưa bỏ trùng** |
| `solution/data/invalid.jsonl` | 0 | FAIL (hiện rỗng) |
| `solution/data/errors.jsonl` | 41 | ERROR |
| `solution/data/filter-summary.json` | — | `{"total": 91, "pass": 50, "fail": 0, "error": 41, "verifier_version": "v1", ...}` |
| `solution/data/raw.jsonl` | 91 | Log gốc của Danh, **chỉ đọc, không sửa** |

- PASS theo loại nghiệm: `nghiem_kep` 20, `vo_nghiem` 20, `hai_nghiem` 10.
- ERROR: 41 đều là `no_response` (model không trả lời): 24 lần hết `max_tokens`, 17 lần HTTP 429.
- Trong `valid.jsonl` hiện **không có** bộ `(a, b, c)` trùng (Toản đã kiểm tra nhanh). Vẫn phải viết bước bỏ trùng vì lô sinh bổ sung có thể trùng.
- `raw.jsonl` có 3 lần chạy: `run-001` (56 lượt), `run-002` (25), `run-003` (10). PASS chỉ đến từ `run-001` (36) và `run-002` (14).

## 3. Cảnh báo quan trọng

1. **Không dùng cột `check_status` / `reason` trong `raw.jsonl` làm kết quả cuối.** Các bản ghi đó được chấm bằng bộ chấm tạm của Danh (`verifier_version: "v0-fallback"`). Dùng `valid.jsonl`, `invalid.jsonl`, `errors.jsonl` (chấm bằng `v1`). Contract mục 6: số liệu cuối chỉ dùng phiên bản verifier đã chốt.
2. **Không sửa** `raw.jsonl`, `verifier.py`, `filter_data.py`, `run.py`, `model.py`. Phát hiện chấm sai thì báo Toản (verifier) hoặc Danh (sinh dữ liệu).
3. **Không ghi đè** `valid.jsonl` / `invalid.jsonl` / `errors.jsonl`: đó là đầu ra của Toản. Thành ghi file của mình (`accepted.jsonl`, `rejected.jsonl`, `reports/summary.json`).
4. **Không nhập tay số liệu** vào README; số phải tính lại được bằng `summarize.py`.
5. Không ép cân bằng ba loại nghiệm bằng cách sửa nhãn hay xóa mẫu.

## 4. Cấu trúc một bản ghi kết quả

Mỗi dòng trong `valid.jsonl` / `invalid.jsonl` / `errors.jsonl` là một JSON object: giữ mọi trường gốc của raw, cộng thêm kết quả kiểm tra.

```json
{"run_id": "run-001", "attempt_id": "run-001-0002", "timestamp": "2026-12-03T12:03:28+07:00",
 "model": "liquid/lfm-3-1.7b:free", "target_type": "nghiem_kep",
 "question": "Giải phương trình bậc hai trên tập số thực: -12x^2 - 48x - 48 = 0",
 "response": "{\"a\":-12,...}",
 "sample": {"a": -12, "b": -48, "c": -48, "answer": {"status": "nghiem_kep", "x1": -2, "x2": -2}},
 "check_status": "PASS", "reason": "ok", "detail": null, "solution_type": "nghiem_kep",
 "verifier_version": "v1", "source_file": "raw.jsonl", "source_line": 2}
```

| Trường | Ý nghĩa |
|---|---|
| `attempt_id` | ID duy nhất, truy về raw. Thiếu thì dạng `<file>:<dòng>` |
| `sample` | Mẫu toán đã đọc; `null` nếu không đọc được JSON hoặc không có response |
| `check_status` | `PASS` / `FAIL` / `ERROR` |
| `reason` | Mã ổn định, dùng để đếm lỗi (bảng dưới) |
| `detail` | Chi tiết cho người đọc (ví dụ lý do lỗi model gốc); không dùng làm khóa thống kê |
| `solution_type` | Loại nghiệm **do code tính** từ hệ số; dùng để phân nhóm, **không** dùng `target_type` hay `sample.answer.status` |
| `source_file`, `source_line` | Vị trí trong raw |

Mã `reason`:

| Nhóm | Mã |
|---|---|
| PASS | `ok` |
| FAIL | `invalid_json`, `duplicate_key`, `invalid_schema`, `invalid_coefficients`, `wrong_status`, `invalid_roots`, `wrong_roots`, `wrong_equation_coefficients` |
| ERROR | `no_response`, `verifier_error`, `question_parse_error` |

Ý nghĩa từng mã: `solution/reports/verifier-checks.md` mục 3.

## 5. Việc cần làm, theo thứ tự

Làm từng hàm, thử từng bước. Mặc định dùng thư viện chuẩn Python 3.13; đã có `pytest` 8.4.2. Test đặt trong `solution/tests/`, chạy bằng `python -m pytest -v` trong `solution` (đã có `pytest.ini`).

### 5.1. Đọc dữ liệu

- Hàm đọc JSONL trả về list dict, giữ thứ tự dòng. Ba file đầu vào đều là JSONL UTF-8.
- Ghép lại theo thứ tự `source_line` để có đúng "thứ tự log" (cần cho quy tắc giữ mẫu đầu tiên).

### 5.2. `build_dataset(records)` trong `dataset.py`

Theo contract mục 5:

- Input: list bản ghi kết quả (đủ cả PASS, FAIL, ERROR), theo thứ tự log.
- Chỉ xét `check_status == "PASS"` để bỏ trùng. Khóa: `(sample["a"], sample["b"], sample["c"])`. Giữ mẫu PASS **đầu tiên** theo thứ tự log.
- Output gồm: accepted (PASS không trùng), rejected (toàn bộ FAIL), danh sách `attempt_id` của PASS bị trùng (`duplicate_pass`).
- FAIL cùng phương trình với một PASS **không** phải trùng; vẫn nằm trong rejected.
- ERROR không vào accepted hay rejected; chỉ được đếm trong thống kê.
- Phương trình tỉ lệ (ví dụ `(1,-3,2)` và `(2,-6,4)`) **không** coi là trùng; ghi giới hạn này vào README.
- Không sửa bản ghi đầu vào; không ghi đè raw.

Test nên có: không trùng; trùng giữ bản đầu; trùng 3 lần; FAIL cùng phương trình không tính trùng; ERROR bị bỏ qua; đầu vào rỗng.

### 5.3. Ghi file

- `data/accepted.jsonl`, `data/rejected.jsonl`: JSONL UTF-8, `ensure_ascii=False`, giữ nguyên toàn bộ trường của bản ghi.
- Không ghi đè kết quả cũ một cách âm thầm (gợi ý: báo lỗi nếu file đã có, trừ khi truyền cờ `--overwrite`, giống `filter_data.py`).

### 5.4. `summarize.py`

Tính từ file, theo contract mục 6:

- `total`, `pass`, `fail`, `error` (đếm từ ba file kết quả của Toản; đối chiếu với `filter-summary.json`).
- `accepted`, `duplicate_pass`.
- Đối chiếu, báo lỗi nếu sai:
  - `total = pass + fail + error`
  - `pass = accepted + duplicate_pass`
  - số dòng rejected = `fail`
  - tổng ba nhóm `solution_type` trong accepted = `accepted`
  - `attempt_id` không trùng giữa các file
- `pass_rate = pass / (pass + fail)`; `keep_rate = accepted / total`; mẫu số 0 thì `null`.
- Đếm theo `reason` (FAIL và ERROR riêng), đếm accepted theo `solution_type`, đếm theo `run_id`.
- Ghi `reports/summary.json` kèm `verifier_version` và đường dẫn file nguồn.

Số mong đợi với dữ liệu hiện tại (để tự kiểm): total 91, pass 50, fail 0, error 41, accepted 50, duplicate_pass 0, `pass_rate` 1.0, `keep_rate` ≈ 0.5495, accepted theo loại: `hai_nghiem` 10, `nghiem_kep` 20, `vo_nghiem` 20.

### 5.5. Mở rộng: cân bằng loại nghiệm

- Hiện `hai_nghiem` ít nhất (10 so với 20). Báo Danh sinh thêm loại này.
- Khi Danh cập nhật `raw.jsonl`: nhờ Toản chạy lại `python filter_data.py data/raw.jsonl data --overwrite`, rồi chạy lại `dataset.py` và `summarize.py`. Không trộn kết quả cũ và mới trong cùng một báo cáo.

### 5.6. Kiểm tra thủ công

Chọn vài mẫu PASS (mỗi loại nghiệm ít nhất một) và tự giải lại để xác nhận. Nếu thấy chấm sai, báo Toản kèm `attempt_id`.

## 6. README bài nộp (`solution/README.md`)

Theo `team-plan/THANH.md`, cần có:

- Mục tiêu, phạm vi (nghiệm thực, hệ số nguyên [-100, 100], a ≠ 0), ví dụ cho ba loại nghiệm.
- Cấu trúc file, cài đặt (`solution/requirements.txt`, `.env.example` của Danh).
- Lệnh chạy theo thứ tự:
  1. Sinh dữ liệu: `run.py` (hỏi Danh lệnh và tham số thực tế).
  2. Kiểm tra: `python filter_data.py data/raw.jsonl data`.
  3. Xuất dataset và thống kê: lệnh của `dataset.py`, `summarize.py`.
  4. Test: `python -m pytest -v`.
- Model và cấu hình: lấy từ `solution/reports/run-config.json`, `run-002-config.json`, `run-003-config.json`. Lưu ý các file này ghi `verifier_version: "v0-fallback"` lúc sinh; số liệu cuối dùng `v1`.
- Quy tắc kiểm tra và thử lừa: dẫn tới `solution/reports/verifier-checks.md`.
- Số liệu lấy từ `reports/summary.json`, nêu công thức và mẫu số.
- Phân bố ba loại nghiệm, việc sinh bổ sung đã làm.
- Giới hạn: phương trình tỉ lệ chưa bỏ trùng; tỉ lệ ERROR cao (45%, do model miễn phí hết token / bị giới hạn tần suất); chỉ kiểm tra đáp án cuối, không kiểm tra lời giải; phần chưa hoàn thành nếu có.

## 7. Điều kiện hoàn thành

- `accepted.jsonl`, `rejected.jsonl`, `reports/summary.json`, `README.md` có mặt và chạy lại được bằng lệnh trong README.
- Mọi đẳng thức mục 5.4 đúng; mỗi mẫu accepted có `attempt_id` truy về raw.
- Có test cho `build_dataset` và thống kê; chạy `python -m pytest -v` đều đạt.
- Không có dữ liệu giả trong số liệu cuối; dữ liệu thử phải tách riêng và ghi rõ.

## 8. Liên hệ khi vướng

| Vấn đề | Hỏi ai |
|---|---|
| Mẫu bị chấm sai, mã `reason` không rõ, cần chấm lại | Toản |
| Lệnh `run.py`, model, cấu hình, sinh thêm dữ liệu | Danh |
| Muốn đổi quy tắc trong `DATA-CONTRACT.md` | Cả nhóm |
