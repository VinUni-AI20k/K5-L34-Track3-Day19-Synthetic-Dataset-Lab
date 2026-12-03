# Toản — xây khuôn và bộ kiểm tra

Đọc [kế hoạch](README.md) và [hợp đồng dữ liệu](DATA-CONTRACT.md) trước. Bạn không phụ trách kết nối LLM; bạn cung cấp bộ kiểm tra độc lập để Danh gọi.

## File phụ trách

Trong `solution/`: `task.md`, `verifier.py`, `test_verifier.py`, `reports/verifier-checks.md`.

## Các bước thực hiện

1. Viết `task.md` từ hợp đồng: phương trình, miền hệ số, miền nghiệm, ba trạng thái, thứ tự nghiệm và sai số. Có ví dụ đúng cho cả ba loại.
2. Viết `verify(sample)` theo đúng giao diện. Kiểm tra cấu trúc trước, hệ số sau; không dùng dữ liệu lỗi để tính toán.
3. Tính delta bằng số nguyên, phân loại nghiệm, tính nghiệm tham chiếu và sắp xếp. So loại nghiệm, tính hữu hạn, thứ tự và sai số từng nghiệm. Code tự tính, không hỏi LLM xem nhãn có đúng không.
4. Trả PASS/FAIL, reason và loại nghiệm thực tế theo hợp đồng. Phân biệt dữ liệu sai với lỗi chương trình.
5. Viết các thử nghiệm có ý nghĩa và ghi kết quả thực tế vào báo cáo.
6. Bàn giao Danh ví dụ gọi verifier với mẫu đúng, mẫu sai; bàn giao Thành danh sách mã reason.
7. Hỗ trợ ghép, sửa lỗi; nếu đổi verifier thì tăng phiên bản và yêu cầu chấm lại dữ liệu gốc.

## Trường hợp cần thử

| Nhóm | Ví dụ cần bao phủ |
|---|---|
| Đáp án hợp lệ | Hai nghiệm nguyên, hai nghiệm không nguyên, nghiệm kép, vô nghiệm |
| Hệ số đặc biệt | `a < 0`, `b = 0`, `c = 0`, hệ số sát biên ±100 |
| Đầu vào sai | `a = 0`, hệ số ngoài phạm vi, hệ số dạng chuỗi/boolean, thiếu/thừa trường |
| Nhãn sai | Sai status, sai một nghiệm, thiếu nghiệm, đảo thứ tự nghiệm |
| Thử lừa | Hai nghiệm giống nhau dù delta > 0; khai vô nghiệm khi có nghiệm; NaN/vô cực; số thay bằng chuỗi |
| Sai số | Sai lệch nhỏ hơn, bằng và lớn hơn ngưỡng `1e-6` với trường hợp kiểm soát được |

Danh phụ trách kiểm tra JSON nguyên văn; phối hợp thử thêm JSON hỏng, khóa trùng và văn bản ngoài JSON ở bước tích hợp.

## Bàn giao và hoàn thành

- Mục tiêu có bản verifier dùng được trước phút 40, ghép xong trước phút 55.
- Các thử nghiệm chạy ra kết quả mong đợi; báo cáo gồm đầu vào, nhãn thử, kết quả mong đợi, kết quả thực tế, cách xử lý nếu lọt.
- Danh gọi được hàm và nhận đúng cấu trúc; Thành hiểu từng reason.
- Ghi rõ giới hạn: chỉ hệ số nguyên trong phạm vi, nghiệm thực, đáp án cuối; chưa kiểm tra lời giải.
- Không tự sửa file kết nối/số liệu của đồng đội. Khi cần đổi hợp đồng, trao đổi cả nhóm.
