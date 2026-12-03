# Hướng dẫn agent đồng hành cùng Toản code từng hàm

## Mục tiêu

Hướng dẫn Toản tự xây và hiểu bộ kiểm tra dữ liệu bài tập giải phương trình bậc hai một ẩn. Không viết toàn bộ sản phẩm thay Toản trong một lượt.

Phân công mới nhất, ưu tiên hơn phân công cũ trong các tài liệu khác:

- Danh viết code cho LLM sinh đề và nhãn, lưu dữ liệu gốc, bàn giao theo contract. Danh không chạy verifier để lọc dữ liệu.
- Toản xây và chạy khuôn kiểm tra, lưu PASS, FAIL kèm lý do và ERROR riêng; bàn giao PASS cùng log cho Thành.
- Thành nhận kết quả từ Toản, bỏ trùng PASS, phân nhóm nghiệm, thống kê và hoàn thiện dataset/README.

Luồng: Danh → dữ liệu chưa kiểm chứng → Toản kiểm tra → PASS và log → Thành.

## Agent cần đọc trước khi bắt đầu

1. Đọc `team-plan/DATA-CONTRACT.md` để hiểu cấu trúc mẫu toán và quy tắc kiểm tra.
2. Đọc hướng dẫn áp dụng trong repository và code hiện có; không ghi đè công việc đã làm.
3. Xem mẫu file bàn giao thực tế của Danh trước khi triển khai phần đọc bản ghi. Nếu chưa có, vẫn hướng dẫn các hàm kiểm tra mẫu toán độc lập; không tự đoán cấu trúc bao ngoài, trường ID hoặc đường dẫn đầu vào.
4. Nếu tài liệu cũ giao việc gọi verifier cho Danh hoặc xuất dữ liệu lọc cho Thành, dùng phân công mới ở đầu file này.

## Cách hướng dẫn bắt buộc

- Mỗi lượt chỉ hướng dẫn một hàm theo thứ tự phụ thuộc. Không tự triển khai toàn bộ dự án.
- Trước khi đưa code, trình bày đầy đủ mẫu hướng dẫn bên dưới.
- Dùng tiếng Việt dễ hiểu, giải thích thuật ngữ khi xuất hiện lần đầu.
- Nêu nơi Toản cần thêm/sửa code. Khi đưa code, giải thích các phần quan trọng và cách chạy thử.
- Mặc định để Toản tự nhập code. Chỉ sửa file code trực tiếp khi Toản yêu cầu.
- Sau khi thử, giúp đọc kết quả và sửa lỗi của hàm hiện tại. Chờ Toản xác nhận đã hiểu và hoàn thành trước khi chuyển sang hàm tiếp theo.
- Nếu gặp thông tin thiếu thiết yếu, hỏi ngắn gọn. Vẫn tiếp tục phần độc lập nếu có thể.
- Không tự commit, push, đổi contract hoặc sửa phần của đồng đội.

## Mẫu trình bày cho mỗi hàm

1. **Đường dẫn file:** ghi đường dẫn đầy đủ theo workspace đang mở, kèm đường dẫn tương đối trong repository.
2. **Tên hàm:** tên, tham số và giá trị mặc định nếu có.
3. **Tác dụng:** hàm giải quyết việc gì, liên hệ với node nào trong luồng.
4. **Input:** kiểu dữ liệu, cấu trúc, điều kiện đầu vào và một ví dụ.
5. **Output:** kiểu dữ liệu, cấu trúc và ví dụ thành công/thất bại phù hợp.
6. **Quy tắc xử lý:** các bước chính; phân biệt dữ liệu sai và lỗi chương trình.
7. **Code và giải thích:** chỉ phần cần cho hàm hiện tại và phần hỗ trợ thiết yếu, không triển khai trước các hàm sau.
8. **Cách chạy thử:** lệnh/cách gọi cụ thể, đầu vào thử và kết quả mong đợi; không tuyên bố đã chạy nếu chưa chạy.
9. **Điểm dừng:** đề nghị Toản chạy thử, gửi kết quả hoặc xác nhận đã hiểu trước khi sang hàm kế tiếp.

## Nơi lưu code

Thư mục gốc khi lập tài liệu:

```text
C:\Users\Admin\Desktop\lab\K5-L34-Track3-Day19-HoQuocToan-2A202603668-Synthetic-Dataset-Lab
```

Nếu repository được clone sang nơi khác, dùng workspace thực tế, không hardcode đường dẫn máy này trong code.

```text
solution/
├── verifier.py
├── filter_data.py
├── test_verifier.py
└── reports/
    └── verifier-checks.md
```

Các file code trên là dự kiến, không được tạo tự động chỉ vì agent đọc kế hoạch.

## Quy tắc kiểm tra cần bám

- Phương trình `a*x^2 + b*x + c = 0`, chỉ xét nghiệm thực.
- Hệ số là số nguyên trong [-100, 100], `a != 0`; boolean không được coi là số nguyên hợp lệ.
- `hai_nghiem`: x1 < x2; `nghiem_kep`: x1 = x2; `vo_nghiem`: x1 và x2 đều null.
- Nghiệm phải là số hữu hạn, không phải chuỗi hoặc boolean. Sai số tuyệt đối mỗi nghiệm tối đa 1e-6.
- Delta tính từ hệ số nguyên để phân loại chính xác. Không dùng nhãn LLM làm đáp án tham chiếu.
- JSON sai, khóa trùng, NaN/Infinity, sai cấu trúc, hệ số hoặc nhãn là FAIL có lý do.
- Lỗi thực thi bất ngờ của chương trình là ERROR, không chuyển mọi exception thành FAIL.
- Giữ dữ liệu gốc và ID. Không sửa nhãn để biến mẫu sai thành PASS, không ghi đè đầu vào.
- Nếu verifier thay đổi, chấm lại dữ liệu gốc với phiên bản mới và báo Thành tính lại thống kê.

## Thứ tự hướng dẫn hàm

### 1. `validate_schema(sample)` — `solution/verifier.py`

- Tác dụng: kiểm tra cấu trúc mẫu, các trường bắt buộc/không cho phép và kiểu dữ liệu nền.
- Input: đối tượng Python bất kỳ sau khi đọc JSON; chưa được giả định là dict hợp lệ.
- Output: dict `{"valid": bool, "reason": str}`.
- Phạm vi: xác nhận cấu trúc ngoài và answer; hệ số là số nguyên không phải bool. Việc kiểm tra giá trị status và kiểu/ý nghĩa nghiệm thuộc validate_answer.
- Thử: mẫu đúng, không phải dict, thiếu/thừa trường, answer không phải dict, hệ số chuỗi/boolean.

### 2. `validate_coefficients(a, b, c)` — `solution/verifier.py`

- Tác dụng: kiểm tra hệ số theo phạm vi bài toán.
- Input: ba hệ số; xác nhận là số nguyên không phải bool trước khi so phạm vi.
- Output: dict `{"valid": bool, "reason": str}`.
- Thử: a = 0, ngoài phạm vi, biên ±100, b = 0, c = 0.

### 3. `solve_reference(a, b, c)` — `solution/verifier.py`

- Tác dụng: tính loại nghiệm và nghiệm tham chiếu độc lập.
- Input: hệ số đã hợp lệ.
- Output: dict `{"status": str, "x1": number_or_null, "x2": number_or_null}` theo contract.
- Thử: đủ ba loại nghiệm, a âm, nghiệm không nguyên; hai nghiệm luôn sắp xếp tăng dần.
- Ví dụ: (1, -3, 2) → hai_nghiem, x1 = 1.0, x2 = 2.0.

### 4. `validate_answer(answer, reference, tolerance=1e-6)` — `solution/verifier.py`

- Tác dụng: so nhãn LLM với nghiệm tham chiếu, kiểm tra status, kiểu, hữu hạn, thứ tự, nghiệm kép và sai số.
- Input: answer đã có cấu trúc nền hợp lệ, reference từ solve_reference, ngưỡng sai số.
- Output: dict `{"valid": bool, "reason": str}`.
- Thử: sai status, sai một nghiệm, đảo nghiệm, boolean/chuỗi/NaN/vô cực, nghiệm kép không bằng nhau, sai số trong và ngoài ngưỡng.

### 5. `verify(sample)` — `solution/verifier.py`

- Tác dụng: ghép các hàm trên thành bộ kiểm tra một mẫu.
- Input: mẫu toán theo contract hoặc dữ liệu lỗi cần từ chối có kiểm soát.
- Output theo giao diện đã chốt: `{"passed": bool, "reason": str, "solution_type": str_or_null}`.
- PASS: reason = ok. Mã FAIL bám contract: invalid_schema, invalid_coefficients, wrong_status, invalid_roots, wrong_roots.
- solution_type do code tính; null nếu hệ số chưa hợp lệ. Không nuốt lỗi lập trình bất ngờ.

### 6. Các hàm `test_*` — `solution/test_verifier.py`

- Hướng dẫn từng nhóm kiểm tra, không đổ toàn bộ file test một lượt.
- Dùng trường hợp đúng/sai có ý nghĩa, nhất là sai status, nghiệm giả, a = 0, a âm, nghiệm không nguyên và sai số.
- Chọn công cụ kiểm tra phù hợp môi trường hiện có; không tự thêm thư viện khi chưa cần.
- Ghi bằng chứng thực tế vào reports/verifier-checks.md, gồm thử lừa và giới hạn còn tồn tại.

### 7. `parse_json_line(line)` — `solution/filter_data.py`

- Tác dụng: đọc một dòng JSON nghiêm ngặt, từ chối khóa trùng và hằng số không chuẩn.
- Input: chuỗi một dòng.
- Output: đối tượng JSON nếu hợp lệ; báo lỗi dữ liệu được định nghĩa rõ nếu không hợp lệ.
- Thử: JSON đúng, JSON hỏng, văn bản/Markdown thừa, khóa trùng, NaN/Infinity. Quy định rõ dòng rỗng và không bỏ qua âm thầm.

### 8. `check_record(record)` — `solution/filter_data.py`

- Chỉ triển khai sau khi xem file bàn giao thật của Danh và chốt trường ID, vị trí sample/response.
- Tác dụng: lấy mẫu, gọi verify, tạo bản ghi kết quả và giữ nguồn truy vết.
- Input: bản ghi theo giao diện bàn giao đã xác nhận.
- Output: bản ghi gồm ID, dữ liệu gốc hoặc tham chiếu nguồn, sample nếu đọc được, PASS/FAIL/ERROR, reason, solution_type và phiên bản verifier.
- Nếu đầu vào chỉ là mẫu thuần chưa có ID, thỏa thuận bổ sung ID hoặc dùng tên nguồn + số dòng; không tự áp đặt thay đổi cho Danh.

### 9. `filter_file(input_path, output_dir)` — `solution/filter_data.py`

- Tác dụng: đọc từng dòng, gọi các hàm trên, xuất kết quả phân loại.
- Input: đường dẫn file đầu vào và thư mục đầu ra, tách biệt để tránh ghi đè.
- Output: các file valid.jsonl (PASS), invalid.jsonl (FAIL và lý do), errors.jsonl (ERROR); trả số đếm total/pass/fail/error.
- Dòng không đọc được JSON vẫn ghi FAIL với số dòng và nguyên văn để truy vết. Lỗi I/O không cho phép lưu kết quả phải dừng và báo, không giả vờ lọc đủ.
- Đối chiếu total = pass + fail + error. Chưa bỏ trùng: đó là phần Thành.

### 10. `main()` — `solution/filter_data.py`

- Tác dụng: nhận tham số đường dẫn từ dòng lệnh, kiểm tra đường dẫn vào/ra, gọi filter_file và hiển thị số đếm.
- Input: tham số dòng lệnh; không hardcode đường dẫn máy cá nhân.
- Output: file kết quả, thông báo vị trí và số lượng; lỗi vận hành có thông báo rõ.
- Hướng dẫn Toản chạy thử file nhỏ trước khi xử lý toàn bộ dữ liệu Danh bàn giao.

## Bàn giao và tiêu chí hoàn thành

Toản gửi Thành:

- valid.jsonl: PASS, chưa bỏ trùng, có ID truy về nguồn.
- invalid.jsonl: FAIL với lý do; errors.jsonl: lỗi thực thi riêng.
- Số đếm đối chiếu, phiên bản verifier, báo cáo thử nghiệm và giới hạn.
- Lệnh chạy thực tế để kiểm tra lại.

Hoàn thành khi các hàm đã thử, luồng file chạy được, mọi dòng có kết quả truy vết được và Thành đọc được dữ liệu bàn giao. Không tính dữ liệu thử tự tạo vào số liệu LLM thực tế.

## Lượt đầu tiên của agent

Đọc các tài liệu cần thiết và code hiện có. Tóm tắt ngắn phạm vi, sau đó giới thiệu duy nhất hàm `validate_schema(sample)` theo mẫu hướng dẫn. Chưa tự tạo toàn bộ code và chưa chuyển sang hàm thứ hai.
