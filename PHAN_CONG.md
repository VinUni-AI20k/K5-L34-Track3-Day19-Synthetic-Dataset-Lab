# Phân công nhóm thực hiện Lab 19

**Đề tài của nhóm** là tìm tuyến giao hàng có chi phí thấp nhất trên bản đồ có đường một chiều và đường bị đóng. Nhóm sẽ nộp code chạy được, dataset do model sinh và README một trang. Buổi lab có 105 phút. Khung nộp ghi trong đề là **12:45–13:00**. [Đề bài](README.md) · [Rubric](RUBRIC.md) · [Hướng dẫn nộp](guide/index.html#submit)

| Thành viên | Phần phụ trách | Bàn giao |
| --- | --- | --- |
| **Nguyễn Đắc Thể** · `2A202603529` | Environment, lời giải tham chiếu, verifier và ghép bài | `lab19/environment.py`, `lab19/test_verifier.py`, phần verifier trong README |
| **Phan Gia Bảo** · `2A202603562` | Prompt, chạy model, lọc dữ liệu và tính số liệu | `lab19/run_lab.py`, `lab19/data/`, bản tổng hợp `lab19/README.md` |

## Giao diện để làm song song

- `make_task(seed)` trả về một đối tượng JSON gồm `task_id`, `seed`, `start`, `goal` và `edges`. Mỗi cạnh có `from`, `to`, `cost` và `closed`. Cùng seed tạo lại cùng task.
- Prompt mô tả các cạnh, điểm đầu, đích và yêu cầu trả đúng một mảng JSON, ví dụ `["A","B","D"]`. Chi phí tối ưu do code tính khi chấm.
- `verify(task, raw_output)` nhận nguyên văn phản hồi của model và trả về `(status, reason)`. `status` là `PASS` hoặc `FAIL`. Runner ghi riêng `ERROR` nếu lượt gọi model bị lỗi hoặc timeout.

Dùng chung task mẫu đi từ `A` đến `D`. Các cạnh mở là `A→B = 2`, `B→D = 3`, `A→C = 1`, `C→B = 1` và `A→D = 8`. Cạnh `C→D = 1` đang đóng. Cả `["A","B","D"]` và `["A","C","B","D"]` đều tối ưu với chi phí 5. Bảo dùng mẫu này để thử prompt và luồng lưu phản hồi trong lúc Thể viết bộ sinh task.

## Nguyễn Đắc Thể

- [ ] Sinh bản đồ 5–7 địa điểm với chi phí nguyên dương và ít nhất một tuyến mở từ đầu đến đích. Kiểm tra khả năng giải trên toàn bộ seed dùng cho bài nộp.
- [ ] Viết lời giải tham chiếu. Có thể dùng DFS để duyệt các tuyến mở không lặp đỉnh và lấy chi phí thấp nhất.
- [ ] Viết verifier dùng `json.loads()` cho toàn bộ phản hồi. Kiểm kiểu dữ liệu, địa điểm đầu và đích, đỉnh lặp, chiều cạnh và đường đóng. Tự tính chi phí từ bản đồ và chấp nhận mọi tuyến tối ưu, kể cả khi có nhiều đáp án.
- [ ] Chạy bộ kiểm thử với các ca Bảo chuẩn bị. Ghi phản hồi đã thử, nhãn mong đợi, nhãn thực tế và cách sửa nếu có ca sai lọt qua.
- [ ] Ghép phần chạy model với environment và xác nhận một lượt chạy từ lúc sinh task đến lúc ghi kết quả.

## Phan Gia Bảo

- [ ] Chuẩn bị model miễn phí, ví dụ Ollama với `qwen2.5:1.5b`, và thử một prompt hoàn chỉnh. Nếu môi trường local trục trặc, có thể lấy phản hồi từ một model miễn phí trong các phiên mới rồi nhập phản hồi gốc vào chương trình chấm.
- [ ] Chuẩn bị ca kiểm thử gồm hai tuyến tối ưu khác nhau, tuyến đi qua đường đóng, tuyến đi ngược chiều, tuyến hợp lệ nhưng đắt hơn, tuyến sai điểm đầu hoặc đích, phản hồi rỗng và phản hồi chứa nhiều đáp án.
- [ ] Viết runner chạy nhiều lượt trên mỗi task. Mỗi dòng trong `runs.jsonl` lưu task đầy đủ, số thứ tự lượt, prompt, model, cấu hình sinh, phản hồi nguyên văn, nhãn và lý do. Với `ERROR`, lưu nguyên nhân và để phản hồi là `null`.
- [ ] Xuất `accepted.jsonl` từ các lượt `PASS` và `rejected.jsonl` từ các lượt `FAIL`. Thêm chế độ đọc lại `runs.jsonl`, chấm các phản hồi đã có và tính lại số liệu mà không cần gọi model.
- [ ] Chạy pilot **5 task × 3 lượt**, sau đó chốt cấu hình. Mục tiêu nội bộ cho lượt chính thức là **15 task × 4 lượt**, điều chỉnh theo tốc độ thực tế. Giữ kết quả pilot ngoài số liệu chính thức.
- [ ] Viết `lab19/README.md` với thông tin nhóm, mục đích, điều kiện chấm, lệnh chạy, số liệu, kết quả thử verifier và giới hạn. Ghi việc dùng trợ lý AI để phân tích đề và lập kế hoạch.

## Mốc ghép bài trong 105 phút

| Phút | Việc cần đạt |
| --- | --- |
| 0–15 | Chốt task mẫu và định dạng phản hồi. Thể bắt đầu environment, Bảo thử model và prompt. |
| 15–45 | Thể hoàn tất verifier và lời giải tham chiếu. Bảo hoàn tất runner và chuẩn bị ca kiểm thử. |
| 45–65 | Chạy các ca kiểm thử, ghép code và chạy pilot. Nếu toàn `FAIL`, kiểm tra task có lời giải và xem lỗi tập trung ở định dạng hay tuyến đường. Nếu toàn `PASS`, thử tăng độ khó. |
| 65–95 | Chạy chính thức, lưu từng lượt và lọc dataset. Nếu sửa verifier sau khi chạy, chấm lại toàn bộ phản hồi chính thức rồi cập nhật các tệp lọc. |
| 95–105 | Bảo chấm lại từ log trên một bản checkout sạch. Hai bạn đối chiếu số liệu và kiểm tra đủ tệp. Thể thêm liên kết tới bài làm trong README gốc và nộp theo kênh của lớp. |

## Nghiệm thu trước khi nộp

- [ ] **Code** chạy được theo lệnh trong `lab19/README.md`. Lệnh `python -m unittest discover -s lab19 -p "test_*.py"` chạy bộ kiểm thử của verifier và cho kết quả mong đợi, gồm cả trường hợp có nhiều tuyến tối ưu.
- [ ] **Dataset** có phản hồi thật của model. `lab19/data/runs.jsonl` chứa mọi lượt chính thức. Mỗi mẫu trong `accepted.jsonl` có nhãn `PASS`. Các mẫu bị loại trong `rejected.jsonl` có lý do cụ thể.
- [ ] **Số liệu** tính lại được từ log. Tổng lượt bằng `PASS + FAIL + ERROR`. Tỷ lệ đậu trên lượt chấm được là `PASS / (PASS + FAIL)`, ghi là chưa tính được nếu mẫu số bằng 0. Báo số mẫu giữ lại và số task có cả `PASS` lẫn `FAIL`.
- [ ] **README** có đúng họ tên và MSSV của cả hai người, kết quả thử verifier và giới hạn của dataset. Nếu lần chạy bị gián đoạn hoặc có phần chưa hoàn thành, ghi rõ phần đó và báo số thực tế.
