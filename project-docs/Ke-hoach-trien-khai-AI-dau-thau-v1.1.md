# Kế hoạch triển khai AI đấu thầu thiết bị y tế — v1.1

01/12/2026 · @KIEN DAO

> v1.3 (02/12/2026): (a) **tra cứu và tải trên muasamcong đi qua trình duyệt, trang công khai, không cần đăng nhập**; bỏ lớp bọc API ẩn của `msc` (0.3) và dịch vụ token (0.4) vì `msc` lách chặn bot của cổng (Chrome ẩn giả User-Agent, dùng lại token reCAPTCHA); 0.11 xong không cần HAR (E-HSMT là 1 PDF + Excel phạm vi cung cấp). (b) **Tạm chưa dùng API key**. Việc cần LLM (đọc HSMT, trích yêu cầu, rà soát) chạy trong phiên Claude Code/Desktop theo gói đăng ký của người dùng, dưới dạng skill gọi công cụ MCP `sidecar-doc`; lõi Python chỉ làm việc tất định. Lớp gọi API (`bid_core/llm.py`) và log chi phí theo HSMT hoãn đến khi build ứng dụng chạy độc lập (giai đoạn 5) hoặc khi cần chạy golden set tự động hàng loạt. Golden set tạm chạy bằng skill trong phiên Claude Code, ghi model và phiên bản prompt vào kết quả.
>
> v1.2 (01/12/2026, chiều): (1) parser và bộ cờ ban đầu dựa trên `project-docs/boc-tach-hsmt` (`split_ehsmt.py` + quy chuẩn chia 6 chunk, 8 bộ lọc kiểm toán, `TSKT_SO_SANH.xlsx`); (2) schema v0.2 khớp quy chuẩn đó; (3) **bảng cấu hình chào làm ngay từ giai đoạn 1** (1.18, 1.19), thư viện đầy đủ và so sánh tự động vẫn ở giai đoạn 2; (4) thêm checklist nộp thầu 3 tầng (1.17).
>
> v1.1 (01/12/2026): áp góp ý trong `Ban-sua-plan-AI-dau-thau-du-thao-2026-11-30.md` (xem mục cuối "Góp ý đã áp và chưa áp"); thêm hạng mục tải HSMT và chuẩn bị gói nộp HSDT dựa trên báo cáo VNeGP Client Agent (0.11, 1.15, 3.5). Cập nhật cùng ngày: **đã chốt** giới hạn không tự upload, không tự ký; dùng bảng tính gán nhãn `Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx`; chốt 5 câu đầu (chế độ B, nhân lực, HSMT, dữ liệu năng lực dạng scan, ngân sách API 200 USD/tháng); MVP chỉ xử lý kỹ thuật đạt/không đạt, chấm điểm kỹ thuật dời sau cổng 3; golden set không đòi bản scan. Bản v1.0 (30/11/2026) giữ nguyên ở file `Kế hoạch triển khai AI đấu thầu thiết bị y tế.md`.

## Tóm tắt

Kế hoạch chia làm 6 giai đoạn, tổng khoảng 26–30 tuần (bắt đầu tuần 30/11/2026). Giai đoạn 1 tách đôi: **MVP dùng được ở cuối 1a (khoảng 24/01/2027)**, nhận HSMT thiết bị y tế thật và xuất bảng yêu cầu nguyên tử có `quote`, bảng thông số và bảng đáp ứng nháp; **1b (đến 21/02/2027)** thêm cờ pháp lý, lọc sơ bộ nên dự thầu, xử lý HSMT sửa đổi và đo cổng giai đoạn 1 trên 10 HSMT. Mỗi giai đoạn chỉ mở khi cổng trước đó đạt số đo.

Căn cứ: spec v2.10 và các đối chiếu đã làm với law-wiki-bidding-v2 (commit `9fff129`), skill `msc` (commit `3f695c2`), ProposalLLM và báo cáo VNeGP Client Agent (01/12/2026).

**Giả định (đổi giả định nào thì kế hoạch đổi theo):**

1. Làm **chế độ B (nhà thầu)** trước; chế độ A và C để sau giai đoạn 3. **Đã chốt 01/12/2026.**
2. Gói thầu: thiết bị y tế, đấu thầu rộng rãi qua mạng, một giai đoạn một túi.
3. Nhân lực: một người phát triển làm cùng Claude Code khoảng 20–25 giờ/tuần, cộng bạn khoảng 4–6 giờ/tuần để gán nhãn và duyệt. **Đã chốt theo đề xuất 01/12/2026**; thời lượng từng hạng mục vẫn là ước lượng.
4. Chạy cục bộ. **Từ v1.3: tạm chưa dùng API key**, mọi việc cần LLM chạy trong phiên Claude Code theo gói đăng ký (skill + MCP); phần dưới đây áp dụng khi bật lại API. Gọi Claude API bằng API Key; chỉ dữ liệu đã ẩn danh mới gửi lên API. **Ngân sách API: 200 USD/tháng** (chốt 01/12/2026); đọc sâu, hỏi đáp tương tác dùng Claude Code/Desktop theo gói sẵn có, còn các lượt chạy ngầm và chạy golden set lặp lại đi qua API.
5. Đến hết 1a, file HSMT do bạn đưa vào. Tự tải HSMT qua phiên đăng nhập của bạn làm ở 1b (1.15) nếu khảo sát 0.11 cho thấy khả thi. **Đã chốt (01/12/2026): hệ thống không tự upload, không tự nộp và không tự ký HSDT** ở bất kỳ giai đoạn nào; người dùng tự upload, cắm token, nhập PIN và ký trên cổng.

**Ngoài phạm vi MVP:** chấm điểm kỹ thuật, OCR HSMT bản scan, soạn trọn bộ HSDT, chế độ A và C, ứng dụng desktop, wiki bài học, GraphRAG, upload HSDT lên cổng.

## Lộ trình tổng thể

Giai đoạn 1b có Tết Nguyên đán (06/02/2027). Giai đoạn 4 chạy song song từ khi có gói thật đầu tiên.

| Giai đoạn | Tuần (dự kiến) | Mục tiêu | Cổng để sang giai đoạn sau |
| --- | --- | --- | --- |
| 0. Khung lõi và nguồn sẵn có | T1–T3 (30/11 – 20/12/2026) | Repo, lõi Python + MCP, gắn `msc` và law-wiki, tách Điều, schema, golden set ban đầu, baseline làm tay, khảo sát tải HSMT | Gọi được `msc_*`, `law_*` từ Claude Code và CLI; trích đúng 20/20 Điều mẫu; có 3 HSMT đã gán nhãn; có baseline thời gian làm tay |
| 1a. MVP dùng được | T4–T8 (21/12/2026 – 24/01/2027) | Parser, trích yêu cầu, kiểm `quote`, kiểm độ phủ, phương pháp đánh giá, bảng thông số, bảng đáp ứng nháp | Đưa 1 HSMT thật vào, nhận bảng yêu cầu + `quote` + bảng đáp ứng nháp mà không phải nhập lại yêu cầu |
| 1b. Hoàn thiện giai đoạn 1 | T9–T12 (25/01 – 21/02/2027) | Cờ pháp lý có mức độ, kho năng lực tối thiểu, lọc sơ bộ, nhật ký đối chiếu, HSMT sửa đổi, duyệt qua XLSX, tải HSMT | Cổng giai đoạn 1 (bảng dưới) trên 10 HSMT |
| 2. Cấu hình chào và rà soát | T13–T20 (22/2 – 18/4/2027) | Thư viện 10–20 cấu hình chuẩn, chế độ B đầy đủ, kiểm số lưu hành, rà soát HSDT (Luồng 3) | Dùng thật trên 2 gói nộp thật; recall bắt buộc ≥ 99%; không lỗi loại nào mà hệ thống bỏ qua |
| 3. Lập HSDT | T21–T26 (19/4 – 30/5/2027) | Kho năng lực đầy đủ, ánh xạ yêu cầu → bằng chứng, dữ liệu nhập webform, gói nộp đã kiểm | Thời gian lập bảng đáp ứng và hồ sơ kỹ thuật giảm ≥ 50% so với baseline trên 2 gói |
| 4. Vòng học (PDCA) | Song song từ T8 | Nhật ký đối chiếu, nạp kết quả từ `msc`, mở rộng golden set | Chạy lại golden set mỗi lần sửa prompt, luật hoặc khi có văn bản mới |
| 5. Ứng dụng `eliteDesk` | Từ T27 (31/5/2027), chỉ khi qua cổng 3 | Giao diện mỏng: duyệt bảng đáp ứng, khóa cấu hình, hồ sơ năng lực, hàng đợi gói | Có người dùng thật cần thao tác trên giao diện |

### Cổng đo theo giai đoạn

| Chỉ số | Cuối 1a (MVP) | Cuối 1b (cổng 1) | Cuối giai đoạn 2 |
| --- | --- | --- | --- |
| Recall yêu cầu bắt buộc, riêng bước LLM | Đo, chưa đặt ngưỡng | ≥ 95% | ≥ 99% |
| Recall yêu cầu bắt buộc, sau LLM + kiểm độ phủ + hàng đợi duyệt (không có yêu cầu nào lọt mà không ai thấy) | Đo | ≥ 99% | 100% trên golden set |
| Recall điều kiện loại trừ và thông số kỹ thuật cốt lõi, riêng bước LLM | Đo | ≥ 98% | ≥ 99% |
| Dòng thông số trích sai | ≤ 5% | ≤ 3% | ≤ 3% |
| Dòng có `quote` khớp nguồn tự động | ≥ 95% | ≥ 98% | ≥ 99% |
| Dòng `quote` không khớp mà không bị đưa vào `needs_review` | 0 | 0 | 0 |
| Cờ pháp lý sai trên mỗi HSMT | — | ≤ 2 | ≤ 1 |

Hai dòng có ngưỡng 0 là bất biến, không hạ: hệ thống được phép chưa kiểm được, nhưng không được trình một dòng chưa kiểm như đã kiểm.

## Giai đoạn 0: khung lõi và nguồn sẵn có (T1–T3)

| Mã | Hạng mục | Phụ thuộc | Đầu ra | Xong khi |
| --- | --- | --- | --- | --- |
| 0.1 | Dựng repo `bid-assistant` theo mục 12.1 spec; submodule `phongsun01/msc` và `law-wiki-bidding-v2`, ghim commit; `CLAUDE.md` | — | Repo, `SKILL.md` khung, CI chạy lint và test | Clone mới chạy được test rỗng |
| 0.2 | **Lõi Python thuần** `bid_core/` (chạy bằng CLI và pytest, không cần Claude Code) + **MCP server mỏng** bọc lõi; lớp gọi LLM mỏng (**hoãn từ v1.3**: LLM chạy trong phiên Claude Code; khi bật API thì ghim model và phiên bản prompt, log token và chi phí theo HSMT; log không ghi token) | 0.1 | `bid_core/`, `mcp/server.py` (`bid_core/llm.py` hoãn) | Claude Code liệt kê được công cụ; cùng hàm chạy được bằng CLI |
| 0.3 | Nhóm `msc_*` (**v1.3: qua trình duyệt**): skill đọc trang TBMT, biên bản mở thầu, KQLCNT, giá trên trang công khai; `msc_luu_tra_cuu` lưu kèm URL + thời điểm; `msc_watchlist` | 0.2 | Quy trình `references/tra-cuu-muasamcong.md` + công cụ lưu; thử trên 5 mã IB/PL mẫu | Trả đúng thông tin gói, biên bản mở thầu, kết quả; dừng và báo khi gặp reCAPTCHA |
| 0.4 | (**v1.3: bỏ**, không chạy dịch vụ token của `msc`) Sửa an toàn token: `msc_token_service` chạy `127.0.0.1` hoặc có khóa. **Dùng patch tạm trong `bid-assistant` ngay**; PR vào repo `msc` chỉ để upstream | — | Patch + PR | Không còn endpoint token mở ra mạng trên máy chạy hệ thống |
| 0.5 | Tách Điều cho NĐ 214/2025, NĐ 349/2026, TT 79/2025, TT 134/2026; **làm thử 20 Điều mẫu trước rồi mới tách hết**; sinh anchor Điều/khoản; quan hệ "NĐ 349 sửa Điều X NĐ 214" | 0.1 | Chỉ mục `{văn bản, Điều, khoản} → vị trí, status` | 20 Điều mẫu tra đúng (gồm Điều 79 đã sửa, Điều 26 chưa sửa), sau đó tách hết |
| 0.6 | Nhóm `law_*`: `law_get_article`, `law_check_status` (đọc trực tiếp, không qua RAG) | 0.5 | Công cụ MCP | Trả nguyên văn + trạng thái + văn bản sửa đổi |
| 0.7 | Sửa 3 lỗi dữ liệu law-wiki; patch tạm trong `bid-assistant` nếu PR chưa được merge | 0.5 | Patch + PR | `lint.py` qua |
| 0.8 | Tra nguyên văn NĐ 98/2021 và văn bản sửa (NĐ 07/2023, NĐ 04/2025), TT 14/2023/TT-BYT, Luật 91/2025; nhập nhánh chuyên ngành theo chuẩn law-wiki | — | `documents/` chuyên ngành | Điều 4, 21 NĐ 98 và điều khoản công khai giá có nguyên văn và trạng thái |
| 0.9 | Schema: kết quả trích HSMT (`source_span`, `quote`, `trang_thai_bang_chung`), dòng cấu hình, thông số, bảng đáp ứng, cờ pháp lý (thêm trường `muc_do`) | — | JSON Schema + SQLite DDL | Bạn duyệt schema bảng đáp ứng |
| 0.10 | Golden set ban đầu: 3 HSMT thật, đa dạng (khác nhóm thiết bị, khác phương pháp giá: giá thấp nhất và giá đánh giá); cách gán nhãn ở mục Golden set | 0.9 | `eval/golden/`, `Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx` | Mỗi HSMT có danh sách yêu cầu bắt buộc đã duyệt |
| 0.11 | **Mới — khảo sát tải HSMT:** bạn tải tay 2–3 bộ E-HSMT trên muasamcong trong khi ghi lại network (HAR từ DevTools); xác định file đi qua API của cổng hay qua VNeGP Client Agent (`127.0.0.1:1234`, thư mục `DOWNLOAD\`); đọc điều khoản sử dụng của cổng | — | Ghi chú khảo sát, HAR đã xóa token | Biết đường tải và quyết định làm 1.15 theo cách nào (hoặc không làm) |
| 0.12 | **Mới — baseline làm tay:** bạn làm tay 1 HSMT, ghi thời gian từng bước, bước nào lâu nhất, lỗi hay gặp | — | Sheet `Do-thoi-gian-lam-tay` | Có số để đo cổng giai đoạn 3 |

Hạng mục 0.4, 0.8, 0.9, 0.11, 0.12 không phụ thuộc nhau nên chạy song song từ tuần đầu.

## Giai đoạn 1a: MVP dùng được (T4–T8)

| Mã | Hạng mục | Phụ thuộc | Xong khi |
| --- | --- | --- | --- |
| 1.1 | Parser: **chuyển `project-docs/boc-tach-hsmt/split_ehsmt.py` vào `bid_core`** (đã chạy thử trên IB2600622367: PDF 160 trang → 6 chunk, 9 cảnh báo, 132 dòng TSKT thô). Bổ sung: gán `block_id` ổn định, chuẩn hóa NFC, lưu offset cho bước kiểm `quote`, test hồi quy trên 4 HSMT; DOCX đọc bằng python-docx như script | 0.9 | 4 HSMT đã có chạy hết, đúng bản đồ trang và đủ file đính kèm (kể cả `.rar` của IB2600610309); bảng thông số giữ đúng hàng, cột. PDF không có lớp chữ thì báo "cần OCR" |
| 1.2 | Trích yêu cầu bằng LLM đọc toàn văn từng phần → JSON theo schema; mỗi yêu cầu một dòng, có `block_id + quote`; prompt caching | 1.1 | Chạy được trên 3 HSMT golden |
| 1.3 | Kiểm `quote` bằng code (chuẩn hóa, khớp mờ ≥ 0,95, lưu offset); dưới ngưỡng → `needs_review` | 1.2 | 100% dòng được kiểm; tỷ lệ `needs_review` được báo cáo |
| 1.4 | Kiểm độ phủ tất định: câu có từ khóa bắt buộc hoặc toán tử số mà chưa gắn yêu cầu nào → hàng đợi duyệt; **dùng thêm các dòng TSKT do regex của script bóc ra làm lưới đối chiếu** với kết quả LLM | 1.2 | Trên golden set không yêu cầu bắt buộc nào lọt qua cả LLM lẫn bước này |
| 1.5 | Nhận diện hình thức, phương thức, phương pháp giá (giá thấp nhất / giá đánh giá) và cách đánh giá kỹ thuật; cờ nếu dùng phương pháp bị loại. **MVP chỉ xử lý kỹ thuật đạt/không đạt**: gặp HSMT chấm điểm kỹ thuật thì báo "ngoài phạm vi, làm tay phần chấm điểm" | 1.2 | Đúng trên 3/3 HSMT golden |
| 1.6 | Trích bảng cấu hình và thông số `{tham số, toán tử, giá trị, đơn vị, điều kiện đo, loại tiêu chí}`; chuẩn hóa đơn vị bằng `pint` + bảng đơn vị y tế | 1.2 | Dòng thông số trích sai ≤ 5% |
| 1.8 | Bảng đáp ứng nháp: HSMT có mẫu (ví dụ Mẫu 21C) thì xuất đúng mẫu; không có thì xuất **`TSKT_SO_SANH.xlsx`** theo quy chuẩn (sheet Checklist_NopThau, Audit_LamRo_HSMT, TSKT_SoSanh 12 cột); kiểm giới hạn 30% "chấp nhận được" | 1.5, 1.6 | Bạn dùng được bảng mà không phải nhập lại yêu cầu |

## Giai đoạn 1b: hoàn thiện giai đoạn 1 (T9–T12)

| Mã | Hạng mục | Phụ thuộc | Xong khi |
| --- | --- | --- | --- |
| 1.7 | Cờ pháp lý và kiểm toán khi đọc HSMT, mỗi cờ có mức (chặn / cần xem / tham khảo) và nội dung dự kiến hỏi làm rõ. **Bộ luật ban đầu là 8 bộ lọc của quy chuẩn bóc tách** (bảo đảm dự thầu < 50 triệu vs E-BDL 10.8, Mẫu 04A theo TT 134/2026, hồ sơ ngoài webform, xuất xứ, Mẫu 01E vs báo giá ẩn, chi phí ẩn hợp đồng trọn gói, hạn chế cạnh tranh, lệch cấu trúc tiêu chuẩn) cộng nhãn hiệu cụ thể, "tương đương" thiếu nội hàm. Mỗi căn cứ mà script ghi phải được `law_*` đối chiếu nguyên văn trước khi hiện; kèm bộ ví dụ đúng/sai do bạn soạn | 0.6, 1.2 | HSMT mẫu có lỗi cài sẵn: bắt đủ, cờ sai ≤ 2 trên mỗi HSMT; 100% căn cứ hiện ra đã qua `law_*` |
| 1.9 | Kho năng lực tối thiểu (SQLite): pháp nhân, doanh thu 3 năm, hợp đồng tương tự, chứng chỉ, bảo lãnh. **Hồ sơ năng lực là bản scan (bạn gửi sau):** OCR (chọn giữa Tesseract `vie`, PaddleOCR và mô hình thị giác; đây là chỗ duy nhất cần OCR ở giai đoạn 1) + LLM trích vào mẫu Excel có kiểm định dạng, bạn xác nhận từng dòng; file gốc giữ ở `data/` kèm mã băm làm bằng chứng. Thông tin cá nhân trong scan được che trước khi gửi API | 0.9, 1.1 | Dữ liệu thật đã nhập và bạn xác nhận |
| 1.10 | Rules engine (JSONLogic hoặc CEL) + lọc sơ bộ nên dự thầu | 1.2, 1.9 | Đạt/Không đạt/Thiếu dữ liệu khớp đánh giá tay trên 10 gói |
| 1.11 | Nhật ký đối chiếu theo tiêu chí (chỉ ghi thêm), đánh dấu kiểm lại khi bằng chứng đổi | 1.8, 1.10 | Sửa một file bằng chứng thì kết luận liên quan chuyển "cần kiểm lại" |
| 1.12 | Skill `hsmt-analyze` + artifact checklist và bảng đáp ứng (dữ liệu giả) | 1.8 | Chạy trọn luồng bằng một lệnh |
| 1.13 | Mở rộng golden set lên 10 HSMT và đo cổng 1 | 1.1–1.16 | Đạt bảng cổng đo |
| 1.14 | **Mới — HSMT sửa đổi, văn bản làm rõ:** nạp phiên bản mới, so khác biệt theo `block_id`, đánh dấu lại yêu cầu và dòng đáp ứng bị ảnh hưởng | 1.3, 1.11 | Trên 2 bộ HSMT có sửa đổi, mọi yêu cầu đổi đều được đánh dấu |
| 1.15 | **Mới — tải HSMT** (v1.3: agent bấm tải trên trình duyệt, `msc_hsmt_import` kiểm và lưu; xem `references/tai-hsmt.md`). Mô tả cũ: tải file E-HSMT của một mã IB qua phiên đăng nhập của bạn (Playwright, cùng cơ chế `msc` đang dùng), hoặc lấy file bạn vừa tải từ thư mục `DOWNLOAD\` của agent; lưu kèm mã băm và ngày tải; không gọi API agent | 0.3, 0.11 | Tải đúng bộ file của 5 mã IB mẫu; báo rõ khi phiên hết hạn |
| 1.16 | **Mới — duyệt qua XLSX hai chiều:** xuất hàng đợi `needs_review` và bảng đáp ứng ra XLSX, bạn sửa, script nhập lại và ghi vào nhật ký (ai sửa, sửa gì, lý do) | 1.3, 1.8 | Phản hồi của bạn trên 3 HSMT về được SQLite mà không ai nhập tay |

LightRAG chưa cần ở giai đoạn 1: Luồng 1 không dùng RAG, tra luật đi thẳng vào file Điều.

| 1.17 | **Mới — checklist nộp thầu 3 tầng** (A nộp trước đóng thầu, B đối chiếu và ký hợp đồng, C lỗi loại thẳng) sinh từ yêu cầu đã trích, theo quy chuẩn bóc tách; có người phụ trách, trạng thái, hạn | 1.2, 1.7 | Trên 3 HSMT golden, bạn không phải thêm mục nào thuộc tầng C |
| 1.18 | **Mới — cấu hình chào tối thiểu (dời từ 2.5 lên theo chốt 01/12/2026):** dựng cây cấu hình chào cho một phần/lô từ catalogue bạn gửi (LLM đề xuất, bạn xác nhận từng dòng), liên kết từng dòng với yêu cầu HSMT, điền cột "Đề xuất chào" của TSKT_SoSanh, khóa phiên bản bằng mã băm; so sánh thông số lúc này do bạn chấm, code chỉ kiểm thiếu dòng và thiếu bằng chứng | 0.9, 1.6, 1.8 | Khóa được cấu hình chào thật cho 2 phần (X-quang di động, monitor 5 thông số của IB2600622367) |
| 1.19 | **Mới — bắt đầu thư viện cấu hình chuẩn hãng** (một phần của 2.1): số hóa cấu hình của các model bạn hay chào cho các nhóm thiết bị trong 4 HSMT đã có | 1.18 | 3–5 model đạt trạng thái "đã xác nhận với catalogue hiện hành" |

Rủi ro tiến độ: 1.17–1.19 làm 1b nặng thêm khoảng 2 tuần công. Nếu đến T11 chưa xong, 1.19 chuyển về giai đoạn 2; cổng giai đoạn 1 không đổi.

## Giai đoạn 2: cấu hình chào (chế độ B) và rà soát HSDT (T13–T20)

| Mã | Hạng mục | Phụ thuộc | Xong khi |
| --- | --- | --- | --- |
| 2.1 | Số hóa đủ 10–20 cấu hình chuẩn hãng vào `dong_cau_hinh` giai đoạn `chuan_hang` (tiếp nối 1.19; LLM đề xuất, bạn xác nhận), kèm ngày cập nhật và phiên bản model | 1.19 | Các cấu hình "đã xác nhận với catalogue hiện hành" |
| 2.2 | Thư viện đoạn catalogue tái sử dụng: mỗi đoạn có file, trang, model | 2.1 | Mỗi thông số ở 2.1 có đoạn bằng chứng hoặc "chưa có" |
| 2.3 | Luật phụ thuộc thành phần `phu_kien_bat_buoc.yaml` | 2.1 | Bạn duyệt từng nhóm |
| 2.4 | `compare_config`: so thông số theo toán tử và điều kiện đo | 1.6, 2.1 | Đúng 100% trên bộ ca kiểm thử của bạn |
| 2.5 | `build_config` chế độ B đầy đủ (nâng cấp từ 1.18): lọc cứng ứng viên từ thư viện, dựng từ chuẩn hãng, `delta`, báo thiếu phụ kiện theo 2.3, đối chiếu danh mục với bảng giá | 2.3, 2.4, 1.18 | Dựng tự động được cấu hình chào cho một gói thật, bạn chỉ sửa ngoại lệ |
| 2.6 | Bảng đáp ứng đầy đủ: giá trị chào và bằng chứng từ 2.2; không có thì "chưa có bằng chứng" | 2.2, 2.5 | Không còn ô bằng chứng trống mà không có trạng thái |
| 2.7 | `check_registration`: phân loại A/B/C/D, số lưu hành đúng model, chủ sở hữu, hiệu lực theo ngày đóng thầu; cờ công khai giá. **Nếu 0.8 chưa xong thì chạy ngay ở chế độ "cờ cần kiểm tay"**, nâng dần khi có nguyên văn | 0.8 | Kiểm đúng trên các model ở 2.1 |
| 2.8 | Luật ưu đãi (Điều 5–10 NĐ 214/2025); ΔG khi HSMT dùng giá đánh giá | 1.5 | Tính đúng trên 3 ví dụ của bạn |
| 2.9 | Luồng 3 rà soát: nhất quán chéo (model, số lượng giữa bảng cấu hình, bảng giá, catalogue, webform), file đọc được, đúng phần mở rộng và MIME cổng chấp nhận, chữ ký số, bảo đảm dự thầu | 2.6 | Bắt 100% lỗi cài sẵn trong 3 HSDT mẫu |
| 2.10 | Phép thử truy xuất: FTS5 + embedding so với LightRAG `naive`/`mix` | 1.13 | Có số đo để quyết định dùng LightRAG hay không |
| 2.11 | Chạy thật trên 2 gói nộp thật, ghi bẫy gặp phải | 2.1–2.9 | Đạt cổng 2 |

## Giai đoạn 3 đến 5

**Giai đoạn 3: lập HSDT (T21–T26)**

1. Kho năng lực đầy đủ (nhân sự ẩn danh khi gửi API, thiết bị, bảo lãnh, bằng chứng có mã băm); đối chiếu với dữ liệu đã khai trên Hệ thống mạng đấu thầu quốc gia.
2. Ánh xạ yêu cầu → bằng chứng, gợi ý hợp đồng tương tự; báo cáo khoảng trống có cột "khắc phục được qua làm rõ?" (Điều 30 NĐ 214/2025).
3. Xuất dữ liệu nhập webform E-HSDT và danh mục file đính kèm; thuyết minh kỹ thuật ghép từ thư viện đoạn catalogue.
4. Skill `hsdt-draft`, `tbyt-config`; artifact ma trận yêu cầu → bằng chứng.
5. **Mới — `msc_hsdt_prepare` (gói nộp đã kiểm, không upload):** thư mục nộp theo danh mục webform, tên file chuẩn, kiểm phần mở rộng và MIME theo danh sách cổng chấp nhận, kích thước, file mở được, PDF đã ký hay chưa, mã băm từng file khớp phiên bản cấu hình đã khóa; xuất checklist để bạn tự upload và ký trên cổng. Không upload (đã chốt 01/12/2026). Hỗ trợ điền sẵn file vào trang upload bằng trình duyệt, dừng trước bước ký, chỉ xét lại sau giai đoạn 3 nếu bạn yêu cầu và đã có ý kiến pháp lý (spec mục 3.0.1).

**Giai đoạn 4: vòng học (song song từ T8)**

1. Nạp biên bản mở thầu và kết quả (đọc qua trình duyệt, `msc_luu_tra_cuu`) cho mọi gói đã chạy.
2. Bảng chỉ số: recall, tỷ lệ AI bị sửa, thời gian so với baseline 0.12, lỗi bắt được trước khi nộp. Nguồn phản hồi là nhật ký từ 1.16.
3. Chạy lại golden set tự động khi sửa prompt, luật, hoặc khi law-wiki có văn bản mới.

**Sau cổng 3: chấm điểm kỹ thuật (dời theo chốt 01/12/2026)**

Nhận diện thang điểm trong HSMT, tính điểm thử bằng code theo đúng thang, cảnh báo tiêu chí cơ bản phải đạt dù chấm điểm, ghi vào bảng đáp ứng cột điểm. Chỉ lập kế hoạch chi tiết khi gặp đủ HSMT chấm điểm để làm golden set.

**Giai đoạn 5: ứng dụng `eliteDesk` (từ T27)**

Chỉ bắt đầu khi qua cổng 3 và có người dùng thật cần giao diện. Phạm vi: duyệt bảng đáp ứng, khóa cấu hình, hồ sơ năng lực, hàng đợi gói, gọi lõi qua MCP. Chế độ A và C cũng xét ở thời điểm này; chế độ C chỉ chạy cục bộ.

## Golden set và cách đo

- **Thành phần:** 3 HSMT ở giai đoạn 0, 10 HSMT cuối 1b, đa dạng nhóm thiết bị (nội soi, gây mê, máy thở, xét nghiệm, chẩn đoán hình ảnh), DOCX hoặc PDF có lớp chữ, kỹ thuật đạt/không đạt, ít nhất 2 HSMT dùng giá đánh giá. Bản scan và HSMT chấm điểm kỹ thuật chưa cần (chốt 01/12/2026); khi bạn tìm được bản scan thì thêm vào để đo OCR. **Không chọn các bản đẹp nhất.**
- **Gán nhãn (LLM trích trước, bạn duyệt):**
  - Dùng **model hoặc prompt khác** với bản đang được đo để trích nháp, tránh golden set mang đúng lỗi của hệ thống.
  - Bạn duyệt/sửa trên bảng tính; mỗi dòng sửa ghi độ tin cậy và lý do. **Bạn vẫn đọc lướt toàn văn phần yêu cầu kỹ thuật và tiêu chuẩn đánh giá để thêm yêu cầu bị sót**; dòng "bạn thêm" là tín hiệu recall quan trọng nhất.
  - Với **1 trong 3 HSMT đầu**, bạn lập danh sách yêu cầu bắt buộc **trước khi xem bản LLM**, để đo xem cách gán nhãn có LLM trước có làm sót yêu cầu không. Nếu chênh lệch lớn thì quay về gán nhãn độc lập cho phần yêu cầu bắt buộc.
  - Ước lượng 1–1,5 giờ mỗi HSMT (bản dự thảo góp ý ước 45–60 phút; giữ mức thận trọng cho đến khi đo ở 3 HSMT đầu).
- **Chỉ số:** như bảng cổng đo; cộng thời gian chạy và chi phí API mỗi HSMT.
- **Cách chạy:** `eval/run.py` so kết quả với nhãn, ghi lịch sử điểm theo commit.
- **Dữ liệu:** HSMT công khai dùng được; HSDT và hồ sơ năng lực chỉ nằm trong `data/`.

### HSMT đã có (rà nhanh 01/12/2026, chưa gán nhãn)

| Mã | Chủ đầu tư | Nội dung | Phương pháp | Định dạng | Gợi ý dùng |
| --- | --- | --- | --- | --- | --- |
| IB2600622133 | Sư đoàn 320 / Quân đoàn 34 | Máy siêu âm xách tay màu, hai đầu dò; hợp đồng trọn gói | **Giá đánh giá**; kỹ thuật đạt/không đạt | PDF webform 148 trang (có lớp chữ) + 3 DOCX | Golden set #1 (bộ duy nhất dùng giá đánh giá) |
| IB2600622367 | BV Bưu Điện | 2 phần: máy X-quang di động; monitor 5 thông số | Giá thấp nhất; đạt/không đạt | PDF 160 trang + 2 DOCX | Golden set #2 (thiết bị thuần, 2 phần) |
| IB2600617857 | BV Phùng Chí Kiên | Vật tư xét nghiệm, thiết bị y tế (chủ yếu vật tư tiêu hao) | Giá thấp nhất; đạt/không đạt | PDF 165 trang + 2 PDF đính kèm (WPS, có lớp chữ) | Golden set #3, ưu tiên phần thiết bị |
| IB2600610309 | BV Ung bướu Nghệ An | Hóa chất, vật tư xét nghiệm cho máy sinh hóa AU680 (Beckman Coulter), khoảng 200 phần | Giá thấp nhất; đạt/không đạt | PDF 842 trang + Chương V dạng `.rar` (chưa mở được ở đây) + DOCX | Dùng một số phần để thử cờ nhãn hiệu cụ thể; quá lớn để gán nhãn trọn |

Khoảng trống so với yêu cầu golden set: mới 2 bộ thiết bị thuần và 1 bộ giá đánh giá. Khi gom đủ 10 bộ, ưu tiên thêm thiết bị thuần ở các nhóm khác và thêm 1 bộ giá đánh giá.

## Rủi ro có thể chặn kế hoạch

| Rủi ro | Ảnh hưởng | Cách xử lý |
| --- | --- | --- |
| Không đủ HSMT thật hoặc thời gian gán nhãn | Không đo được cổng | Gửi 3 HSMT ngay tuần 1; LLM trích trước để giảm giờ gán nhãn; lấy thêm HSMT qua 1.15 |
| Gán nhãn có LLM trước làm golden set thiếu đúng chỗ LLM thiếu | Recall đo được cao hơn thực tế | Model/prompt khác để trích nháp; 1 HSMT gán nhãn độc lập để so |
| 1a chỉ có 5 tuần, trùng nghỉ lễ cuối năm | MVP trễ | Nếu cuối T7 chưa xong 1.6 thì MVP chỉ gồm 1.1–1.5 + 1.8, 1.6 chuyển sang 1b |
| Cổng đổi giao diện hoặc bật reCAPTCHA | Luồng 0 và 1.15 chậm lại | Đọc qua trình duyệt nên chỉ cần sửa quy trình; người dùng tự xử lý reCAPTCHA; luôn có đường nhập tay |
| Tải file tự động trái điều khoản cổng hoặc bị chặn | Không làm được 1.15 | Đọc điều khoản ở 0.11; tần suất thấp, chỉ gói bạn chọn; bỏ 1.15 nếu không rõ |
| Dùng sai VNeGP Client Agent (giả `Origin`, gọi endpoint ký) | Rủi ro pháp lý, bảo mật, ký nhầm hồ sơ | Cấm trong `CLAUDE.md`; chỉ đọc file từ thư mục tải; không tự nộp, không tự ký |
| OCR kém trên hồ sơ năng lực scan (và HSMT scan sau này) | Sai số liệu | Đo ở 1.9 trên hồ sơ thật; mô hình thị giác làm dự phòng; bạn xác nhận từng dòng |
| Văn bản chuyên ngành chưa có nguyên văn | 2.7 yếu | 2.7 chạy chế độ cờ tay từ đầu |
| Dữ liệu cá nhân (Luật 91/2025) | Chặn giai đoạn 3 | Ẩn danh mặc định; tra nghị định hướng dẫn trước giai đoạn 3 |
| Repo ngoài chậm merge PR | Cổng 0 kẹt | Patch tạm trong `bid-assistant` |
| Phạm vi phình ra | Trễ MVP | Yêu cầu mới vào danh sách "sau MVP" |
| Luật đổi giữa chừng | Trích dẫn sai hiệu lực | `law_check_status` theo Điều; ghim commit law-wiki khi đo; chạy lại golden set khi cập nhật |
| `split_ehsmt.py` dùng PyMuPDF (giấy phép AGPL) | Dùng nội bộ không sao; khi đóng gói app `eliteDesk` để phát hành có thể phải công bố mã | Ghi nhận từ 1.1; trước giai đoạn 5 cân nhắc mua giấy phép thương mại hoặc đổi sang pypdfium2/pdfplumber |
| Chi phí API không kiểm soát | Vượt ngân sách | Log chi phí từng HSMT (0.2); chốt ngân sách tháng |

## Cần bạn chốt

Năm câu đầu ảnh hưởng ngay đến giai đoạn 0–1.

- [x] Chế độ B (nhà thầu) trước: **đã chốt 01/12/2026**.
- [x] Nhân lực: **theo đề xuất** (1 người + Claude Code 20–25 giờ/tuần; bạn 4–6 giờ/tuần).
- [x] HSMT: **4 bộ đã có ở `E:\bidding-AI-assist\HSMT`** (xem "Golden set"); cần đủ 10 bộ trước T12; bản scan chưa cần.
- [x] Dữ liệu năng lực: **bản scan, bạn gửi sau** (1.9 thêm bước OCR + xác nhận).
- [x] Ngân sách API: **200 USD/tháng**.
- [x] Đánh giá kỹ thuật: **hiện chủ yếu đạt/không đạt**; chấm điểm dời sau cổng 3. Còn mở: tỷ lệ gói dùng giá đánh giá so với giá thấp nhất (quyết định 2.8 làm sâu đến đâu).
- [ ] Hàng chào thường nhập khẩu hay sản xuất trong nước?
- [ ] Bộ cấu hình hiện có: định dạng, số lượng, nhóm nào ưu tiên số hóa?
- [ ] Có được gửi PR vào repo `msc` và law-wiki không? (Không chặn: có patch tạm.)
- [x] Giới hạn "hệ thống không tự upload, không tự ký HSDT": **đã chốt 01/12/2026**.

## Việc tuần đầu tiên (30/11 – 6/12/2026)

- [ ] Dựng repo `bid-assistant`, submodule, CI, `CLAUDE.md` (0.1)
- [ ] Phác schema bảng đáp ứng, dòng thông số, cờ pháp lý để bạn duyệt (0.9)
- [ ] Bạn gửi 3 HSMT thật, đa dạng; gán nhãn trên `Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx` (0.10)
- [ ] Bắt đầu tra nguyên văn NĐ 98/2021 và TT 14/2023/TT-BYT (0.8)
- [ ] Patch `msc_token_service` chỉ nghe `127.0.0.1` (0.4)
- [ ] Bạn làm tay 1 HSMT, ghi thời gian từng bước (0.12)
- [ ] Bạn tải tay 1 bộ E-HSMT, ghi HAR (0.11)
- [ ] Chặn cổng 1234 từ ngoài máy bằng Windows Firewall (xem spec mục 3.0.1)
- [x] Trả lời năm câu đầu ở "Cần bạn chốt" (01/12/2026)

## Góp ý đã áp và chưa áp (so với dự thảo 30/11/2026)

**Áp nguyên ý:**

- Tách 1a/1b; dời 1.7, 1.9, 1.10 khỏi đường tới MVP.
- 0.2: lõi Python thuần, MCP là wrapper mỏng; ghim model, phiên bản prompt; log token và chi phí.
- 0.4, 0.7: patch tạm trong `bid-assistant`, PR chỉ để upstream.
- 0.5: làm thử 20 Điều trước, ghim commit law-wiki khi đo.
- 1.7: cờ có mức chặn / cần xem / tham khảo, kèm bộ ví dụ đúng/sai.
- 1.14 mới: HSMT sửa đổi và văn bản làm rõ.
- 2.7: chế độ cờ tay từ đầu.
- Baseline làm tay ở tuần 1–2 (0.12).
- Thêm câu hỏi ngân sách API vào nhóm cần chốt sớm.
- 3 HSMT đầu đa dạng (phần "có bản scan xấu" bỏ theo chốt 01/12/2026: HSMT hiện nay hầu hết là DOCX hoặc PDF có lớp chữ).

**Áp có sửa:**

- **Hạ cổng MVP.** Đồng ý rằng 99% recall và 100% `quote` khớp là mức của hệ thống đã trưởng thành. Nhưng góp ý đặt 95% cho cả hệ thống, trong khi thiết kế có hai lớp sau LLM (kiểm độ phủ và hàng đợi duyệt) chính là để yêu cầu bắt buộc không lọt. Vì vậy tách hai số: riêng bước LLM ≥ 95%, còn cả hệ thống (LLM + kiểm độ phủ + hàng đợi) vẫn ≥ 99% ở cổng 1. Với `quote`: hạ tỷ lệ khớp tự động xuống ≥ 98%, nhưng giữ bất biến "0 dòng không khớp mà không vào `needs_review`". Bỏ sót một yêu cầu bắt buộc là bị loại thầu, nên không hạ phần này.
- **Gán nhãn LLM trước.** Đồng ý cách làm để giảm giờ của bạn, nhưng thêm ba chặn: model/prompt khác để trích nháp, bạn vẫn đọc lướt để thêm yêu cầu bị sót, và 1 HSMT gán nhãn độc lập để đo sai lệch. Lý do: golden set dựng từ bản LLM sẽ thiếu đúng những chỗ LLM thiếu, làm recall đo được cao giả. Ước lượng giữ 1–1,5 giờ/HSMT thay vì 45–60 phút cho đến khi đo thật.
- **Giao diện duyệt tối thiểu.** Đồng ý vấn đề (phản hồi nằm trong file thì vòng học kẹt), nhưng dùng XLSX hai chiều có script nhập lại (1.16) thay vì Streamlit. Lý do: một người phát triển, tránh thêm một giao diện thứ ba bên cạnh artifact và `eliteDesk`; bạn đã quen làm việc trên Excel. Nếu XLSX tỏ ra bất tiện trên 3 HSMT đầu thì mới làm Streamlit.

**Bảng tính gán nhãn:** dùng file mẫu bạn gửi (`Mau-gan-nhan-golden-set-HSMT.xlsx`), bản sửa là `-v1.1.xlsx` để khớp plan: thêm sheet `Danh-sach-HSMT` (mã IB, nhóm thiết bị, phương pháp đánh giá, chất lượng scan, model trích nháp, có gán nhãn độc lập không, thời gian gán nhãn); thêm cột **Nguồn dòng** (LLM giữ nguyên / LLM đã sửa / Bạn thêm / LLM xóa) ở ba sheet nhãn để đo recall; thêm cột Quote cho sheet cờ pháp lý; danh sách chọn cho Loại (thêm Điều kiện loại trừ, Kỹ thuật cốt lõi), Toán tử (thêm "bao phủ" và "trong khoảng", vì ví dụ cũ ">= 0-100" lẫn khoảng với ngưỡng), Mức độ cờ; hướng dẫn đổi ước lượng thành 1–1,5 giờ/HSMT và thêm quy tắc đọc lướt, gán nhãn độc lập.
