# Danh — kết nối LLM, sinh và lưu dữ liệu

Đọc [kế hoạch](README.md) và [hợp đồng dữ liệu](DATA-CONTRACT.md). Bạn xây bộ chạy, dùng verifier của Toản; Thành tạo dataset cuối từ raw.

## File phụ trách

Trong `solution/`: `prompt.md`, `model.py`, `run.py`, `requirements.txt`, `.env.example`, `data/raw.jsonl`, `reports/run-config.json`.

## Các bước thực hiện

1. Trong 15 phút đầu, chọn và thử truy cập model miễn phí. Báo ngay nếu không gọi được; thống nhất số lượt tối đa và thời gian dừng với nhóm.
2. Viết prompt yêu cầu sinh đúng một phương trình cùng nhãn theo hợp đồng. Dùng `task.md` của Toản làm quy định nền; không yêu cầu LLM trả lời ngoài JSON.
3. Viết `generate(instructions, target_type=None)` trả nguyên văn phản hồi. Hỗ trợ yêu cầu một loại nghiệm khi Thành báo cần bổ sung, nhưng kết quả vẫn do verifier quyết định.
4. Viết bộ chạy: tạo ID → gọi model → giữ response → phân tích JSON nghiêm ngặt → gọi verifier → lưu bản ghi đủ trạng thái và lý do.
5. JSON không hợp lệ, khóa trùng, NaN/Infinity hoặc văn bản thừa là FAIL. Lỗi kết nối/chương trình là ERROR. Không sửa đáp án LLM để vượt kiểm tra.
6. Chạy thử ít mẫu. Nhờ Toản xem kết quả chấm, nhờ Thành đối chiếu cấu trúc và số đếm.
7. Chạy sinh thật, đóng/flush lô log rồi báo Thành xử lý. Mỗi lần thử đều có ID riêng, kể cả gọi lại do lỗi.
8. Sinh bổ sung các loại nghiệm còn thiếu trong thời gian còn lại; ghi `target_type` để truy vết. Không đảm bảo có đủ ba nhóm bằng cách tạo dữ liệu giả.
9. Bàn giao lệnh cài đặt/chạy thực tế, model, cấu hình, prompt version và đường dẫn raw cho Thành viết README.

## Lưu ý phối hợp

- Bạn chỉ ghi raw, không cùng ghi accepted/rejected với Thành.
- Dữ liệu giả dùng thử phải ở lần chạy/thư mục riêng và được ghi rõ; không xuất hiện trong số liệu cuối.
- Khóa thật đặt trong biến môi trường hoặc `.env` bị bỏ qua bởi git. `.env.example` chỉ có tên biến/rỗng. Không in khóa ra log.
- Nếu thay verifier, phối hợp chấm lại raw sang đầu ra mới, giữ response và attempt ID; không gọi LLM lại thay cho việc chấm lại.
- Chỉ khai báo thư viện thực sự dùng; nhận thông tin phụ thuộc từ Toản/Thành để cập nhật requirements.

## Bàn giao và hoàn thành

- Truy cập model được kiểm tra trước phút 15; luồng thật chạy xuyên suốt trước phút 55.
- Raw chứa mọi lượt, response nguyên văn, sample nếu đọc được và kết quả chấm đúng hợp đồng.
- Có run-config và lệnh chạy để người khác thực hiện lại quy trình; không hứa phản hồi LLM giống hệt.
- Nếu phần nào không hoạt động, ghi nguyên nhân và bằng chứng phù hợp; không thay bằng số liệu bịa.
