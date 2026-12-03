# Team

## Thông tin nhóm

- **Tên nhóm** (TenNhom, không dấu, không khoảng trắng): HuongVeMienNam
- **Tên hiển thị:** Hướng Về Miền Nam
- **Lớp:**  Track3-l3A
- **Repo của bàn:** https://github.com/hoquoctoan1/K5-L34-Track3-Day19-HoQuocToan-2A202603668-Synthetic-Dataset-Lab
- **Thẻ sự cố đã bốc (S1–S8):** 

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên; bàn 3 người thì để trống dòng 4. Vai theo phân công của lab này (`team-plan/README.md`).

| STT | Họ và tên | MSSV | Vai | Trưởng nhóm |
|---|---|---|---|---|
| 1 | Hồ Quốc Toản | 2A202603668 | Xây và chạy khuôn kiểm tra (verifier) |  |
| 2 | Danh |  | Kết nối LLM, sinh và lưu dữ liệu |  |
| 3 | Thành |  | Bỏ trùng, thống kê, hoàn thiện dataset và README |  |
| 4 |  |  |  |  |

Ghi members trong `submission/submission.json` theo dạng `"HoVaTen-MSSV"`, khớp bảng trên.

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## HoQuocToan-2A202603668

### Phần việc phụ trách

Vai: xây và chạy khuôn kiểm tra. Kiểm chứng độc lập đề và nhãn do LLM sinh, tách PASS / FAIL / ERROR, bàn giao kết quả cho Thành.

File:

- `solution/verifier.py`
- `solution/filter_data.py`
- `solution/tests/test_verifier.py`, `solution/tests/test_filter_data.py`, `solution/pytest.ini`
- `solution/reports/verifier-checks.md`
- `solution/data/valid.jsonl`, `invalid.jsonl`, `errors.jsonl`, `filter-summary.json`
- `team-plan/THANH-AGENT-GUIDE.md`

### Đóng góp cụ thể

- Viết verifier `v1` theo `team-plan/DATA-CONTRACT.md`. Verifier tự tính delta bằng số nguyên và nghiệm tham chiếu, so nhãn LLM với sai số 1e-6, trả `passed`, `reason`, `solution_type`.
- Viết bộ lọc `filter_data.py`:
  - Đọc JSON nghiêm ngặt: từ chối JSON hỏng, khóa trùng, NaN/Infinity.
  - Đối chiếu hệ số với `question` (`wrong_equation_coefficients`).
  - Tách PASS / FAIL / ERROR, không ghi đè dữ liệu gốc.
- Viết 55 test tự động, gồm các trường hợp thử lừa verifier: sai status, nghiệm giả, đảo thứ tự, bool thay số, NaN, số quá lớn, a = 0. Ghi kết quả vào báo cáo.
- Chạy bộ lọc trên `raw.jsonl` của Danh: 91 lượt = 50 PASS + 0 FAIL + 41 ERROR.
- Viết hướng dẫn bàn giao cho phần của Thành.

### Bằng chứng

- Commit: `649c319` (verifier, bộ lọc, test, kết quả lọc), `1bd3d93` (gộp vào `main`), `c7a867a` (TEAM.md, hướng dẫn cho Thành).
- Lần chạy: `python filter_data.py data/raw.jsonl data` trên `run-001`, `run-002`, `run-003` → `solution/data/filter-summary.json` (`total=91, pass=50, fail=0, error=41`, verifier `v1`).
- Test: `python -m pytest -v` trong `solution` → 55 passed.
- Báo cáo: `solution/reports/verifier-checks.md`, mục 3–8.

### Exit ticket

- Một điều học được: 
- Một điều còn chưa chắc: 
