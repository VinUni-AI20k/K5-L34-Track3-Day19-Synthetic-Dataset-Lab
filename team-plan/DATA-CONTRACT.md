# Quy định dữ liệu và giao diện chung

Tài liệu này là nguồn thống nhất để Toản, Danh, Thành triển khai. Không tự đổi tên trường hoặc quy tắc giữa chừng.

## 1. Phạm vi bài toán

Giải `a*x^2 + b*x + c = 0` trên tập số thực.

- `a`, `b`, `c`: số nguyên trong [-100, 100], không nhận boolean; `a != 0`.
- `delta = b*b - 4*a*c`, tính chính xác bằng số nguyên để phân loại.
- `delta > 0`: `status = "hai_nghiem"`, hai nghiệm hữu hạn theo thứ tự `x1 < x2`.
- `delta = 0`: `status = "nghiem_kep"`, `x1 = x2`.
- `delta < 0`: `status = "vo_nghiem"`, `x1 = null`, `x2 = null`.
- Mỗi nghiệm có sai số tuyệt đối tối đa `1e-6` so với nghiệm tham chiếu. Không nhận NaN, vô cực, boolean hoặc chuỗi thay cho số.
- Nghiệm kép yêu cầu hai giá trị số bằng nhau và cùng khớp nghiệm tham chiếu trong sai số. Hai nghiệm phân biệt phải được xếp đúng thứ tự trước khi so.
- Chỉ kiểm tra đề và kết quả cuối; không kiểm tra lời giải từng bước.

## 2. Một mẫu do LLM sinh

Mỗi lần gọi yêu cầu đúng một đối tượng JSON, không có Markdown hoặc văn bản bao quanh. Chỉ có các trường được mô tả dưới đây.

```json
{"a":1,"b":-3,"c":2,"answer":{"status":"hai_nghiem","x1":1,"x2":2}}
```

```json
{"a":1,"b":-2,"c":1,"answer":{"status":"nghiem_kep","x1":1,"x2":1}}
```

```json
{"a":1,"b":0,"c":1,"answer":{"status":"vo_nghiem","x1":null,"x2":null}}
```

Không tự sửa câu trả lời LLM để biến thành PASS. Sai JSON, thiếu/thừa trường, sai kiểu hoặc ngoài phạm vi đều FAIL có lý do. Bộ phân tích JSON phải từ chối khóa trùng và các hằng số không chuẩn như NaN/Infinity để tránh đọc mơ hồ.

Bộ chạy (`run.py`) có thể sinh trước bộ hệ số `(a, b, c)` và gửi câu hỏi cụ thể (`question`) cho LLM giải (hoặc để LLM tự sinh đề khi không truyền `question`). Khi có `question`, bộ hệ số `(a, b, c)` trong JSON trả về phải khớp đúng phương trình đã hỏi; nếu model tự đổi hệ số thì đánh `FAIL` với `reason = "wrong_equation_coefficients"`.

## 3. Giao diện code đề xuất để ghép

| File, người phụ trách | Giao diện | Kết quả |
|---|---|---|
| `verifier.py`, Toản | `verify(sample)` | Dict có `passed` (bool), `reason` (chuỗi), `solution_type` (chuỗi hoặc null) |
| `model.py`, Danh | `generate(instructions, target_type=None, *, question=None, model=None, temperature=0.7, max_tokens=2048, reasoning_effort=None, timeout=60)` | Nguyên văn câu trả lời dạng chuỗi; giữ tương thích gọi 2 tham số `generate(instructions, target_type=None)`; lỗi gọi model ném `ModelError` cho bộ chạy |
| `dataset.py`, Thành | `build_dataset(records)` | Các bản ghi PASS không trùng, FAIL và ID mẫu PASS bị trùng; hàm không tự ghi đè raw |
| `summarize.py`, Thành | Đọc raw và kết quả phân loại | Thống kê theo mục 6 |

`sample` là đối tượng đã phân tích từ JSON. Danh xử lý lỗi phân tích thành FAIL trước khi gọi verifier. Verifier phải từ chối cấu trúc không hợp lệ một cách có kiểm soát; lỗi lập trình bất ngờ là ERROR, không gộp với FAIL.

`solution_type` do code tính, không lấy theo nhãn LLM. Khi hệ số hợp lệ nhưng nhãn sai, vẫn có thể trả loại nghiệm thực tế; khi chưa xác định được thì null. PASS dùng `reason = "ok"`; FAIL dùng mã lý do ổn định như `invalid_json`, `duplicate_key`, `invalid_schema`, `invalid_coefficients`, `wrong_status`, `invalid_roots`, `wrong_roots`, `wrong_equation_coefficients`.

## 4. Bản ghi raw của một lượt

```json
{
  "run_id":"run-001",
  "attempt_id":"run-001-0001",
  "timestamp":"2026-12-03T10:00:00+07:00",
  "model":"TEN_MODEL_THUC_TE",
  "target_type":null,
  "question":"Giải phương trình bậc hai trên tập số thực: x^2 - 3x + 2 = 0",
  "response":"{\"a\":1,\"b\":-3,\"c\":2,\"answer\":{\"status\":\"hai_nghiem\",\"x1\":1,\"x2\":2}}",
  "sample":{"a":1,"b":-3,"c":2,"answer":{"status":"hai_nghiem","x1":1,"x2":2}},
  "check_status":"PASS",
  "reason":"ok",
  "solution_type":"hai_nghiem",
  "verifier_version":"v1"
}
```

Đây là ví dụ cấu trúc, không phải số liệu đã chạy. `question` lưu câu hỏi hiển thị/đề bài thực tế đã gửi cho model (hoặc `null` nếu để model tự sinh đề). `response` luôn giữ nguyên văn. `sample` là null nếu không phân tích được. `response` có thể null nếu gọi model thất bại. `target_type` là null khi sinh tự do hoặc một trong ba loại nghiệm khi sinh bổ sung; không coi việc yêu cầu loại nào là bằng chứng mẫu thực sự thuộc loại đó.

- `check_status`: PASS, FAIL hoặc ERROR.
- Không có phản hồi vì kết nối/timeout, lỗi rate limit (`HTTP 429`), model suy luận cạn `max_tokens` trước khi trả `content` (`finish_reason=length`, `response: null`), hoặc lỗi thực thi verifier: ERROR.
- Có phản hồi nhưng không đúng JSON/phạm vi/nhãn: FAIL.
- Mỗi lần gọi, kể cả gọi lại sau lỗi, có `attempt_id` riêng. Ghi mọi lần thử, không che lỗi.
- Nếu không lưu được log, dừng và sửa trước khi tiếp tục để tránh báo số liệu thiếu.
- Cấu hình lần chạy (`reports/run-config.json`, `reports/run-002-config.json`, ...) lưu model, `prompt_version`, `verifier_version`, số lượt dự kiến (`requested_attempts` / `min_scored` / `max_attempts`), `seed` sinh đề, `difficulty` (`normal`/`hard`), `reasoning_effort`, `temperature`, `max_tokens`, `delay_seconds` và `summary` thực tế. Không hứa LLM tái tạo y hệt câu trả lời. Khi chưa có `verifier.py` của Toản, `run.py` gắn `verifier_version = "v0-fallback"` và cần chấm lại toàn bộ `raw.jsonl` bằng `run.py --reverify` sau khi ghép `verifier.py` chính thức.

## 5. Bỏ trùng và mở rộng

- Chỉ bỏ trùng sau khi PASS. Khóa là bộ `(a, b, c)`; giữ mẫu PASS đầu tiên theo thứ tự log. Cùng phương trình nhưng nhãn sai vẫn FAIL, không gọi là trùng.
- Phương trình nhân toàn bộ hệ số với cùng một hằng số chưa được coi là trùng trong lát cắt này. Ghi giới hạn này trong README.
- `accepted.jsonl` chứa bản ghi PASS không trùng, gồm cả sample và ID truy vết.
- `rejected.jsonl` chứa bản ghi FAIL; ERROR nằm trong raw và được thống kê riêng.
- Mở rộng: thống kê accepted theo `solution_type`, yêu cầu Danh sinh thêm nhóm ít mẫu nhất. Dừng theo ngân sách thời gian/số lượt đã chốt. Không xóa âm thầm dữ liệu để làm đẹp tỷ lệ.

## 6. Công thức thống kê

- `total = pass + fail + error` (số lượt trong raw).
- `pass = accepted + duplicate_pass` (mẫu đúng trước và sau bỏ trùng).
- Số dòng rejected = fail; tổng ba nhóm nghiệm trong accepted = accepted.
- Tỷ lệ PASS trên các phản hồi được chấm = `pass / (pass + fail)`; mẫu số 0 thì ghi null/chưa tính được.
- Tỷ lệ giữ cuối = `accepted / total`; mẫu số 0 thì ghi null/chưa tính được.
- Báo thêm số lỗi theo reason và số accepted theo ba loại nghiệm.
- Số liệu cuối chỉ dùng lần chạy thật và phiên bản verifier đã chốt. Nếu chấm lại, giữ kết quả cũ, tạo log đã chấm lại riêng; không đếm một attempt hai lần trong cùng báo cáo.
