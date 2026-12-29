# Kế hoạch triển khai AI đấu thầu thiết bị y tế — v1.5

07/12/2026 · @KIEN DAO

> v1.5.1 (29/12/2026): người dùng cho **bắt đầu giai đoạn 3 (lập HSDT)** trước khi xong 2.7, 2.8, 2.10; ba mục này làm sau. Thiếu hồ sơ thì vẫn lập bản nháp, để trống chỗ thiếu và gom vào danh sách cần bổ sung. Trạng thái từng mục ở `PROGRESS.md`.
>
> v1.5 (07/12/2026): **đóng gói hệ thống thành plugin Claude Code `bid-assistant`** (mục mới "Đóng gói thành plugin Claude Code"). Skill cho quy trình: `muasamcong`, `hsmt-analyze`, `tskt-dap-ung` (lập bảng thông số kỹ thuật đáp ứng, thay `tbyt-config`), `hsdt-draft` (lập HSDT), `hsdt-review` (soát HSDT), `bid-pdca`; skill dùng script Python đi kèm để sinh xlsx/docx. MCP `sidecar-doc` làm cầu nối dữ liệu: tra luật nguyên văn (law-wiki), HSMT, kho catalogue thiết bị (`med_*`, mới), kho năng lực, xuất file. Dữ liệu không nằm trong plugin (`BID_HOME`). `msc` không đưa vào plugin; xlvp không đóng gói, chỉ là công cụ phụ cho OCR hồ sơ năng lực và soát DOCX. Thêm hạng mục P.1–P.5 chen vào 1b, không đổi cổng. Giữ các chốt: không API key, không tự upload, không tự nộp, không tự ký. Đổi tên file `-v1.4.md` → `-v1.5.md`.
>
> v1.4, cập nhật 03/12/2026: thay mục "Hiện trạng" bằng **Checklist tiến độ** (theo giai đoạn, đánh dấu đã xong / đang làm / chờ bạn / chưa làm); cập nhật trạng thái sau PR #14–#17: trích yêu cầu chạy thật trên 2 HSMT (IB2600622367, IB2600622133), golden IB2600622367 đã duyệt. **Bỏ bước baseline làm tay có bấm giờ (0.12)**: mốc so sánh dùng số bạn đưa, mỗi gói đọc HSMT + làm HSDT mất khoảng 3–5 ngày (giai đoạn 3 cần giảm ≥ 50%, tức còn khoảng 1,5–2,5 ngày).
>
> v1.4.1 (03/12/2026): 1.5 và 1.6 xong. 1.5 làm bằng code (không cần bước LLM) vì E-BDL do Hệ thống sinh có dòng cố định cho phương pháp đánh giá. 1.6 dùng bảng đơn vị riêng thay cho `pint` (cần bí danh tiếng Việt như giờ, nhịp/phút, điểm ảnh và đơn vị ngoài SI như mAs, HU, lp/mm). Toán tử danh sách: phải có đủ các giá trị liệt kê → `co`; chọn một trong → `thuoc_danh_sach`; dải đo → `bao_phu`.

> v1.4 (02/12/2026, chiều): cập nhật theo việc đã làm (PR #1–#12) và các quyết định đã chốt. (a) Thêm mục **Hiện trạng** và cột trạng thái cho giai đoạn 0–1; xong 0.1, 0.2 (trừ lớp gọi API), 0.5, 0.6, 0.9, 0.11, **1.1 parser HSMT (golden IB2600622367 khớp 188/188)**. (b) **Tra luật:** `bid law` / `law_*` tách Điều lúc tra, chỉ mục nằm trong eliteDesk; văn bản dưới luật trong law-wiki cố ý không tách theo Điều, eliteDesk không ghi gì vào law-wiki và không gửi phần tách ngược lên. Ghim law-wiki lên `815241c` (v2.4.2). Không nạp NĐ 165/2026, NĐ 170/2026. (c) **Muasamcong:** bỏ hẳn công cụ của `msc` (gọi API ẩn, dùng lại token reCAPTCHA, Chrome ẩn giả User-Agent); tra cứu và tải E-HSMT qua trang công khai trên Chrome thật, không cần đăng nhập, đã chạy thật với IB2600619054; `bid hsmt-import` / `msc_hsmt_import` nhận file vào `HSMT/<IB>/`. 1.15 làm sớm từ giai đoạn 0. (d) **Không dùng API key** (giữ từ v1.3): bước LLM chạy dạng skill trong phiên Claude Code. (e) **Parser gói chào giá trực tuyến rút gọn** (Mẫu 12C TT 79, chỉ Mẫu 01–10) để sau MVP. (f) Bảng cấu hình chào (1.18) đang làm, các giả định tạm đã được chốt. (g) Thêm mục **Repo phụ trợ**: law-wiki-bidding-v2, xlvp, msc. (h) Đổi tên file từ `-v1.1.md` (tên cũ giữ qua v1.2, v1.3) thành `-v1.4.md`; bỏ mục "Việc tuần đầu tiên", thay bằng "Việc tiếp theo".
>
> v1.3 (02/12/2026): (a) **tra cứu và tải trên muasamcong đi qua trình duyệt, trang công khai, không cần đăng nhập**; bỏ lớp bọc API ẩn của `msc` (0.3) và dịch vụ token (0.4) vì `msc` lách chặn bot của cổng (Chrome ẩn giả User-Agent, dùng lại token reCAPTCHA); 0.11 xong không cần HAR (E-HSMT là 1 PDF + Excel phạm vi cung cấp). (b) **Tạm chưa dùng API key**. Việc cần LLM (đọc HSMT, trích yêu cầu, rà soát) chạy trong phiên Claude Code/Desktop theo gói đăng ký của người dùng, dưới dạng skill gọi công cụ MCP `sidecar-doc`; lõi Python chỉ làm việc tất định. Lớp gọi API (`bid_core/llm.py`) và log chi phí theo HSMT hoãn đến khi build ứng dụng chạy độc lập (giai đoạn 5) hoặc khi cần chạy golden set tự động hàng loạt. Golden set tạm chạy bằng skill trong phiên Claude Code, ghi model và phiên bản prompt vào kết quả.
>
> v1.2 (01/12/2026, chiều): (1) parser và bộ cờ ban đầu dựa trên `project-docs/boc-tach-hsmt` (`split_ehsmt.py` + quy chuẩn chia 6 chunk, 8 bộ lọc kiểm toán, `TSKT_SO_SANH.xlsx`); (2) schema v0.2 khớp quy chuẩn đó; (3) **bảng cấu hình chào làm ngay từ giai đoạn 1** (1.18, 1.19), thư viện đầy đủ và so sánh tự động vẫn ở giai đoạn 2; (4) thêm checklist nộp thầu 3 tầng (1.17).
>
> v1.1 (01/12/2026): áp góp ý trong `Ban-sua-plan-AI-dau-thau-du-thao-2026-11-30.md` (xem mục cuối "Góp ý đã áp và chưa áp"); thêm hạng mục tải HSMT và chuẩn bị gói nộp HSDT dựa trên báo cáo VNeGP Client Agent (0.11, 1.15, 3.5). Cập nhật cùng ngày: **đã chốt** giới hạn không tự upload, không tự ký; dùng bảng tính gán nhãn `Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx`; chốt 5 câu đầu (chế độ B, nhân lực, HSMT, dữ liệu năng lực dạng scan, ngân sách API 200 USD/tháng); MVP chỉ xử lý kỹ thuật đạt/không đạt, chấm điểm kỹ thuật dời sau cổng 3; golden set không đòi bản scan. Bản v1.0 (30/11/2026) giữ nguyên ở file `Kế hoạch triển khai AI đấu thầu thiết bị y tế.md`.

## Tóm tắt

Kế hoạch chia làm 6 giai đoạn, tổng khoảng 26–30 tuần (bắt đầu tuần 30/11/2026). Giai đoạn 1 tách đôi: **MVP dùng được ở cuối 1a (khoảng 24/01/2027)**, nhận HSMT thiết bị y tế thật và xuất bảng yêu cầu nguyên tử có `quote`, bảng thông số và bảng đáp ứng nháp; **1b (đến 21/02/2027)** thêm cờ pháp lý, lọc sơ bộ nên dự thầu, xử lý HSMT sửa đổi và đo cổng giai đoạn 1 trên 10 HSMT. Mỗi giai đoạn chỉ mở khi cổng trước đó đạt số đo.

Căn cứ: spec v2.10, law-wiki-bidding-v2 (ghim `815241c`, v2.4.2), quy chuẩn bóc tách E-HSMT (`project-docs/boc-tach-hsmt/`), skill `tai-hsmt` của người dùng, báo cáo VNeGP Client Agent (01/12/2026). `msc` (`3f695c2`) và ProposalLLM chỉ còn là tài liệu tham khảo.

**Giả định (đổi giả định nào thì kế hoạch đổi theo):**

1. Làm **chế độ B (nhà thầu)** trước; chế độ A và C để sau giai đoạn 3. **Đã chốt 01/12/2026.**
2. Gói thầu: thiết bị y tế, đấu thầu rộng rãi qua mạng, một giai đoạn một túi (Mẫu 4A TT 79/2025). Gói chào giá trực tuyến rút gọn (Mẫu 12C) để sau MVP.
3. Nhân lực: một người phát triển làm cùng Claude Code khoảng 20–25 giờ/tuần, cộng bạn khoảng 4–6 giờ/tuần để gán nhãn và duyệt. **Đã chốt 01/12/2026**; thời lượng từng hạng mục vẫn là ước lượng.
4. Chạy cục bộ. **Tạm chưa dùng API key (chốt 02/12/2026):** mọi bước cần LLM (đọc HSMT, trích yêu cầu, rà soát) chạy trong phiên Claude Code/Desktop theo gói đăng ký của bạn, dưới dạng skill gọi công cụ MCP `sidecar-doc`; lõi Python chỉ làm việc tất định. Lớp gọi API (`bid_core/llm.py`), log chi phí theo HSMT và ngân sách 200 USD/tháng (chốt 01/12/2026) áp dụng khi build ứng dụng chạy độc lập (giai đoạn 5) hoặc khi cần chạy golden set tự động hàng loạt. Dù chạy kiểu nào, chỉ dữ liệu đã ẩn danh mới gửi lên LLM.
5. **Muasamcong (chốt 02/12/2026):** tra cứu và tải E-HSMT trên trang công khai qua trình duyệt thật, nhịp người dùng, không cần đăng nhập; không gọi API nội bộ của cổng, không dùng lại token reCAPTCHA, không chạy Chrome ẩn. **Hệ thống không tự upload, không tự nộp và không tự ký HSDT** ở bất kỳ giai đoạn nào (chốt 01/12/2026); người dùng tự upload, cắm token, nhập PIN và ký trên cổng.
6. **Ưu tiên nguồn bằng chứng (chốt 01/12/2026):** giấy tờ pháp lý (giấy lưu hành, CO/CQ, chứng chỉ) > tài liệu hãng (catalogue, HDSD) > tài liệu nhà cung cấp tự soạn (báo giá, bảng tự soạn). Dòng chỉ có báo giá là bằng chứng chưa đủ; hai nguồn lệch nhau thì gắn cờ.

**Ngoài phạm vi MVP:** chấm điểm kỹ thuật, OCR HSMT bản scan, parser gói chào giá trực tuyến rút gọn, soạn trọn bộ HSDT, chế độ A và C, lớp gọi API, ứng dụng desktop, wiki bài học, GraphRAG, upload HSDT lên cổng.

## Checklist tiến độ (cập nhật 03/12/2026)

Đã merge 19 PR. **Đang ở cuối giai đoạn 0, các mảnh của MVP (1a) đã chạy được sớm**: đưa một HSMT thật vào, máy nhận diện phương pháp đánh giá, trích bảng yêu cầu có `quote` đã kiểm, chuẩn hóa thông số và đơn vị, xuất bảng đáp ứng nháp (đã chạy trên 2 gói). Còn lại cho cổng 1a: golden HSMT thứ 2, 3 và kiểm 30% "chấp nhận được" (1.8). Chi tiết từng hạng mục và nhật ký ở `PROGRESS.md`.

Ký hiệu: [x] xong · [~] đang làm · [!] chờ bạn · [ ] chưa làm · [-] bỏ/hoãn.

**Giai đoạn 0: khung lõi (30/11 – 20/12/2026)**

- [x] 0.1 Repo, CI, submodule, `CLAUDE.md` (có 4 nguyên tắc viết code)
- [x] 0.2 Lõi `bid_core` + MCP `sidecar-doc`
- [-] 0.2 Lớp gọi API (hoãn đến giai đoạn 5; LLM chạy trong phiên Claude Code)
- [~] 0.3 Tra cứu muasamcong qua trình duyệt, trang công khai (1/5 mã mẫu: IB2600619054)
- [-] 0.4 Dịch vụ token của `msc` (bỏ)
- [x] 0.5 Tách 216 Điều NĐ 214, NĐ 349, TT 79, TT 134 lúc tra; 20/20 Điều mẫu đạt
- [x] 0.6 `law_get_article`, `law_check_status`, `law_verify_quote`, CLI `bid law`
- [x] 0.7 Lỗi dữ liệu law-wiki (Điều 4 Luật: đọc bản hợp nhất `raw/`, 04/12/2026)
- [x] 0.8 Nguyên văn NĐ 98/2021 + sửa đổi (bản hợp nhất 2026), Luật 91/2025; TT 14/2023/TT-BYT hết hiệu lực, không nạp
- [x] 0.9 Schema (v0.2, phần trích yêu cầu lên v0.3)
- [x] 0.10 Golden set 3 HSMT: đã duyệt cả 3 (IB2600622367 02/12; IB2600622133, IB2600617857 chấp nhận nguyên bản nháp 03/12/2026)
- [!] 0.10 Một bộ gán nhãn độc lập (trước khi xem kết quả máy)
- [x] 0.11 Cách tải E-HSMT (không cần HAR)
- [-] 0.12 Baseline làm tay có bấm giờ (bỏ 03/12/2026; mốc: mỗi gói đọc HSMT + làm HSDT mất khoảng 3–5 ngày)

**Giai đoạn 1a: MVP (21/12/2026 – 24/01/2027)**

- [x] 1.1 Parser HSMT (DOCX, PDF có lớp chữ, XLSX; `block_id` ổn định; golden 188/188)
- [x] 1.2 Trích yêu cầu bằng skill trong phiên trên 3 HSMT golden: IB2600622367 (recall 142/142), IB2600622133 (96/97), IB2600617857 (594 yêu cầu, 113/113 trên mặt hàng 1–20)
- [x] 1.3 Kiểm `quote` bằng code (khớp mờ ≥ 0,95; không khớp → `needs_review`)
- [x] 1.4 Kiểm độ phủ tất định (IB2600622133: bắt 13 dòng LLM bỏ sót)
- [x] 1.5 Nhận diện phương pháp đánh giá bằng code từ E-BDL, Mục 3, 4 Chương III (đúng 4/4 HSMT có sẵn; chấm điểm → "ngoài phạm vi")
- [x] 1.6 Chuẩn hóa thông số, đơn vị (golden thông số sai 1/40); ranh giới mặt hàng Chương V PDF (IB2600617857: 73/73 mặt hàng)
- [x] 1.8 Bảng đáp ứng nháp `TSKT_SO_SANH.xlsx` (có sheet `Can_xem`, cột giá trị chuẩn hóa), mẫu đáp ứng của HSMT, kiểm giới hạn "chấp nhận được" (`bid kiem-chap-nhan`)

**Giai đoạn 1b: hoàn thiện (25/01 – 21/02/2027)**

- [x] 1.7 Cờ pháp lý: luật tất định (nhãn hiệu, xuất xứ, giấy phép bán hàng, địa bàn, hồ sơ ngoài webform) + 8 bộ lọc kiểm toán của script (xong 03/12/2026); golden cờ 6/6, 4/4, 5/5; căn cứ Luật Đấu thầu và Mục E-CDNT Mẫu 4A tra được qua `law_*` (04/12/2026)
- [~] 1.9 Kho năng lực tối thiểu (khung nhập bảng kê xong 07/12/2026, chờ bảng kê thật)
- [~] 1.10 Rules engine + lọc sơ bộ nên dự thầu (Bảng số 01 xong 07/12/2026 với dữ liệu giả)
- [x] 1.11 Nhật ký đối chiếu (04/12/2026)
- [~] 1.12 Skill `hsmt-analyze` trọn luồng một lệnh + `TOM_TAT.html` (04/12/2026); chưa chạy trên HSMT mới có bước trích LLM
- [x] 1.13 Golden set 10 HSMT, đo cổng 1 (17/12/2026, 12 HSMT)
- [ ] 1.14 HSMT sửa đổi, văn bản làm rõ
- [~] 1.15 Tải HSMT vào `HSMT-HSDT/<IB>/` (1/5 mã mẫu)
- [~] 1.16 Duyệt qua XLSX hai chiều: code xong (mã dòng, giữ quyết định, `bid duyet-nhap`), chờ phản hồi thật trên 3 HSMT
- [x] 1.17 Checklist nộp thầu 3 tầng: người dùng chấp nhận tầng C trên 3 gói (03/12/2026)
- [~] 1.18 Cấu hình chào 2 phần IB2600622367: bản nháp làm tay ở `data/`
- [!] 1.18 Duyệt bản nháp cấu hình chào để khóa
- [ ] 1.19 Thư viện cấu hình chuẩn hãng (3–5 model)

**Sau MVP**

- [-] Parser gói chào giá trực tuyến rút gọn (Mẫu 12C)
- [-] Chấm điểm kỹ thuật; OCR HSMT scan

## Đóng gói thành plugin Claude Code (từ v1.5)

**Mục tiêu:** cài cả hệ thống vào Claude Code (CLI hoặc Desktop) trên máy bạn bằng một lệnh, rồi gọi từng việc bằng lệnh `/`. Plugin là hình thức phân phối cho đến khi có app `eliteDesk` (giai đoạn 5); app sau này gọi cùng lõi và cùng MCP, nên không phải làm lại.

**Nguyên tắc chia:** việc **cần đọc hiểu và viết** (đọc HSMT, đọc catalogue, ghép thuyết minh) là **skill**, chạy trong phiên Claude Code theo gói đăng ký. Việc **tất định** (parse, kiểm `quote`, so thông số theo toán tử, khóa cấu hình bằng mã băm, kiểm file nộp, sinh xlsx/docx) là **code Python** trong `bid_core`, skill gọi qua MCP `sidecar-doc` hoặc qua script đi kèm skill. LLM không tự tính số, không tự chọn khi hai nguồn bằng chứng lệch nhau (giữ quy tắc trong `CLAUDE.md`).

### Thành phần plugin `bid-assistant`

| Thành phần | Là gì | Ghi chú |
| --- | --- | --- |
| `.claude-plugin/plugin.json` | Khai báo plugin (tên `bid-assistant`, phiên bản, mô tả) | Repo eliteDesk đồng thời là marketplace riêng (`.claude-plugin/marketplace.json`): cài bằng `/plugin marketplace add therockmedical/eliteDesk` rồi `/plugin install bid-assistant`. Repo riêng tư nên máy cần đăng nhập Git (đã có từ 04/12/2026) |
| `skills/` | Các skill bên dưới, mỗi skill một thư mục: `SKILL.md` ngắn, `references/` chi tiết, `scripts/` Python sinh file | Chuyển từ `.claude/skills/` và `SKILL.md` gốc |
| `mcpServers` trong `plugin.json` | Khởi động MCP `sidecar-doc` (lõi `bid_core`) | Chạy bằng `uv run` trong thư mục plugin để tự cài môi trường Python (chạy được trên Windows, không phụ thuộc `.venv` cố định) |
| Dữ liệu | **Không nằm trong plugin**: `HSMT-HSDT/<IB>/`, `data/` (năng lực, cấu hình, catalogue), SQLite | Thư mục plugin bị thay mỗi lần cập nhật. Dữ liệu ở thư mục làm việc của bạn (`E:\bidding-AI-assist`), chỉ ra bằng biến `BID_HOME` (mặc định: thư mục đang mở) |
| Nguồn luật | law-wiki-bidding-v2, ghim `815241c` | Plugin cài từ git có thể không kéo submodule: MCP tìm law-wiki theo `BID_LAW_WIKI`, không có thì báo cách clone đúng commit ghim |

**Không đưa vào plugin:** `msc` (lách chặn bot của cổng; chỉ còn tham khảo trong repo phát triển). xlvp (phần mã của tác giả chưa có giấy phép): không đóng gói; skill chỉ gợi ý dùng nếu bạn cài riêng, và chỉ cho OCR hồ sơ năng lực scan và soát định dạng DOCX khi xuất HSDT, không thay parser HSMT. Không có API key, không tự upload, không tự nộp, không tự ký HSDT.

### Skill (quy trình) và MCP (cầu nối dữ liệu)

| Skill | Lệnh | Làm gì | Dùng công cụ | Hạng mục | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| `muasamcong` | `/muasamcong <IB>` | Tra TBMT, biên bản mở thầu, KQLCNT trên trang công khai qua trình duyệt; tải E-HSMT, nhận vào `HSMT-HSDT/<IB>/` | `msc_luu_tra_cuu`, `msc_hsmt_import` (chỉ lưu file cục bộ, không gọi mạng) | 0.3, 1.15 | 🔄 quy trình có ở `references/tra-cuu-muasamcong.md`, `tai-hsmt.md`; chưa thành skill |
| `hsmt-analyze` | `/hsmt-analyze <IB>` | Đọc HSMT: parse, trích yêu cầu từng lô, kiểm `quote`, độ phủ, cờ có căn cứ, checklist 3 tầng, `TSKT_SO_SANH.xlsx`, `TOM_TAT.html` | `hsmt_*`, `law_*`, `rules_doi_chieu_*` | 1.1–1.8, 1.12, 1.16, 1.17 | ✅ có (`.claude/skills/hsmt-analyze/`), chuyển vào plugin |
| `tskt-dap-ung` | `/tskt-dap-ung <IB> <phần>` | **Lập bảng thông số kỹ thuật đáp ứng**: dựng cấu hình chào từ catalogue (bạn xác nhận từng dòng), so từng thông số với yêu cầu HSMT theo toán tử, gắn bằng chứng (pháp lý > hãng > báo giá; trống ghi "chưa có bằng chứng"), khóa cấu hình bằng mã băm, xuất bảng đáp ứng theo mẫu HSMT (vd Mẫu 21C) hoặc `TSKT_SO_SANH.xlsx` cột "Đề xuất chào" | `med_*` (kho catalogue, mới), `cap_*`, script sinh xlsx | 1.18, 1.19, 2.1–2.6 | ⬜ bản nháp làm tay 1.18; thay skill `tbyt-config` cũ |
| `hsdt-draft` | `/hsdt-draft <IB>` | **Lập hồ sơ dự thầu**: ánh xạ yêu cầu → bằng chứng năng lực, thuyết minh kỹ thuật ghép từ đoạn catalogue, dữ liệu nhập webform, danh mục file; xuất DOCX/XLSX bằng script; gói nộp đã kiểm (không upload) | `cap_*`, `med_*`, `export_*` | GĐ3 (1–5) | ⬜ |
| `hsdt-review` | `/hsdt-review <IB>` | Soát HSDT trước khi bạn nộp: nhất quán chéo model/số lượng giữa bảng cấu hình, bảng giá, catalogue, webform; file mở được, đúng định dạng cổng nhận, đã ký chưa, bảo đảm dự thầu, số lưu hành | `rules_*`, `med_*`, `export_*` | 2.7, 2.9 | ⬜ |
| `bid-pdca` | `/bid-pdca` | Nạp kết quả mở thầu, chỉ số, chạy lại golden set | `msc_luu_tra_cuu`, `eval` | GĐ4 | ⬜ |

| Nhóm MCP | Cầu nối tới | Trạng thái |
| --- | --- | --- |
| `law_*` | law-wiki: nguyên văn Điều/khoản, trạng thái hiệu lực, mẫu TT 79, kiểm `quote` căn cứ | ✅ |
| `hsmt_*` | HSMT của gói đang làm (đọc toàn văn theo chương, không qua RAG) | ✅ |
| `rules_*` | Nhật ký đối chiếu, sau là rules engine (1.10) | 🔄 |
| `med_*` | **Kho catalogue thiết bị** (`data/medical-data/<nhóm>/<loại>/<model>/`): tìm model, lấy đoạn catalogue kèm file + trang + loại nguồn, tra số lưu hành | ⬜ mới |
| `cap_*` | Kho năng lực (pháp nhân, hợp đồng tương tự, chứng chỉ, bảo lãnh) từ hồ sơ scan | 🔄 `cap_nhap_bang_ke` (1.9) |
| `export_*` | Sinh và kiểm file xuất (xlsx, docx, gói nộp) | ⬜ |
| `msc_*` | Chỉ lưu kết quả tra cứu và nhận file tải về; không gọi API cổng | ✅ |

### Hạng mục đóng gói (chen vào 1b, không đổi cổng)

| Mã | Hạng mục | Phụ thuộc | Xong khi | Trạng thái |
| --- | --- | --- | --- | --- |
| P.1 | Khung plugin: `plugin.json`, `marketplace.json`, `.mcp.json` (`uv run`), chuyển `hsmt-analyze` và skill gốc vào `skills/`; CI kiểm cấu trúc plugin | 1.12 | `claude plugin validate` qua; repo phát triển vẫn chạy được `pytest`, `bid` CLI | ✅ 07/12/2026 (MCP khai báo trong `plugin.json`) |
| P.2 | Tách dữ liệu khỏi plugin: `BID_HOME` cho `HSMT-HSDT/`, `data/`, SQLite; `BID_LAW_WIKI` cho law-wiki | P.1 | Cập nhật plugin không mất dữ liệu; thiếu law-wiki thì báo rõ cách lấy | ✅ 07/12/2026 (`bid_core/paths.py`, `bid_status`) |
| P.3 | Cài thật trên máy bạn từ marketplace, chạy `/hsmt-analyze` trên 1 gói mới | P.1, P.2 | Chạy trọn luồng từ plugin đã cài, không dùng bản clone phát triển | ⬜ |
| P.4 | Skill `muasamcong` (gộp tra cứu + tải) | P.1 | Tra và tải đúng 5 mã mẫu (gộp với cổng 0.3/1.15) | ⬜ |
| P.5 | MCP `med_*` + skill `tskt-dap-ung` bản đầu (cấu hình chào 2 phần IB2600622367, xuất Mẫu 21C) | P.1, 1.18 | Bạn khóa được cấu hình chào thật cho 2 phần; bảng đáp ứng không phải gõ lại | ⬜ |

Skill `hsdt-review` làm ở giai đoạn 2, `hsdt-draft` ở giai đoạn 3, theo thứ tự và cổng hiện có. Mỗi skill mới thêm vào plugin là một bản phát hành (tăng phiên bản trong `plugin.json`), bạn cập nhật bằng `/plugin update`.

## Repo phụ trợ

| Repo | Vai trò trong eliteDesk | Cách gắn | Không dùng cho |
| --- | --- | --- | --- |
| `phongsun01/law-wiki-bidding-v2` | Nguồn luật có trạng thái hiệu lực. v2.4.x có anchor Điều/Mục cho NĐ 214, NĐ 349, TT 79, TT 134 và bộ mẫu TT 79 (4A E-HSMT hàng hóa, 12C chào giá trực tuyến rút gọn, 14A/14B) cùng mẫu thẩm định TT 134. Chỉ dẫn mẫu: `references/mau-ho-so-tt79.md` | Submodule `vendor/law-wiki-bidding-v2`, ghim `815241c` (v2.4.2). Cập nhật ghim là commit riêng: so nguyên văn 216 Điều trước/sau, chạy lại 20 Điều mẫu và golden set | Ghi ngược phần tách Điều vào wiki. Trích dẫn lấy từ `raw/` (nguyên văn), không từ trang tóm tắt `wiki/documents` |
| `phongsun01/xlvp` | Bộ công cụ văn phòng (bóc tách PDF có OCR, soạn/soát DOCX theo NĐ 30, làm sạch Excel). Ứng viên cho: **OCR hồ sơ năng lực scan (1.9)** và **soát định dạng Word khi xuất HSDT (giai đoạn 3)** | Chưa gắn. Phần mã của tác giả chưa có giấy phép; xem lại khi làm 1.9 | **Không chuyển HSMT sang Markdown**: mất `block_id`/offset cần cho kiểm `quote`, và dùng PyMuPDF (AGPL) |
| `phongsun01/msc` | Chỉ tham khảo (cấu trúc trang, trường dữ liệu muasamcong) | Commit `3f695c2`, **không chạy** (từ 02/12/2026). Bỏ khỏi submodule 24/12/2026: repo riêng tư, clone kèm submodule bị lỗi | Mọi việc tra cứu, lấy token, tải file: script của nó lách chặn bot của cổng |
| `project-docs/boc-tach-hsmt/` (của bạn) | Quy chuẩn chia 6 chunk + `split_ehsmt.py`: nền parser 1.1 (đã chuyển vào `bid_core/parser/`), 8 bộ lọc kiểm toán (nền 1.7), `TSKT_SO_SANH.xlsx` (1.8) | Trong repo | — |

## Lộ trình tổng thể

Giai đoạn 1b có Tết Nguyên đán (06/02/2027). Giai đoạn 4 chạy song song từ khi có gói thật đầu tiên.

| Giai đoạn | Tuần (dự kiến) | Mục tiêu | Cổng để sang giai đoạn sau |
| --- | --- | --- | --- |
| 0. Khung lõi và nguồn sẵn có | T1–T3 (30/11 – 20/12/2026) | Repo, lõi Python + MCP, gắn law-wiki, tách Điều, schema, golden set ban đầu, tra cứu và tải HSMT qua trình duyệt | Tra cứu muasamcong qua trình duyệt đúng trên 5 mã mẫu; gọi được `law_*` từ Claude Code và CLI; trích đúng 20/20 Điều mẫu (**đạt**); có 3 HSMT đã gán nhãn |
| 1a. MVP dùng được | T4–T8 (21/12/2026 – 24/01/2027) | Trích yêu cầu (skill trong phiên Claude Code), kiểm `quote`, kiểm độ phủ, phương pháp đánh giá, bảng thông số, bảng đáp ứng nháp (parser 1.1 đã xong sớm) | Đưa 1 HSMT thật vào, nhận bảng yêu cầu + `quote` + bảng đáp ứng nháp mà không phải nhập lại yêu cầu |
| 1b. Hoàn thiện giai đoạn 1 | T9–T12 (25/01 – 21/02/2027) | Cờ pháp lý có mức độ, kho năng lực tối thiểu, lọc sơ bộ, nhật ký đối chiếu, HSMT sửa đổi, duyệt qua XLSX, checklist nộp thầu, cấu hình chào tối thiểu | Cổng giai đoạn 1 (bảng dưới) trên 10 HSMT |
| 2. Cấu hình chào và rà soát | T13–T20 (22/2 – 18/4/2027) | Thư viện 10–20 cấu hình chuẩn, chế độ B đầy đủ, kiểm số lưu hành, rà soát HSDT (Luồng 3) | Dùng thật trên 2 gói nộp thật; recall bắt buộc ≥ 99%; không lỗi loại nào mà hệ thống bỏ qua |
| 3. Lập HSDT | T21–T26 (19/4 – 30/5/2027) | Kho năng lực đầy đủ, ánh xạ yêu cầu → bằng chứng, dữ liệu nhập webform, gói nộp đã kiểm | Thời gian lập bảng đáp ứng và hồ sơ kỹ thuật giảm ≥ 50% so với mốc mỗi gói đọc HSMT + làm HSDT mất khoảng 3–5 ngày (tức ≤ khoảng 1,5–2,5 ngày), đo trên 2 gói |
| 4. Vòng học (PDCA) | Song song từ T8 | Nhật ký đối chiếu, nạp biên bản mở thầu và kết quả (đọc qua trình duyệt), mở rộng golden set | Chạy lại golden set mỗi lần sửa prompt, luật hoặc khi có văn bản mới |
| 5. Ứng dụng `eliteDesk` | Từ T27 (31/5/2027), chỉ khi qua cổng 3 | Giao diện mỏng: duyệt bảng đáp ứng, khóa cấu hình, hồ sơ năng lực, hàng đợi gói; bật lớp gọi API | Có người dùng thật cần thao tác trên giao diện |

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

Cách tính (người dùng chốt 17/12/2026): "Dòng thông số trích sai" lấy tổng dòng sai / tổng dòng thông số golden bắt được trên mọi HSMT (gói nhỏ 24 dòng chỉ sai 1 dòng đã vượt 3%); các chỉ số còn lại lấy HSMT kém nhất. "Cờ pháp lý sai" là cờ máy gắn mà golden không có, cờ cùng loại cùng mức trong một gói tính một.

Hai dòng có ngưỡng 0 là bất biến, không hạ: hệ thống được phép chưa kiểm được, nhưng không được trình một dòng chưa kiểm như đã kiểm.

Khi chưa có API, golden set chạy bằng skill trong phiên Claude Code; mỗi lần chạy ghi model, phiên bản prompt và commit vào kết quả để so được giữa các lần.

## Giai đoạn 0: khung lõi và nguồn sẵn có (T1–T3)

Ký hiệu trạng thái: ✅ xong · 🔄 đang làm · ⏳ chờ bạn · ⬜ chưa bắt đầu · ⏸ hoãn/bỏ.

| Mã | Hạng mục | Phụ thuộc | Đầu ra | Xong khi | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| 0.1 | Dựng repo `eliteDesk` theo mục 12.1 spec; submodule law-wiki và `msc` (tham khảo), ghim commit; `CLAUDE.md` | — | Repo, `SKILL.md` khung, CI chạy lint và test | Clone mới chạy được test | ✅ PR #1–#3 |
| 0.2 | **Lõi Python thuần** `bid_core/` + **MCP server mỏng** `sidecar-doc`. Lớp gọi LLM (`bid_core/llm.py`: ghim model, log token và chi phí) **hoãn** đến khi bật API | 0.1 | `bid_core/`, `mcp_server/` | Claude Code liệt kê được công cụ; cùng hàm chạy được bằng CLI | ✅ (lớp API ⏸) |
| 0.3 | Nhóm `msc_*` **qua trình duyệt**: skill đọc trang TBMT, biên bản mở thầu, KQLCNT, giá trên trang công khai (không đăng nhập); `msc_luu_tra_cuu` lưu kèm URL + thời điểm; `msc_watchlist` ở SQLite | 0.2 | `references/tra-cuu-muasamcong.md` + công cụ lưu | Đúng thông tin gói, biên bản mở thầu, kết quả trên 5 mã IB/PL mẫu; dừng và báo khi gặp reCAPTCHA | 🔄 1/5 mã (IB2600619054) |
| 0.4 | ~~Patch `msc_token_service` chỉ nghe `127.0.0.1`~~ | — | — | — | ⏸ bỏ: không chạy dịch vụ token của `msc` |
| 0.5 | Tách Điều NĐ 214/2025, NĐ 349/2026, TT 79/2025, TT 134/2026 **lúc tra** (chỉ mục trong eliteDesk, không ghi vào law-wiki); anchor Điều/khoản/điểm; quan hệ "NĐ 349 sửa Điều X NĐ 214" theo khoản | 0.1 | `bid_core/law/corpus.py` | 20 Điều mẫu tra đúng, rồi tách hết | ✅ 216 Điều, 20/20 |
| 0.6 | Nhóm `law_*`: `law_get_article`, `law_check_status`, `law_verify_quote`; CLI `bid law` | 0.5 | Công cụ MCP + CLI | Trả nguyên văn + trạng thái theo Điều/khoản + nguyên văn phần sửa đổi | ✅ |
| 0.7 | Lỗi dữ liệu law-wiki: xử lý trong lớp tra luật của eliteDesk (không sửa law-wiki) | 0.5 | Xử lý trong `bid_core/law/` | Cả 3 lỗi được xử lý hoặc ghi rõ | ✅ Điều 4 Luật: đọc bản hợp nhất `raw/` (04/12/2026) |
| 0.8 | Nguyên văn NĐ 98/2021 và văn bản sửa (NĐ 07/2023, NĐ 04/2025), TT 14/2023/TT-BYT, Luật 91/2025 | — | Nguồn chuyên ngành, đọc như law-wiki | Điều 4, 21 NĐ 98 và điều khoản công khai giá có nguyên văn và trạng thái | ✅ 18/12/2026: VBHN 08/VBHN-BYT 2026 + Luật 91/2025 trong `references/luat-y-te/`; TT 14/2023/TT-BYT hết hiệu lực 31/12/2023, không nạp |
| 0.9 | Schema v0.2 theo quy chuẩn bóc tách (nhóm yêu cầu, checklist 3 tầng, bảng cấu hình, `loai_nguon` bằng chứng) | — | `bid_core/schema.sql`, `references/hsmt_extract.schema.json` | Bạn duyệt schema | ✅ |
| 0.10 | Golden set ban đầu: 3 HSMT thật, đa dạng (khác nhóm thiết bị, có giá đánh giá); sheet gán nhãn giữ nguyên `Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx` | 0.9 | `eval/golden/` | Mỗi HSMT có danh sách yêu cầu bắt buộc đã duyệt | ✅ 3/3 đã duyệt (03/12/2026); chưa có bộ gán nhãn độc lập ⏳ |
| 0.11 | Khảo sát tải HSMT | — | `references/tai-hsmt.md` | Biết đường tải | ✅ không cần HAR: E-HSMT là 1 PDF hệ thống sinh + Excel phạm vi cung cấp, tải trên trang công khai |
| 0.12 | ~~Baseline làm tay có bấm giờ~~ | — | — | — | ⏸ bỏ (03/12/2026). Mốc cho cổng giai đoạn 3: mỗi gói đọc HSMT + làm HSDT mất khoảng 3–5 ngày |

## Giai đoạn 1a: MVP dùng được (T4–T8)

Bước LLM (1.2, 1.5, 1.6) chạy dạng skill `hsmt-analyze` trong phiên Claude Code: skill gọi `hsmt_parse` lấy toàn văn theo chương/mục, Claude đọc và trả JSON theo schema, công cụ MCP kiểm và ghi vào SQLite. Không dùng RAG để đọc HSMT.

| Mã | Hạng mục | Phụ thuộc | Xong khi | Trạng thái |
| --- | --- | --- | --- | --- |
| 1.1 | Parser: chuyển `split_ehsmt.py` vào `bid_core`; `block_id` ổn định (`CV:n` DOCX, `WF:trang.n` PDF, `CV2:sheet!ô` XLSX), NFC, offset; PDF có lớp chữ bằng pypdfium2 (bỏ PyMuPDF AGPL); PDF scan báo "cần OCR"; giải nén `.rar` lồng | 0.9 | 4 HSMT chạy hết, đúng bản đồ trang, đủ file đính kèm; golden khớp | ✅ golden IB2600622367 188/188. Chuyển sang 1.6: ranh giới mặt hàng Chương V PDF (IB2600617857), một dòng hai thông số |
| 1.2 | Trích yêu cầu: Claude đọc toàn văn từng phần trong phiên → JSON theo schema; mỗi yêu cầu một dòng, có `block_id + quote` | 1.1, 0.10 | Chạy được trên 3 HSMT golden | ✅ 3 HSMT golden: IB2600622367 142/142, IB2600622133 96/97, IB2600617857 113/113 |
| 1.3 | Kiểm `quote` bằng code (chuẩn hóa, khớp mờ ≥ 0,95, lưu offset); dưới ngưỡng → `needs_review` | 1.2 | 100% dòng được kiểm; tỷ lệ `needs_review` được báo cáo | ✅ IB2600622367 446/446, IB2600622133 357/357 |
| 1.4 | Kiểm độ phủ tất định: câu có từ khóa bắt buộc hoặc toán tử số mà chưa gắn yêu cầu nào → hàng đợi duyệt; dùng các dòng TSKT do regex của parser bóc ra làm lưới đối chiếu | 1.2 | Trên golden set không yêu cầu bắt buộc nào lọt qua cả LLM lẫn bước này | ✅ (golden IB2600622367) |
| 1.5 | Nhận diện hình thức, phương thức, phương pháp giá và cách đánh giá kỹ thuật; **MVP chỉ xử lý kỹ thuật đạt/không đạt**, HSMT chấm điểm thì báo "ngoài phạm vi" | 1.2 | Đúng trên 3/3 HSMT golden | ✅ tất định (không cần LLM): đọc dòng E-BDL do Hệ thống sinh + Mục 3, 4 Chương III, có `block_id` + `quote`, nguồn lệch nhau → `needs_review`; đúng golden IB2600622367 và 3 HSMT còn lại (kiểm tay) |
| 1.6 | Trích bảng cấu hình và thông số `{tham số, toán tử, giá trị, đơn vị, điều kiện đo, loại tiêu chí}`; chuẩn hóa đơn vị (bảng đơn vị y tế riêng, không dùng `pint`); ranh giới mặt hàng Chương V PDF, một dòng hai thông số, toán tử cho danh sách | 1.2 | Dòng thông số trích sai ≤ 5% | ✅ golden IB2600622367 sai 1/40 (2,5%), prompt `trich-yeu-cau/v2`; IB2600617857 tách 73/73 mặt hàng |
| 1.8 | Bảng đáp ứng nháp: HSMT có mẫu thì xuất đúng mẫu; không có thì `TSKT_SO_SANH.xlsx` theo quy chuẩn; kiểm giới hạn 30% "chấp nhận được" | 1.5, 1.6 | Bạn dùng được bảng mà không phải nhập lại yêu cầu | ✅ `TSKT_SO_SANH.xlsx` + sheet `Can_xem`, mẫu đáp ứng của HSMT, `bid kiem-chap-nhan` |

## Giai đoạn 1b: hoàn thiện giai đoạn 1 (T9–T12)

| Mã | Hạng mục | Phụ thuộc | Xong khi | Trạng thái |
| --- | --- | --- | --- | --- |
| 1.7 | Cờ pháp lý và kiểm toán, mỗi cờ có mức (chặn / cần xem / tham khảo) và nội dung dự kiến hỏi làm rõ. Bộ luật ban đầu là 8 bộ lọc của quy chuẩn bóc tách cộng nhãn hiệu cụ thể, "tương đương" thiếu nội hàm; so với Mẫu 4A TT 79 (Chương I, VI không được sửa). Mỗi căn cứ phải được `law_*` đối chiếu nguyên văn trước khi hiện | 0.6, 1.2 | HSMT mẫu có lỗi cài sẵn: bắt đủ, cờ sai ≤ 2/HSMT; 100% căn cứ đã qua `law_*` | ✅ 17/12/2026: cờ sai ≤ 2/HSMT trên 12 gói; mọi cờ có căn cứ tra qua `law_*` (cờ "khac" dùng Mục 7.2 E-CDNT) |
| 1.9 | Kho năng lực tối thiểu (SQLite). Hồ sơ năng lực là **bản scan (bạn gửi sau)**: OCR (so Tesseract `vie`, PaddleOCR, mô hình thị giác trong phiên Claude, công cụ OCR của xlvp) + trích vào mẫu Excel, bạn xác nhận từng dòng; file gốc giữ ở `data/` kèm mã băm; thông tin cá nhân che trước khi gửi LLM | 0.9, 1.1 | Dữ liệu thật đã nhập và bạn xác nhận | ✅ 18/12/2026 nhập bảng kê Excel (mẫu TT 79), người dùng xác nhận; đầu vào là bảng kê thay cho scan, scan bổ sung sau làm bằng chứng |
| 1.10 | Rules engine (JSONLogic hoặc CEL) + lọc sơ bộ nên dự thầu | 1.2, 1.9 | Đạt/Không đạt/Thiếu dữ liệu khớp đánh giá tay trên 10 gói | ✅ 18/12/2026 Bảng số 01 + Bảng X (Python, không JSONLogic/CEL); 19 gói/187 dòng khớp đánh giá tay 100% |
| 1.11 | Nhật ký đối chiếu theo tiêu chí (chỉ ghi thêm), đánh dấu kiểm lại khi bằng chứng đổi | 1.8, 1.10 | Sửa một file bằng chứng thì kết luận liên quan chuyển "cần kiểm lại" | ✅ 04/12/2026 (`bid doi-chieu`, test) |
| 1.12 | Skill `hsmt-analyze` trọn luồng + artifact checklist và bảng đáp ứng | 1.8 | Chạy trọn luồng bằng một lệnh trong phiên Claude Code | ✅ 17/12/2026 trên IB2600622118 |
| 1.13 | Mở rộng golden set lên 10 HSMT, `eval/run.py`, đo cổng 1 | 1.1–1.16 | Đạt bảng cổng đo | ✅ 17/12/2026 trên 12 HSMT |
| 1.14 | HSMT sửa đổi, văn bản làm rõ: so khác biệt theo `block_id`, đánh dấu lại yêu cầu và dòng đáp ứng bị ảnh hưởng | 1.3, 1.11 | Trên 2 bộ HSMT có sửa đổi, mọi yêu cầu đổi đều được đánh dấu | ✅ 17/12/2026 (`bid sua-doi`) |
| 1.15 | **Tải HSMT (làm sớm từ GĐ0):** agent mở trang công khai trên Chrome, bấm tải; `bid hsmt-import` / `msc_hsmt_import` kiểm (PDF đúng mã IB, Excel theo mã IB trong tên), tính sha256, ghi `manifest.json` (URL + thời điểm tải), lưu `HSMT-HSDT/<IB>/`, không ghi đè; không gọi API agent | 0.3, 0.11 | Tải đúng bộ file của 5 mã IB mẫu | ✅ 17/12/2026 |
| 1.16 | Duyệt qua XLSX hai chiều: xuất `needs_review` và bảng đáp ứng, bạn sửa, script nhập lại và ghi nhật ký | 1.3, 1.8 | Phản hồi trên 3 HSMT về được SQLite mà không ai nhập tay | ✅ 22/12/2026 phản hồi thật 3 HSMT (622118, 622367, 622133) về SQLite; sửa theo phản hồi ở prompt v8 |
| 1.17 | Checklist nộp thầu 3 tầng (A nộp trước đóng thầu, B đối chiếu và ký hợp đồng, C lỗi loại thẳng) sinh từ yêu cầu đã trích | 1.2, 1.7 | Trên 3 HSMT golden, bạn không phải thêm mục nào thuộc tầng C | ✅ |
| 1.18 | **Cấu hình chào tối thiểu (đưa vào GĐ1, chốt 01/12/2026):** cây cấu hình chào cho một phần từ catalogue (LLM đề xuất, bạn xác nhận từng dòng), liên kết dòng với yêu cầu HSMT, điền cột "Đề xuất chào" của TSKT_SoSanh, gắn bằng chứng theo thứ tự ưu tiên pháp lý > hãng > báo giá, khóa phiên bản bằng mã băm | 0.9, 1.6, 1.8 | Khóa được cấu hình chào thật cho 2 phần (X-quang di động, monitor 5 thông số của IB2600622367) | ✅ 18/12/2026 bạn chốt đạt; `bid cau-hinh-khoa` nhập sheet CauHinh_Chao và khóa bằng mã băm (dữ liệu ở `data/`, không commit) |
| 1.19 | Bắt đầu thư viện cấu hình chuẩn hãng: 3–5 model bạn hay chào | 1.18 | 3–5 model "đã xác nhận với catalogue hiện hành" | ✅ 18/12/2026 5 model (MX9, RADspeed Pro, STERRAD 100NX, BSM-3562, Affiniti 70) đã khóa, theo tài liệu hãng |

LightRAG chưa cần ở giai đoạn 1: Luồng 1 không dùng RAG, tra luật đi thẳng vào file Điều.

Rủi ro tiến độ: 1.17–1.19 làm 1b nặng thêm khoảng 2 tuần công; 1.1 xong sớm bù được một phần. Nếu đến T11 chưa xong, 1.19 chuyển về giai đoạn 2; cổng giai đoạn 1 không đổi.

## Giai đoạn 2: cấu hình chào (chế độ B) và rà soát HSDT (T13–T20)

| Mã | Hạng mục | Phụ thuộc | Xong khi |
| --- | --- | --- | --- |
| 2.1 | Số hóa đủ 10–20 cấu hình chuẩn hãng vào `dong_cau_hinh` giai đoạn `chuan_hang` (tiếp nối 1.19), kèm ngày cập nhật và phiên bản model | 1.19 | Các cấu hình "đã xác nhận với catalogue hiện hành" ✅ 23/12/2026: 15 model đã khóa (5 của 1.19 + 10 mới) |
| 2.2 | Thư viện đoạn catalogue tái sử dụng: mỗi đoạn có file, trang, model, loại nguồn | 2.1 | Mỗi thông số ở 2.1 có đoạn bằng chứng hoặc "chưa có bằng chứng" ✅ 23/12/2026: `bid doan`; 650 dòng cấu hình của 15 model đều có đoạn, 69 dòng chép từ trang ảnh đã đối chiếu 24/12 |
| 2.3 | Luật phụ thuộc thành phần `phu_kien_bat_buoc.yaml` | 2.1 | Bạn duyệt từng nhóm ✅ 24/12/2026: duyệt cả 13 nhóm, 74 luật |
| 2.4 | `compare_config`: so thông số theo toán tử và điều kiện đo | 1.6, 2.1 | Đúng 100% trên bộ ca kiểm thử của bạn ✅ 24/12/2026: đúng 80/80 ca, bạn đã duyệt đáp án |
| 2.5 | `build_config` chế độ B đầy đủ (nâng cấp từ 1.18) | 2.3, 2.4, 1.18 | Dựng tự động được cấu hình chào cho một gói thật, bạn chỉ sửa ngoại lệ ✅ 29/12/2026: `bid chao`, chạy thử 2 phần IB2600622367, bạn đã xử lý ngoại lệ (tài liệu hãng còn thiếu tạm coi là đủ) |
| 2.6 | Bảng đáp ứng đầy đủ: giá trị chào và bằng chứng từ 2.2; không có thì "chưa có bằng chứng"; dòng chỉ có báo giá ghi "bằng chứng chưa đủ" | 2.2, 2.5 | Không còn ô bằng chứng trống mà không có trạng thái ✅ 24/12/2026: 151/151 dòng của 2 phần IB2600622367 |
| 2.7 | `check_registration`: phân loại A/B/C/D, số lưu hành đúng model, chủ sở hữu, hiệu lực theo ngày đóng thầu; cờ công khai giá. Nếu 0.8 chưa xong thì chạy chế độ "cờ cần kiểm tay" | 0.8 | Kiểm đúng trên các model ở 2.1 |
| 2.8 | Luật ưu đãi (Điều 5–10 NĐ 214/2025); ΔG khi HSMT dùng giá đánh giá | 1.5 | Tính đúng trên 3 ví dụ của bạn |
| 2.9 | Luồng 3 rà soát: nhất quán chéo, file đọc được, đúng phần mở rộng và MIME cổng chấp nhận, chữ ký số, bảo đảm dự thầu | 2.6 | Bắt 100% lỗi cài sẵn trong 3 HSDT mẫu |
| 2.10 | Phép thử truy xuất: FTS5 + embedding so với LightRAG `naive`/`mix` | 1.13 | Có số đo để quyết định dùng LightRAG hay không |
| 2.11 | Chạy thật trên 2 gói nộp thật, ghi bẫy gặp phải | 2.1–2.9 | Đạt cổng 2 |

## Giai đoạn 3 đến 5

**Giai đoạn 3: lập HSDT (T21–T26)**

1. Kho năng lực đầy đủ (nhân sự ẩn danh khi gửi LLM, thiết bị, bảo lãnh, bằng chứng có mã băm); đối chiếu với dữ liệu đã khai trên Hệ thống mạng đấu thầu quốc gia.
2. Ánh xạ yêu cầu → bằng chứng, gợi ý hợp đồng tương tự; báo cáo khoảng trống có cột "khắc phục được qua làm rõ?" (Điều 30 NĐ 214/2025).
3. Xuất dữ liệu nhập webform E-HSDT và danh mục file đính kèm; thuyết minh kỹ thuật ghép từ thư viện đoạn catalogue; soát định dạng văn bản Word xuất ra (ứng viên: công cụ soát DOCX của xlvp, nếu giấy phép cho phép).
4. Skill `hsdt-draft` (lập HSDT) và `tskt-dap-ung` (bảng thông số kỹ thuật đáp ứng) trong plugin; artifact ma trận yêu cầu → bằng chứng.
5. `msc_hsdt_prepare` (gói nộp đã kiểm, **không upload**): thư mục nộp theo danh mục webform, tên file chuẩn, kiểm phần mở rộng, MIME, kích thước, file mở được, PDF đã ký hay chưa, mã băm từng file khớp phiên bản cấu hình đã khóa; xuất checklist để bạn tự upload và ký trên cổng.

**Giai đoạn 4: vòng học (song song từ T8)**

1. Nạp biên bản mở thầu và kết quả (đọc qua trình duyệt, `msc_luu_tra_cuu`) cho mọi gói đã chạy.
2. Bảng chỉ số: recall, tỷ lệ AI bị sửa, thời gian so với mốc 3–5 ngày/gói, lỗi bắt được trước khi nộp. Nguồn phản hồi là nhật ký từ 1.16.
3. Chạy lại golden set khi sửa prompt, luật, hoặc khi law-wiki có văn bản mới (bằng skill trong phiên cho đến khi có API).

**Sau MVP / sau cổng 3**

- **Parser gói chào giá trực tuyến rút gọn** (Mẫu 12C TT 79: chỉ Mẫu 01–10, webform 01–06, 07–10 đính kèm). Gặp sớm ở IB2600619054; khung mẫu có trong law-wiki (`references/mau-ho-so-tt79.md`). Làm sau cổng MVP; trước đó gói loại này làm tay.
- **Chấm điểm kỹ thuật:** nhận diện thang điểm, tính điểm thử bằng code, cảnh báo tiêu chí cơ bản phải đạt. Chỉ lập kế hoạch khi đủ HSMT chấm điểm để làm golden set.
- OCR HSMT bản scan.

**Giai đoạn 5: ứng dụng `eliteDesk` (từ T27)**

Chỉ bắt đầu khi qua cổng 3 và có người dùng thật cần giao diện. Phạm vi: duyệt bảng đáp ứng, khóa cấu hình, hồ sơ năng lực, hàng đợi gói, gọi lõi qua MCP. Bật lớp gọi API (`bid_core/llm.py`, API key ở Credential Manager, log chi phí theo HSMT). Chế độ A và C cũng xét ở thời điểm này; chế độ C chỉ chạy cục bộ.

## Golden set và cách đo

- **Thành phần:** 3 HSMT ở giai đoạn 0, 10 HSMT cuối 1b, đa dạng nhóm thiết bị, DOCX hoặc PDF có lớp chữ, kỹ thuật đạt/không đạt, ít nhất 2 HSMT dùng giá đánh giá. Bản scan và HSMT chấm điểm kỹ thuật chưa cần. **Không chọn các bản đẹp nhất.** HSMT mới lấy qua 1.15 vào `HSMT-HSDT/<IB>/`.
- **Gán nhãn (LLM trích trước, bạn duyệt):** trên `Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx` (giữ nguyên, chốt 02/12/2026).
  - Dùng **model hoặc prompt khác** với bản đang được đo để trích nháp.
  - Bạn duyệt/sửa trên bảng tính; mỗi dòng sửa ghi độ tin cậy và lý do. **Bạn vẫn đọc lướt toàn văn phần yêu cầu kỹ thuật và tiêu chuẩn đánh giá để thêm yêu cầu bị sót.**
  - Với **1 trong 3 HSMT đầu**, bạn lập danh sách yêu cầu bắt buộc **trước khi xem bản LLM**.
  - Ước lượng 1–1,5 giờ mỗi HSMT.
- **Chỉ số:** như bảng cổng đo; cộng thời gian chạy (và chi phí API khi bật API).
- **Cách chạy:** `eval/run.py` so kết quả với nhãn, ghi lịch sử điểm theo commit, model, phiên bản prompt.
- **Dữ liệu:** HSMT công khai dùng được; HSDT, cấu hình chào và hồ sơ năng lực chỉ nằm trong `data/`.

### HSMT đã có

| Mã | Chủ đầu tư | Nội dung | Phương pháp | Định dạng | Gợi ý dùng |
| --- | --- | --- | --- | --- | --- |
| IB2600622133 | Sư đoàn 320 / Quân đoàn 34 | Máy siêu âm xách tay màu, hai đầu dò; hợp đồng trọn gói | **Giá đánh giá**; kỹ thuật đạt/không đạt | PDF webform 148 trang + 3 DOCX | Đã chạy trích yêu cầu 03/12/2026 (259 yêu cầu); chưa có golden; bạn đã xem kết quả máy nên không dùng làm bộ gán nhãn độc lập |
| IB2600622367 | BV Bưu Điện | 2 phần: máy X-quang di động; monitor 5 thông số | Giá thấp nhất; đạt/không đạt | PDF 160 trang + 2 DOCX | Golden set #1, **đã duyệt** 02/12/2026; HSMT mẫu cho 1.18 |
| IB2600617857 | BV Phùng Chí Kiên | Vật tư xét nghiệm, thiết bị y tế | Giá thấp nhất; đạt/không đạt | PDF 165 trang + 2 PDF đính kèm | Ứng viên golden #2 hoặc #3, ưu tiên phần thiết bị; hợp làm bộ gán nhãn độc lập vì máy chưa chạy gói này |
| IB2600610309 | BV Ung bướu Nghệ An | Hóa chất, vật tư cho máy AU680, khoảng 200 phần | Giá thấp nhất; đạt/không đạt | PDF 842 trang + Chương V `.rar` (parser đã giải nén) + DOCX | Thử cờ nhãn hiệu cụ thể; quá lớn để gán nhãn trọn |
| IB2600619054 | (tải thử 02/12/2026) | Chào giá trực tuyến rút gọn, 16 phần | — | PDF + Excel | Dùng cho parser Mẫu 12C sau MVP; không vào golden set MVP |

Khoảng trống: mới 2 bộ thiết bị thuần và 1 bộ giá đánh giá. Khi gom đủ 10 bộ, ưu tiên thiết bị thuần ở các nhóm khác và thêm 1 bộ giá đánh giá.

## Rủi ro có thể chặn kế hoạch

| Rủi ro | Ảnh hưởng | Cách xử lý |
| --- | --- | --- |
| Không đủ HSMT thật hoặc thời gian gán nhãn | Không đo được cổng | LLM trích trước để giảm giờ gán nhãn; lấy thêm HSMT qua 1.15 (đã chạy được) |
| Gán nhãn có LLM trước làm golden set thiếu đúng chỗ LLM thiếu | Recall đo được cao hơn thực tế | Model/prompt khác để trích nháp; 1 HSMT gán nhãn độc lập để so |
| 1a chỉ có 5 tuần, trùng nghỉ lễ cuối năm | MVP trễ | 1.1 đã xong sớm; nếu cuối T7 chưa xong 1.6 thì MVP gồm 1.1–1.5 + 1.8, 1.6 chuyển sang 1b |
| Chạy LLM trong phiên Claude Code (không API) | Golden set khó chạy lặp tự động; giới hạn lượt của gói đăng ký | Ghi model, phiên bản prompt, commit mỗi lần chạy; chia HSMT theo chương; bật API khi cần chạy hàng loạt (ngân sách 200 USD/tháng đã chốt) |
| Cổng đổi giao diện hoặc bật reCAPTCHA | Tra cứu và 1.15 chậm lại | Đọc qua trình duyệt nên chỉ cần sửa quy trình; người dùng tự xử lý reCAPTCHA; luôn có đường nhập tay |
| Gặp gói chào giá trực tuyến rút gọn trước khi có parser | Không phân tích tự động được | Làm tay đến sau MVP; khung Mẫu 12C đã có trong law-wiki |
| Dùng sai VNeGP Client Agent hoặc công cụ lách chặn bot | Rủi ro pháp lý, bảo mật, ký nhầm hồ sơ | Cấm trong `CLAUDE.md`; `msc` chỉ tham khảo; không tự nộp, không tự ký |
| OCR kém trên hồ sơ năng lực scan | Sai số liệu | Đo ở 1.9 trên hồ sơ thật, so nhiều công cụ (gồm xlvp, mô hình thị giác); bạn xác nhận từng dòng |
| Văn bản chuyên ngành chưa có nguyên văn | 2.7 yếu | 2.7 chạy chế độ cờ tay từ đầu |
| Dữ liệu cá nhân (Luật 91/2025) | Chặn giai đoạn 3 | Ẩn danh mặc định; tra nghị định hướng dẫn trước giai đoạn 3 |
| Luật đổi giữa chừng | Trích dẫn sai hiệu lực | `law_check_status` theo Điều; ghim commit law-wiki; so 216 Điều và chạy lại golden set khi bump ghim |
| Giấy phép mã nguồn phụ trợ (PyMuPDF AGPL, xlvp chưa có giấy phép) | Vướng khi đóng gói `eliteDesk` | Parser đã dùng pypdfium2 thay PyMuPDF; xlvp chỉ dùng nội bộ, không đưa vào lõi phát hành cho đến khi rõ giấy phép |
| Phạm vi phình ra | Trễ MVP | Yêu cầu mới vào danh sách "sau MVP" |

## Cần bạn chốt

- [x] Chế độ B (nhà thầu) trước (01/12/2026).
- [x] Nhân lực theo đề xuất (01/12/2026).
- [x] HSMT: 4 bộ ở `E:\bidding-AI-assist\HSMT`, lấy thêm qua 1.15; bản scan chưa cần.
- [x] Dữ liệu năng lực: bản scan, bạn gửi sau.
- [x] Ngân sách API 200 USD/tháng (01/12/2026); **tạm chưa dùng API key** (02/12/2026).
- [x] Đánh giá kỹ thuật: MVP chỉ đạt/không đạt; chấm điểm sau cổng 3.
- [x] Không tự upload, không tự ký HSDT (01/12/2026).
- [x] Tra cứu/tải muasamcong qua trình duyệt trên trang công khai; `msc` chỉ tham khảo (02/12/2026).
- [x] Không nạp NĐ 165/2026, NĐ 170/2026 (01/12/2026).
- [x] Parser chào giá trực tuyến rút gọn để sau MVP; bảng cấu hình chào làm từ GĐ1; ưu tiên bằng chứng pháp lý > hãng > báo giá; giữ nguyên sheet gán nhãn golden.
- [ ] Tỷ lệ gói dùng giá đánh giá so với giá thấp nhất (quyết định 2.8 làm sâu đến đâu).
- [ ] Hàng chào thường nhập khẩu hay sản xuất trong nước?
- [ ] Bộ cấu hình hiện có: nhóm nào ưu tiên số hóa (1.19)?
- [ ] Có được gửi PR vào repo law-wiki không? (Không chặn: xử lý trong lớp tra luật.)
- [x] Đóng gói thành plugin Claude Code; bảng TSKT đáp ứng và lập HSDT là skill (07/12/2026).

## Việc tiếp theo (đến hết giai đoạn 0, 20/12/2026)

Phía phát triển:

- [ ] P.1–P.3: khung plugin, tách dữ liệu, cài thử trên máy bạn.
- [x] P.5: MCP `med_*` + skill `tskt-dap-ung` bản đầu cho 2 phần IB2600622367.
- [x] 1.6: chuẩn hóa thông số và đơn vị, ranh giới mặt hàng Chương V PDF; 1.5: nhận diện phương pháp đánh giá (xong 03/12/2026).
- [x] 1.8: kiểm giới hạn 30% "chấp nhận được" trên bảng đáp ứng.
- [x] 1.7: chuyển nốt 8 bộ lọc kiểm toán của quy chuẩn bóc tách (03/12/2026).
- [ ] 0.3 / 1.15: tra cứu + tải thêm 4 mã IB/PL mẫu qua trình duyệt.
- [x] 0.7: xử lý lỗi Điều 4 Luật trong lớp tra luật (04/12/2026).
- [x] 0.8: NĐ 98/2021 (bản hợp nhất 2026), Luật 91/2025 (18/12/2026).

Phía bạn:

- [x] Duyệt golden IB2600622367 (02/12/2026).
- [x] Duyệt 2 golden IB2600622133, IB2600617857 (03/12/2026, chấp nhận nguyên bản nháp).
- [ ] 1 bộ gán nhãn độc lập (trước khi xem kết quả máy).
- [ ] Duyệt bảng cấu hình chào nháp (1.18).
- [ ] Chặn cổng 1234 từ ngoài máy bằng Windows Firewall (spec mục 3.0.1).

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
