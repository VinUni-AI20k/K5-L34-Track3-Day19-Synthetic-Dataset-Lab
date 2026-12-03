# Thành — dataset cuối, thống kê và tài liệu

Đọc [kế hoạch](README.md) và [hợp đồng dữ liệu](DATA-CONTRACT.md). Bạn đọc raw của Danh, tạo đầu ra cuối và giúp nhóm chứng minh chất lượng/số liệu.

## File phụ trách

Trong `solution/`: `dataset.py`, `summarize.py`, `data/accepted.jsonl`, `data/rejected.jsonl`, `reports/summary.json`, `README.md`.

## Các bước thực hiện

1. Ghi nhận hợp đồng chung; soạn khung README từ đầu. Trong lúc đợi raw thật, có thể thử bằng log giả đánh dấu riêng.
2. Viết `build_dataset(records)`: chỉ xét PASS để bỏ trùng theo `(a,b,c)`, giữ mẫu đầu tiên, trả accepted, rejected và ID duplicate_pass. Giữ thông tin truy vết của mẫu.
3. Viết thống kê theo công thức trong hợp đồng, không nhập tay số liệu: total, PASS/FAIL/ERROR, duplicate_pass, accepted, tỷ lệ và reason.
4. Đọc log sau khi Danh đóng/flush lô. Đối chiếu ID duy nhất và các đẳng thức số đếm. Kiểm tra một số mẫu PASS/FAIL thủ công; báo Toản nếu chấm nhầm.
5. Thực hiện mở rộng: đếm accepted theo ba loại nghiệm do code xác định; báo Danh nhóm ít mẫu nhất để sinh bổ sung. Mỗi vòng đều lọc và bỏ trùng lại từ nguồn thống nhất.
6. Không ép cân bằng bằng sửa nhãn hoặc che dữ liệu. Báo đúng số lượng cuối, kể cả chưa đủ một nhóm.
7. Nhận hướng dẫn chạy từ Danh, cách kiểm tra và giới hạn từ Toản; hoàn thiện README.
8. Rà soát bộ nộp với cả nhóm theo README/RUBRIC của lab và hướng dẫn nộp của lớp.

## README bài làm cần có

- Mục tiêu dataset, phạm vi và ba ví dụ loại nghiệm.
- Cấu trúc file; cách cài đặt/cấu hình; lệnh sinh, kiểm tra lại, xuất dataset và thống kê thực tế.
- Model, cấu hình, phiên bản prompt/task/verifier và nguồn dữ liệu.
- Quy tắc kiểm tra; dẫn tới báo cáo thử lừa của Toản.
- Số liệu tính từ raw và đường dẫn file nguồn; công thức, mẫu số tỷ lệ.
- Phân bố ba loại nghiệm; mô tả việc sinh bổ sung đã thực hiện.
- Giới hạn, phương trình tương đương chưa bỏ trùng, phần chưa chạy hoặc chưa hoàn thành.

## Bàn giao và hoàn thành

- Dataset cơ bản ở phút 75; phân nhóm và bổ sung đến phút 90; README xong trước lúc rà nộp.
- `total = pass + fail + error`, `pass = accepted + duplicate_pass`; số dòng rejected bằng fail; tổng ba nhóm accepted bằng accepted.
- Mọi mẫu cuối có attempt ID liên kết raw, không có dữ liệu giả, không lẫn nhiều lần chấm cùng attempt trong một báo cáo.
- Chạy lại thống kê cho ra đúng số ghi trong README. Nếu verifier đổi, chỉ báo cáo kết quả chấm lại của phiên bản cuối đã thống nhất.
