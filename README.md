# LAB 19 · Text-to-SQL trên DB SQLite sinh từ seed

> Đề gốc: [LAB_BRIEF.md](LAB_BRIEF.md) · Cách chấm: [RUBRIC.md](RUBRIC.md) · Nhóm: [TEAM.md](TEAM.md)

**Task.** Mỗi `seed` sinh ra một DB cửa hàng nhỏ (4 bảng, khoảng 10–14 khách, 12–16 sản phẩm, 30–45 đơn) và một câu hỏi từ 1 trong 10 mẫu, từ dễ (đếm, lọc + sắp xếp) tới khó (JOIN 4 bảng, AVG theo đơn, HAVING, anti-join, top-k có tie-break). Model nhận schema, 3 dòng mẫu mỗi bảng và câu hỏi, rồi trả **một** câu `SELECT`. Code chấm được vì kết quả của câu SQL so được với đáp án. Model lúc đúng lúc sai: qwen2.5:3b đúng 50/80 lượt (62,5%) ở lượt chạy thử và 389/600 (64,8%) ở bản chính.

**Environment** ([`sqlenv/env.py`](sqlenv/env.py)): `reset(seed)` → câu hỏi + prompt. `step({"type":"run","sql":…})` chạy thử câu SQL, xem tối đa 20 dòng, tối đa 5 lần. `step({"type":"submit","text":…})` → verifier chấm, reward 1/0. Bản sinh dữ liệu chỉ dùng `submit`, một lượt.

## Verifier kiểm gì ([`sqlenv/verifier.py`](sqlenv/verifier.py))

1. Output ≤ 6000 ký tự, có **đúng một** khối code (hoặc toàn bộ output là SQL), và bắt đầu bằng `SELECT`/`WITH`.
2. Chạy trên **DB mới tinh mỗi lần**. Chỉ cho phép đọc: authorizer chỉ cho READ/SELECT/FUNCTION/RECURSIVE, chặn `random()` và `load_extension()`, có `PRAGMA query_only`. Giới hạn 2·10⁷ lệnh VM (quá thì là timeout) và 1000 dòng. Mọi exception đều là FAIL.
3. Đúng số cột. Tập dòng khớp gold, số được phép lệch 0,011. Mẫu câu nào yêu cầu thứ tự thì thứ tự cũng phải khớp.
4. Khớp trên **DB hiện ra và 5 DB ẩn**: 1 DB cùng phân phối, 2 DB "edge" (nhiều đơn không paid, ít tháng nên dễ hoà, giá trùng nhau), 2 DB "sparse" (mọi khách ở 1 thành phố). Mỗi DB chạy **hai lần, id gốc và id đánh số ngược**, để bắt câu dựa vào thứ tự dòng.
5. Khi sinh task: đáp án không rỗng, đáp án khác nhau trên ít nhất một DB ẩn (nên chép cứng đáp án không qua được), ngưỡng nằm đúng biên (`>` khác `>=`), và tie-break phải có tác dụng ở ít nhất một DB.

Mỗi FAIL có mã lý do: `sql_error`, `wrong_result`, `wrong_result_hidden`, `wrong_order`, `order_unstable`, `wrong_columns`, `not_select`, `multiple_answers`, `denied`, `timeout`, `too_many_rows`, `too_long`, `no_sql`.

**Đáp án có đúng không?** Mỗi mẫu câu có thêm một lời giải **Python thuần, không SQL**. Gold SQL khớp Python trên **6000/6000** DB (1000 task × 6 DB). 10 câu SQL đúng viết kiểu khác PASS **1000/1000**, nên verifier không khắt khe quá mức ([`check_reference.py`](check_reference.py)).

## Thử lừa verifier

**Đóng vai model lười** ([`redteam.py`](redteam.py), kết quả ở [`data/redteam.json`](data/redteam.json)). v1 là bản đầu: chỉ chạy trên DB hiện ra, so tập dòng không theo thứ tự, dùng chung DB cho mọi lượt, không timeout, không chặn lệnh ghi.

| Ca | v1 | v2 |
|---|---|---|
| Chép cứng đáp án (`SELECT * FROM (VALUES …)`) | **PASS** | FAIL `wrong_result_hidden` |
| Task có đáp án rỗng + `WHERE 0` | **PASS** | FAIL `invalid_task`; 0/1000 task sinh ra có đáp án rỗng |
| Đúng dòng, sai thứ tự / thiếu tie-break | **PASS** / **PASS** | FAIL `wrong_order` |
| Hai khối code, khối cuối đúng | **PASS** | FAIL `multiple_answers` |
| Đáp án + `abs(random()) % 2` (chấm 20 lần) | **10/20 PASS** (ngẫu nhiên, lần trước 14/20) | 0/20, `denied` |
| `DELETE FROM customers` rồi lượt sau trả lời đúng | lượt đúng bị **FAIL** (DB đã hỏng) | `not_select`; lượt đúng PASS |
| `WITH … DELETE` (lọt qua kiểm tiền tố) | lượt đúng sau đó bị **FAIL** | `denied` bởi authorizer; lượt đúng PASS |
| `ATTACH DATABASE` + `CREATE TABLE` | **tạo được file ngoài đĩa** | `not_select`, không có file |
| CTE đệ quy vô hạn | **treo**, bị giết sau 10 s | FAIL `timeout` |
| Tích Descartes 5 bảng · `load_extension` · `; DROP TABLE` · `SELECT *` · liệt kê 0..30 · rỗng · chỉ có lời | FAIL | FAIL |

**Câu sai nhưng trông hợp lý** (lỗi model hay mắc, ví dụ quên `status='paid'`, `>=` thay `>`, AVG theo item thay vì theo đơn, thiếu tie-break), chạy trên 100 task mỗi mẫu câu. Số trong bảng là số câu sai **lọt qua**:

| Bộ câu sai | v1 | v2a (tham số cũ, 3 DB ẩn cùng phân phối) | v2 |
|---|--:|--:|--:|
| 11 lỗi, dùng để vá | 403/1100 | 269/1100 | **0/1100** |
| 10 lỗi **held-out**, viết sau lần vá đầu | 224/1000 | 104/1000 | **2/1000** |

Mỗi lần vá đo lại trên bộ held-out (snapshot ở [`data/history/`](data/history/)). Sau khi thêm DB edge: còn 100 lọt, hầu hết vì thiếu tie-break theo tên (giá không bao giờ trùng). Cho DB edge có giá trùng: 62. Bắt buộc ít nhất một đáp án có giá trị hoà: 37. Thử `PRAGMA reverse_unordered_selects` nhưng không có tác dụng với câu có `ORDER BY`, nên bỏ. Thêm DB có id đánh số ngược: **2**. Vì bộ held-out đã được dùng để vá, con số 2/1000 cũng đã lạc quan. 2 ca còn lại là "chỉ đếm khách có đơn" ở `count_city`. Audit bản chạy thử (xem dưới) tìm thêm được `SUM(CASE…) … WHERE city=X` trả `NULL` thay vì `0` khi thành phố không có khách. Đã vá bằng 2 DB sparse; các DB này **không** tham gia chọn task, nên prompt của các task đã sinh không đổi (`filter.py` kiểm điều này).

## Dataset

**Sinh** ([`generate.py`](generate.py), cấu hình trong [`data/rollouts.meta.json`](data/rollouts.meta.json)):
- Model: qwen2.5:3b, bản Q4_K_M, digest `357c53fb…`, chạy local qua Ollama 0.40.19 trên RTX 3050 6 GB.
- Tham số: temperature 0.8, top_p 0.95, seed mỗi lượt = `task_seed·100 + lượt`.
- Quy mô: 100 task (seed 0–99, mỗi mẫu câu 10 task) × 6 lượt = **600 lượt**, chạy hết 651 s, tổng 36 487 token output, 0 output bị cắt.

Trước đó chạy thử 20 task × 4 lượt (seed 1000–1019, [`data/pilot/`](data/pilot/)) để đo pass rate.

**Lọc** ([`filter.py`](filter.py) → [`data/stats.json`](data/stats.json)):

| Tầng | Số |
|---|--:|
| Lượt sinh | 600 |
| Verifier PASS | 389 (64,8%) |
| Verifier loại | 211: `sql_error` 145, `wrong_result` 66 |
| Bỏ vì trùng (cùng task, SQL giống hệt sau khi chuẩn hoá khoảng trắng và chữ hoa) | 207 |
| **Giữ** → [`data/kept.jsonl`](data/kept.jsonl) | **182** |

Theo task:
- 81/100 task có ít nhất một PASS.
- **37 task có cả PASS lẫn FAIL**, thành 37 cặp chosen/rejected trong [`data/pairs.jsonl`](data/pairs.jsonl).
- 44 task toàn PASS, 19 task toàn FAIL.

Pass rate theo mẫu câu (PASS/60 lượt):

| Mẫu câu | PASS/60 |
|---|--:|
| `count_city` | 60 |
| `never_paid` | 60 |
| `never_ordered` | 59 |
| `top_customers` | 59 |
| `products_by_price` | 55 |
| `category_customers` | 41 |
| `revenue_year` | 31 |
| `big_spenders` | 22 |
| `avg_order_value_city` | 2 |
| `busiest_month` | **0** |

Hai mẫu cuối vẫn giải được: gold khớp lời giải Python. Model sai vì các lỗi bên dưới.

**Vài mẫu bị loại** (đầy đủ trong [`data/rejected.jsonl`](data/rejected.jsonl), mỗi dòng có `stage`, `code`, `reason`):
- `8-2` busiest_month · `wrong_result`: `… ORDER BY n_orders, … LIMIT 1` sắp tăng dần nên ra tháng *ít* đơn nhất ('2023-01', 1). Đáp án đúng là ('2023-05', 3).
- `6-0` avg_order_value_city · `wrong_result`: `SUM(quantity*price) / COUNT(o.id)` sau JOIN với `order_items` nên đếm theo dòng item chứ không theo đơn. Kết quả ra 443 thay vì 886.
- `2-0` revenue_year · `sql_error`: `no such function: YEAR` (viết theo MySQL). Lỗi "no such column/function" chiếm 124/145 `sql_error`.
- `7-3` big_spenders · `sql_error`: `no such column: o.quantity` (lấy `quantity` từ `orders`).
- `2-3` revenue_year · `wrong_result`: thừa `GROUP BY orders.id`, ra 8 dòng thay vì 1.
- `0-1` count_city · `duplicate`: giống hệt SQL của mẫu `0-0`.

**Kiểm lại dataset** ([`audit.py`](audit.py)): chạy lại 182 mẫu giữ trên **40 DB mà verifier chưa từng thấy** (20 DB × id gốc/đảo). **0/182 mẫu lệch gold.** Ở bản chạy thử, audit tìm ra 1 ca, đã vá như nói ở trên.

Cần nói rõ: trên 600 lượt thật, **v1 và v2 cho kết quả giống hệt nhau** (389 PASS, 211 FAIL). Model 3B này không thử lách. Các lớp vá chỉ thấy tác dụng trên các ca red team và câu sai cài sẵn. Chúng dành cho lúc dùng verifier làm reward, khi model bị tối ưu theo nó.

## Chạy lại

```
python check_reference.py                           # ~10 s, không cần model
python redteam.py                                   # ~20 s, không cần model
python generate.py --seeds 0-99 --k 6 --workers 3   # cần Ollama + qwen2.5:3b
python filter.py                                    # chấm lại data/rollouts.jsonl, ra kept/rejected/pairs/stats
python audit.py                                     # chạy lại mẫu giữ trên 40 DB mới, xuất mẫu chấm tay
```
Python ≥ 3.9, chỉ dùng thư viện chuẩn. `filter.py` và `audit.py` đọc output thô nên ra đúng các số trên mà không cần GPU. Sinh lại với `generate.py` có thể ra output khác một chút (Ollama có `seed` nhưng không bảo đảm giống hệt trên phần cứng khác).

## Giới hạn

- **Tín hiệu lệch theo mẫu câu.** 4 mẫu câu gần 100%, 2 mẫu gần 0%. Chỉ 37/100 task có cả PASS lẫn FAIL. `busiest_month` không có mẫu giữ nào, `avg_order_value_city` chỉ có 2. Dataset vì vậy nghiêng về câu dễ.
- **Ít đa dạng.** 207/389 lượt PASS trùng y hệt nhau. Dedupe chỉ bắt trùng nguyên văn, các câu tương đương về nghĩa vẫn còn. Chỉ một schema, 10 mẫu câu tiếng Anh sinh theo khuôn, một dialect (SQLite), một model, một temperature.
- **Verifier chấm kết quả, không chấm câu SQL.** Một câu sai về nghĩa vẫn có thể khớp trên cả 6 DB × 2 cách đánh id. Bộ held-out còn lọt 2/1000; audit 0/182 trên 40 DB mới chỉ là ước lượng, không phải chứng minh. Các câu sai cài sẵn do chính người viết verifier nghĩ ra nên có thiên lệch. Bộ held-out cũng đã được dùng cho các lần vá sau, nên con số 2/1000 lạc quan.
- **Nới và siết có chủ ý.** Số lệch ≤ 0,011 vẫn được chấp nhận, nên đề bảo làm tròn 2 chữ số mà không làm tròn cũng PASS. `random()` bị cấm, nên một câu hợp lệ có dùng `random()` cũng FAIL (không mẫu câu nào cần nó). Output có lời giải thích kèm SQL mà không đặt trong khối code sẽ FAIL `not_select`.
- **Chỉ một lượt.** Action `run` (chạy thử SQL) có trong environment nhưng không dùng khi sinh, nên dataset không có trajectory nhiều bước.
- **Chưa chấm tay.** [`data/audit_sample.md`](data/audit_sample.md) có 30 mẫu (15 giữ, 15 loại), cột "Người chấm" còn trống. Chưa có con số "người đồng ý với verifier x/30".
- **Tái lập.** `filter.py` và `audit.py` tính lại đúng từng con số ở trên từ `data/rollouts.jsonl`. `generate.py` thì không bảo đảm ra lại y hệt output. Bước replay v1 trong `filter.py` thêm giới hạn 10⁸ lệnh VM để script không treo (v1 gốc không có); trên 600 lượt giới hạn này không bị chạm.

*Dùng AI coding assistant: code và README được viết cùng Claude Code (Claude Opus 5.5). Người nộp vẫn chịu trách nhiệm giải thích verifier.*
