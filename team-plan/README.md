# Kế hoạch nhóm — Dataset phương trình bậc hai

## Bắt đầu từ đây

Nhóm xây dataset giải phương trình bậc hai một ẩn. LLM sinh cả đề và nhãn đáp án; code kiểm chứng độc lập, giữ mẫu đạt yêu cầu. Đây là tài liệu phân công, chưa phải code triển khai.

| Thành viên | Vai trò | Hướng dẫn riêng |
|---|---|---|
| Toản | Xây khuôn và bộ kiểm tra | [TOAN.md](TOAN.md) |
| Danh | Kết nối LLM, sinh và lưu dữ liệu | [DANH.md](DANH.md) |
| Thành | Bỏ trùng, thống kê, hoàn thiện sản phẩm | [THANH.md](THANH.md) |

Đọc tiếp [quy định dữ liệu và giao diện chung](DATA-CONTRACT.md) trước khi code. Tên file `TOAN.md` dùng ASCII; người phụ trách là **Toản**.

## Sản phẩm và phạm vi

- Lát cắt chính: LLM sinh phương trình và nhãn → lưu gốc → kiểm tra → lọc → xuất dataset và thống kê.
- Mở rộng đã chọn: phân nhóm, sinh bổ sung để cân đối ba loại nghiệm thực: hai nghiệm phân biệt, nghiệm kép, vô nghiệm.
- Ngoài phạm vi: nghiệm phức, lời giải từng bước, đề bằng lời văn, giao diện web.
- Nộp code, dataset, README. Miễn phí, máy kiểm tra được, số liệu trung thực; không chạy theo kích thước dataset. Tham chiếu [đề bài](../README.md) và [rubric](../RUBRIC.md).

## Luồng dự án

```mermaid
flowchart TD
    A[Cả nhóm đọc và chốt hợp đồng dữ liệu] --> B[Toản xây và thử verifier]
    A --> C[Danh chuẩn bị prompt và kết nối LLM]
    A --> D[Thành chuẩn bị bỏ trùng và thống kê]
    B --> E[Ghép luồng và chạy thử]
    C --> E
    E --> F[LLM sinh đề và nhãn]
    F --> G[Lưu nguyên văn câu trả lời]
    G --> H{Đọc được JSON và đúng phạm vi?}
    H -->|Không| I[FAIL và lý do]
    H -->|Có| J[Code tự tính delta và nghiệm]
    J --> K{Nhãn đúng?}
    K -->|Không| I
    K -->|Có| L{Trùng bộ hệ số?}
    L -->|Có| M[Ghi nhận trùng]
    L -->|Không| N[Giữ vào dataset]
    N --> O[Phân nhóm nghiệm và thống kê]
    D --> O
    I --> O
    M --> O
    O --> P{Còn thời gian và cần bổ sung?}
    P -->|Có| F
    P -->|Không| Q[Rà soát code, dataset, README và nộp]
```

Lỗi gọi model hoặc lỗi chương trình là ERROR, ghi riêng; không xem là đáp án toán sai.

## Kế hoạch 105 phút

| Phút | Toản | Danh | Thành | Mốc |
|---|---|---|---|---|
| 0–15 | Rà quy tắc và ví dụ | Thử truy cập LLM miễn phí | Ghi quyết định, đọc cấu trúc log | Chốt giao diện chung |
| 15–40 | Viết verifier và thử nghiệm | Viết prompt, model, bộ chạy | Viết bỏ trùng, thống kê, khung README | Các phần thử riêng được |
| 40–55 | Thử lừa, sửa verifier | Ghép, chạy thử 10–20 mẫu | Đối chiếu log và số đếm | Luồng đầy đủ chạy được |
| 55–75 | Rà lỗi kiểm tra | Chạy sinh thật | Bỏ trùng, phân nhóm, xem mẫu | Có dataset cơ bản |
| 75–90 | Kiểm chứng mẫu bổ sung | Sinh thêm loại nghiệm còn thiếu | Đo mức cân đối và thống kê lại | Hoàn thành mở rộng nếu đủ thời gian |
| 90–105 | Chốt giới hạn verifier | Chốt dữ liệu và lệnh chạy | Hoàn thiện README và báo cáo | Rà soát và nộp |

README lab ghi khung nộp 12:45–13:00; nhóm căn theo thời gian bắt đầu thực tế và hướng dẫn lớp. Nếu trễ, ưu tiên luồng cơ bản và báo cáo đúng phần chưa hoàn thành.

## Cấu trúc triển khai dự kiến

Tạo `solution/` tại gốc repository khi bắt đầu code. Giữ nguyên README đề bài ở gốc.

```text
solution/
├── task.md                 # Toản: quy định nhiệm vụ gửi cho model
├── verifier.py             # Toản
├── test_verifier.py        # Toản
├── prompt.md               # Danh: hướng dẫn sinh một mẫu
├── model.py                # Danh
├── run.py                  # Danh
├── requirements.txt        # Danh, nhận yêu cầu thư viện từ cả nhóm
├── .env.example            # Danh, không chứa khóa thật
├── dataset.py              # Thành
├── summarize.py            # Thành
├── README.md               # Thành
├── data/
│   ├── raw.jsonl           # Danh: mọi lượt, giữ câu trả lời gốc
│   ├── accepted.jsonl      # Thành: PASS không trùng, dataset cuối
│   └── rejected.jsonl      # Thành: FAIL có lý do
└── reports/
    ├── run-config.json     # Danh: cấu hình lần chạy
    ├── summary.json        # Thành: thống kê tính từ log
    └── verifier-checks.md  # Toản: bằng chứng thử verifier
```

Đây là danh sách file dự kiến, chưa được tạo bởi tài liệu kế hoạch. JSONL lưu một đối tượng JSON trên mỗi dòng.

## Cách phối hợp và bàn giao

1. Mỗi người sửa các file được giao. Muốn đổi hợp đồng hoặc sửa file của người khác thì báo trước.
2. Toản bàn giao verifier và mẫu đúng/sai trước mốc ghép. Danh không cần đợi verifier để thử kết nối LLM. Thành có thể thử thống kê bằng log giả được ghi rõ và lưu riêng.
3. Danh chỉ ghi raw; Thành tạo các file phân loại từ raw để tránh hai người ghi cùng file. Chỉ đọc raw sau khi Danh đóng/flush lô chạy.
4. Thống nhất model, cách truy cập, thời gian chạy và số lượt tối đa ở mốc đầu. Số mẫu phụ thuộc kết quả thử; không phải tiêu chí chấm điểm.
5. Giữ các lần chạy ở thư mục riêng hoặc dùng `run_id` khác nhau. Không trộn dữ liệu thử giả với dữ liệu thật.
6. Không đưa khóa truy cập vào repository. `.env.example` chỉ có tên biến và giá trị mẫu rỗng.
7. Nếu sửa verifier, tăng phiên bản và chấm lại mọi câu trả lời gốc bằng phiên bản đã chốt; tạo lại phân loại và thống kê. Giữ log cũ để truy vết.

## Hoàn thành khi nào?

- Có ít nhất một lần chạy thật xuyên suốt nếu truy cập model hoạt động; nếu không, ghi rõ phần bị chặn, không thay bằng số liệu giả.
- Verifier được thử với đáp án đúng, sai, sai cấu trúc và trường hợp cố tình đánh lừa.
- Dataset chỉ chứa PASS không trùng theo quy tắc đã chốt; mỗi mẫu truy lại được về raw.
- Thống kê tính lại được theo các công thức trong DATA-CONTRACT.md.
- README nêu cách chạy, model/cấu hình, quy tắc chấm, thử lừa, số liệu, giới hạn và phần chưa hoàn thành.
- Hướng mở rộng có thống kê theo ba loại nghiệm. Mục tiêu gần cân bằng, không ép số lượng bằng cách sửa nhãn hoặc bịa mẫu.
