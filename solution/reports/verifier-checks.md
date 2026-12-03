# Báo cáo kiểm thử verifier

Người phụ trách: Toản. Người nhận: Thành (thống kê, README), Danh (gọi thử verifier).

## 1. Phiên bản

| Mục | Giá trị |
|---|---|
| Phiên bản verifier | `v1` (hằng `VERIFIER_VERSION` trong `verifier.py`) |
| File | `solution/verifier.py` |
| Dấu vân tay file (`git hash-object`) | `a651ddebdcc155b24fb419e70a7b3e563ac7d883` |
| Môi trường | Python 3.13.7, pytest 8.4.2, Windows 11 |
| Ngày chạy test | 2026-12-03 12:39 (+07:00) |

Nếu `verifier.py` thay đổi, dấu vân tay sẽ khác: khi đó tăng phiên bản, chạy lại test, chấm lại dữ liệu gốc và báo Thành tính lại thống kê.

## 2. Cách gọi

```python
from verifier import verify

verify({"a": 1, "b": -3, "c": 2, "answer": {"status": "hai_nghiem", "x1": 1, "x2": 2}})
# {'passed': True, 'reason': 'ok', 'solution_type': 'hai_nghiem'}
```

- Đầu vào: một mẫu đã đọc từ JSON (đối tượng Python), có thể sai bất kỳ chỗ nào.
- Đầu ra: `{"passed": bool, "reason": str, "solution_type": str hoặc None}` đúng giao diện trong DATA-CONTRACT.
- `solution_type` do code tự tính, không lấy theo nhãn LLM. Là `None` khi hệ số chưa hợp lệ.
- `verify` không bắt exception: lỗi lập trình bất ngờ sẽ lộ ra để bộ chạy ghi ERROR, không bị gộp vào FAIL.

## 3. Bảng mã `reason`

Thứ tự kiểm tra từ trên xuống, dừng ở lỗi đầu tiên.

| Mã | Ý nghĩa | Ví dụ mẫu bị gán mã này |
|---|---|---|
| `ok` | Mẫu đúng hoàn toàn (PASS) | `{"a":1,"b":-3,"c":2,"answer":{"status":"hai_nghiem","x1":1,"x2":2}}` |
| `invalid_schema` | Sai cấu trúc: không phải object, thiếu/thừa trường, `answer` không phải object, hệ số không phải số nguyên (gồm bool, float như `2.0`, chuỗi) | `{"a":true,"b":-3,"c":2,"answer":{...}}` |
| `invalid_coefficients` | Hệ số ngoài [-100, 100] hoặc `a = 0` | `{"a":0,"b":2,"c":1,"answer":{...}}` |
| `wrong_status` | Loại nghiệm LLM ghi khác loại do code tính, hoặc status lạ | Phương trình `(1,-3,2)` nhưng ghi `"nghiem_kep"` |
| `invalid_roots` | Nghiệm sai dạng: không phải số hữu hạn (chuỗi, bool, null, NaN, vô cực, số quá lớn), đảo thứ tự `x1 > x2`, nghiệm kép mà `x1 ≠ x2`, vô nghiệm mà vẫn ghi số | `"x1":2,"x2":1` cho `(1,-3,2)` |
| `wrong_roots` | Đúng dạng, đúng thứ tự nhưng lệch nghiệm tham chiếu quá `1e-6` | `"x1":1,"x2":3` cho `(1,-3,2)` |

Các mã do `filter_data.py` gán (contract mục 2–4, bản cập nhật sau khi ghép `run.py` của Danh):

| Mã | Nhóm | Ý nghĩa |
|---|---|---|
| `invalid_json` | FAIL | Response/dòng không phải JSON chuẩn: JSON hỏng, có Markdown hoặc chữ thừa, NaN/Infinity, dòng rỗng (chi tiết trong `detail`) |
| `duplicate_key` | FAIL | JSON có khóa trùng |
| `wrong_equation_coefficients` | FAIL | Mẫu tự giải đúng nhưng hệ số khác phương trình trong `question` (model tự đổi đề) |
| `no_response` | ERROR | `response` null: timeout, HTTP 429, hết `max_tokens`; lý do gốc của `run.py` giữ trong `detail` |
| `verifier_error` | ERROR | Verifier gặp lỗi lập trình bất ngờ; loại lỗi trong `detail` |
| `question_parse_error` | ERROR | Có `question` nhưng không đọc được phương trình để đối chiếu |

## 4. Kết quả test tự động

Lệnh chạy (trong thư mục `solution`):

```powershell
python -m pytest tests/test_verifier.py -v
```

Kết quả thật lần chạy ngày 2026-12-03: **28 passed in 0.10s**, không có test lỗi.

| Nhóm | Hàm được kiểm tra | Số test | Nội dung chính |
|---|---|---|---|
| 1 | `validate_schema` | 5 | Mẫu đúng; không phải dict; thiếu/thừa trường ở mẫu và answer; answer là chuỗi; hệ số bool/chuỗi/float/null |
| 2 | `validate_coefficients` | 5 | Hợp lệ (a âm, b = c = 0); biên ±100; a = 0; ±101 ở từng vị trí; sai kiểu khi gọi riêng |
| 3 | `solve_reference` | 6 | Ba loại nghiệm; a âm vẫn sắp tăng dần; nghiệm vô tỉ; thay nghiệm vào phương trình với 10 bộ hệ số (sai lệch ≤ 1e-9) |
| 4 | `validate_answer` | 6 | Nhãn đúng; sai status; 7 loại giá trị nghiệm xấu ở cả x1 và x2; đảo thứ tự; nghiệm kép lệch nhau; sai giá trị; ngưỡng sai số |
| 5 | `verify` | 5 | Ba mẫu ví dụ trong contract PASS; đúng 3 khóa và reason hợp lệ; 10 loại lỗi ra đúng mã; không sửa mẫu gốc; không nuốt lỗi lập trình |
| — | `VERIFIER_VERSION` | 1 | Phiên bản đang là `v1` |

## 5. Các kiểu thử lừa đã bị chặn

Tất cả các trường hợp dưới đây có trong bộ test và đều cho kết quả FAIL đúng mã.

| Cách lừa | Kết quả |
|---|---|
| Ghi sai loại nghiệm (ví dụ vô nghiệm ghi thành hai nghiệm) | `wrong_status` |
| Nghiệm giả, đúng dạng nhưng sai giá trị | `wrong_roots` |
| Lệch nghiệm `1e-5` (vượt ngưỡng `1e-6`) | `wrong_roots`; lệch `4e-7` vẫn `ok` |
| Đảo thứ tự hai nghiệm | `invalid_roots` |
| `true` thay cho số 1 (ở hệ số hoặc nghiệm) | `invalid_schema` / `invalid_roots` |
| Nghiệm là `"1"`, `null`, NaN, `±Infinity` | `invalid_roots` |
| Nghiệm là số nguyên 400 chữ số (không đổi được sang float) | `invalid_roots`, không gây ERROR |
| `a = 0` hoặc hệ số ngoài ±100 | `invalid_coefficients` |
| Thêm trường lạ (`note`, `delta`) | `invalid_schema` |

## 6. Giới hạn còn tồn tại

- **`reason` chỉ là mã chung.** Ví dụ `invalid_coefficients` không phân biệt `a = 0` với ngoài phạm vi. Muốn thêm chi tiết cần cả nhóm đồng ý vì sẽ đổi giao diện trong contract.
- **Hệ số `2.0` bị loại.** Contract chỉ nhận số nguyên nên `2.0` là FAIL `invalid_schema`, dù về toán học bằng 2.
- **Verifier chỉ kiểm tra một mẫu đã đọc sẵn.** Việc đọc chuỗi JSON (JSON hỏng, khóa trùng, NaN/Infinity trong văn bản) nằm ở `filter_data.py`, xem mục 7.
- **Số liệu mục 4–5 là từ dữ liệu thử tự tạo**, không tính vào thống kê dataset. Kết quả trên dữ liệu thật ở mục 8.
- **Không phát hiện phương trình tương đương.** Ví dụ `(1,-3,2)` và `(2,-6,4)` được coi là khác nhau; đây là phạm vi bỏ trùng của Thành theo contract mục 5.
- **Đối chiếu `question` dựa vào định dạng câu hỏi của `run.py`** (`...: <phương trình> = 0`). Nếu Danh đổi cách viết câu hỏi, bản ghi sẽ ra ERROR `question_parse_error` (không lọt PASS) và cần cập nhật `parse_question_coefficients`.
- **`wrong_equation_coefficients` chỉ xét khi mẫu đã đúng toán**, giống `run.py`. Mẫu vừa đổi hệ số vừa sai nhãn sẽ mang mã lỗi của verify.
- **Một số mã khác cách đặt của bộ chấm tạm trong `run.py` (`v0-fallback`)**: ví dụ hệ số `true` là `invalid_schema` ở đây nhưng `invalid_coefficients` ở bản tạm; đảo thứ tự nghiệm là `invalid_roots` ở đây nhưng `wrong_roots` ở bản tạm. Số liệu cuối phải dùng verifier `v1`.

## 7. Bộ lọc `filter_data.py`

Chạy (trong thư mục `solution`):

```powershell
python filter_data.py <file_cua_Danh> <thu_muc_ket_qua> [--overwrite]
```

| Nhóm kết quả | File | Khi nào |
|---|---|---|
| PASS | `valid.jsonl` | `verify` trả `ok` và hệ số khớp `question` (nếu có) |
| FAIL | `invalid.jsonl` | `invalid_json`, `duplicate_key`, mã lỗi của `verify`, hoặc `wrong_equation_coefficients` |
| ERROR | `errors.jsonl` | `no_response`, `verifier_error`, `question_parse_error` |
| Số đếm | `filter-summary.json` | total, pass, fail, error, phiên bản verifier, thời điểm chạy |

- Mỗi bản ghi kết quả giữ mọi trường gốc của Danh, thêm `sample`, `check_status`, `reason`, `detail`, `solution_type`, `verifier_version`, `source_file`, `source_line`. Bản ghi thiếu `attempt_id` dùng `<tên file>:<số dòng>`.
- Đọc được JSONL (mỗi dòng một bản ghi) và mảng JSON. Dòng rỗng giữa file là FAIL `invalid_json` (detail `empty_line`), không bỏ qua.
- Không ghi đè file đầu vào; đã có kết quả cũ thì dừng, trừ khi thêm `--overwrite`. Luôn đối chiếu total = pass + fail + error.
- Chưa bỏ trùng: phần của Thành.

Test `python -m pytest tests/test_filter_data.py -v`: **27 passed in 0.22s** (2026-12-03 12:43), gồm 7 test `parse_json_line`, 2 test `parse_question_coefficients`, 10 test `check_record`, 5 test `filter_file`, 3 test `main`. Dữ liệu thử là file tự tạo trong thư mục tạm.

Bộ đọc `question` đã được thử thêm: đọc đúng cả 91 câu hỏi trong `data/raw.jsonl`, và khớp ngược 20 018 phương trình sinh bằng `format_equation` của `run.py` (gồm mọi tổ hợp hệ số 1, -1, 0).

## 8. Chạy thử trên dữ liệu thật

Lệnh: `python filter_data.py data/raw.jsonl <thu_muc_tam>` (2026-12-03 12:43, verifier `v1`). File gốc không bị sửa.

| Nhóm | Số lượng | Lý do |
|---|---|---|
| PASS | 50 | `ok` |
| FAIL | 0 | — |
| ERROR | 41 | `no_response`: 24 lần model hết `max_tokens` (`finish_reason=length`), 17 lần HTTP 429 |
| **Tổng** | **91** | 50 + 0 + 41 = 91 |

Kết quả trùng với lần chấm tạm `v0-fallback` của `run.py`. Đây là lần chạy thử để kiểm tra luồng; Thành dùng kết quả chính thức khi Danh chốt dữ liệu và chạy lại với verifier `v1`.
