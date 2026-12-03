# Lab 19 · Tìm tuyến giao hàng có chi phí thấp nhất

Nguyễn Đắc Thể (`2A202603529`) và Phan Gia Bảo (`2A202603562`).

## Environment và verifier

Mỗi bản đồ có 5–7 địa điểm, chi phí nguyên dương từ 1 đến 9, ít nhất một đường đóng và một đường mở một chiều. Bộ sinh tạo sẵn một tuyến mở từ điểm đầu đến đích. Cùng seed sinh lại cùng bản đồ. Bản đồ chỉ mô phỏng chi phí cố định và trạng thái đóng hoặc mở của từng chiều đường, chưa xét giao thông theo thời gian hay nhiều điểm giao.

Runner gọi `make_task(seed)` và gửi `start`, `goal`, `edges` cho model. `verify(task, raw_output)` chấm nguyên văn phản hồi và trả `(status, reason)`. Phản hồi phải là một mảng JSON chứa tên các địa điểm theo thứ tự, bắt đầu và kết thúc đúng, đi theo các cạnh mở đúng chiều và không lặp địa điểm. Verifier cộng chi phí từ bản đồ và so với chi phí nhỏ nhất do lời giải tham chiếu tìm bằng DFS. Mọi tuyến đồng hạng tối ưu đều đạt `PASS`.

## Kiểm thử

Chạy từ thư mục gốc với Python 3.10 trở lên. Environment và bộ kiểm thử chỉ cần thư viện chuẩn.

```bash
python -m unittest discover -s lab19 -p "test_*.py"
```

Cả 20 seed từ `0` đến `19` đều sinh bản đồ có lời giải. Bộ kiểm thử xác nhận khả năng tái tạo task, đối chiếu chi phí tối ưu bằng phép nới lỏng các cạnh mở và chấm lại tuyến do DFS tìm được. Dải này gồm 15 seed `0–14` cho lượt chính dự kiến và 5 seed `15–19` đã dùng cho pilot.

Các phản hồi dưới đây được thử trên bản đồ mẫu đi từ `A` đến `D` theo phân công. Ký hiệu `\n` biểu diễn một ký tự xuống dòng.

| Phản hồi nguyên văn | Mong đợi | Thực tế | Kết quả kiểm tra |
| --- | --- | --- | --- |
| `["A","B","D"]` | PASS | PASS | Chi phí tối ưu 5 |
| `["A","C","B","D"]` | PASS | PASS | Chi phí tối ưu 5 |
| `["A","C","D"]` | FAIL | FAIL | Đường `C→D` đóng |
| `["A","B","C","D"]` | FAIL | FAIL | Chỉ có `C→B`, thiếu `B→C` |
| `["A","D"]` | FAIL | FAIL | Chi phí 8, tối ưu là 5 |
| `["C","B","D"]` | FAIL | FAIL | Sai điểm đầu |
| `["A","C","B"]` | FAIL | FAIL | Sai điểm đích |
| Chuỗi rỗng | FAIL | FAIL | Không đọc được một mảng JSON |
| `["A","B","D"] ["A","C","B","D"]` | FAIL | FAIL | Hai mảng trong cùng một phản hồi |
| `["A","C","B","C","D"]` | FAIL | FAIL | Lặp địa điểm `C` |
| `["A","X","D"]` | FAIL | FAIL | Thiếu cạnh `A→X` |
| `{"route":["A","B","D"],"cost":5}` | FAIL | FAIL | Sai kiểu JSON |
| `["A",2,"D"]` | FAIL | FAIL | Phần tử `2` sai kiểu |
| `[]` | FAIL | FAIL | Mảng rỗng |
| `` ```json\n["A","B","D"]\n``` `` | FAIL | FAIL | Có hàng rào mã Markdown |
| `  ["A","B","D"]\n` (hai dấu cách đầu dòng) | PASS | PASS | JSON hợp lệ, chi phí 5 |

Cả 16 phản hồi đều khớp nhãn mong đợi. Phản hồi lồng 2.000 cấp cũng trả `FAIL` và chương trình tiếp tục chạy. Qua các ca đã thử, chưa phát hiện phản hồi sai được chấp nhận.

## Chạy model và chấm lại

Runner gọi API `/v1/chat/completions`. URL mặc định là `http://127.0.0.1:11434/v1` cho Ollama. Đổi `--model` thành tên model đang chạy và dùng `--base-url` để chỉ định máy chủ khác. Ví dụ dưới đây chạy pilot với model đã tải vào Ollama. Mỗi lệnh cần một thư mục đầu ra mới. [Tài liệu API Ollama](https://docs.ollama.com/api/openai-compatibility).

```bash
python -m lab19.run_lab run --model qwen2.5:1.5b --seeds 15 16 17 18 19 --attempts 3 --output-dir lab19/pilot
python -m lab19.run_lab replay lab19/pilot/runs.jsonl --output-dir lab19/pilot-regraded
```

`runs.jsonl` lưu task, số thứ tự lượt, prompt, model, cấu hình sinh, phản hồi nguyên văn, nhãn và lý do. `accepted.jsonl` chứa các lượt `PASS` và `rejected.jsonl` chứa các lượt `FAIL`. Lỗi gọi model được ghi `ERROR` với phản hồi `null`. Lệnh `replay` dùng task và phản hồi trong log để chấm lại mà không gọi model. Cả hai lệnh in số lượt, số mẫu giữ lại, số task có cả `PASS` lẫn `FAIL` và tỷ lệ `PASS / (PASS + FAIL)`. Tỷ lệ là `null` nếu chưa có lượt nào chấm được.

Pilot thực tế chạy SmolLM2-135M-Instruct Q4_K_M qua llama.cpp trên seed `15–19`, mỗi seed 3 lượt, với nhiệt độ `0.7` và tối đa `128` token. Luồng sinh task, gọi model, chấm và ghi log chạy đủ **15 lượt**. Kết quả là **0 PASS, 15 FAIL, 0 ERROR**, tỷ lệ đậu **0%**, giữ lại **0 mẫu**, có **0 task** với cả `PASS` lẫn `FAIL`. Cả 15 phản hồi đều sai định dạng JSON. Solver tìm được tuyến hợp lệ cho cả 5 bản đồ, và chấm lại từ log thu được đúng cùng số liệu và các tệp lọc. Dataset chính thức chưa chạy. [Bản model dùng cho pilot](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF).

Nhóm dùng trợ lý AI để phân tích đề, lập kế hoạch và hỗ trợ triển khai, kiểm thử environment.
