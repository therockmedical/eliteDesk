# Tiến độ — AI hỗ trợ đấu thầu thiết bị y tế

Cập nhật: 03/12/2026. Theo plan v1.4 (`project-docs/Ke-hoach-trien-khai-AI-dau-thau-v1.4.md`). Mỗi lần xong hoặc bắt đầu một hạng mục thì sửa file này trong cùng PR.

Ký hiệu: ✅ xong · 🔄 đang làm · ⏳ chờ người dùng · ⬜ chưa bắt đầu · ⏸ hoãn

## Mốc

| Giai đoạn | Thời gian | Cổng | Trạng thái |
|---|---|---|---|
| 0. Khung lõi | 30/11 – 20/12/2026 | Tra cứu muasamcong qua trình duyệt, gọi được `law_*`; 20/20 Điều mẫu; 3 HSMT gán nhãn | 🔄 |
| 1a. MVP | 21/12/2026 – 24/01/2027 | 1 HSMT thật → bảng yêu cầu + `quote` + bảng đáp ứng nháp | ⬜ |
| 1b. Hoàn thiện GĐ1 | 25/01 – 21/02/2027 | Cổng GĐ1 trên 10 HSMT | ⬜ |
| 2. Cấu hình chào + rà soát | 22/02 – 18/04/2027 | Dùng thật trên 2 gói | ⬜ |
| 3. Lập HSDT | 19/04 – 30/05/2027 | Giảm ≥ 50% so với mốc 3–5 ngày/gói (đọc HSMT + làm HSDT) | ⬜ |
| 5. App `eliteDesk` | Từ 31/05/2027, chỉ khi qua cổng 3 | — | ⏸ |

## Giai đoạn 0

| # | Hạng mục | Trạng thái | Ghi chú / đầu vào |
|---|---|---|---|
| 0.1 | Repo, submodule, CI, `CLAUDE.md` | ✅ | PR #1–#3; thêm 4 nguyên tắc viết code (02/12/2026). CI không clone submodule (repo `msc` riêng tư) |
| 0.2 | Lõi `bid_core` + MCP server mỏng + lớp gọi LLM (ghim model, log token) | ✅ | Lõi + MCP đã chạy (`law_*`, `hsmt_parse`, `msc_luu_tra_cuu`, `msc_hsmt_import`). Lớp gọi API ⏸ hoãn (02/12/2026): LLM chạy trong phiên Claude Code theo gói đăng ký, chưa dùng API key |
| 0.3 | Tra cứu muasamcong (`msc_*`) | 🔄 | **Đổi hướng 02/12/2026**: gỡ lớp bọc API ẩn của `vendor/msc` (PR #5) vì `msc` lách chặn bot của cổng (Chrome ẩn giả UA, dùng lại token reCAPTCHA). Thay bằng tra cứu trên trang công khai qua trình duyệt (không cần đăng nhập): `references/tra-cuu-muasamcong.md`; `msc_luu_tra_cuu` lưu kết quả kèm URL + thời điểm, `msc_watchlist` ở SQLite bid_core. Còn thử trên 5 mã IB/PL mẫu |
| 0.4 | Patch `msc_token_service` chỉ nghe `127.0.0.1` | ⏸ | Không còn cần: hệ thống không chạy dịch vụ token của `msc` (đã gỡ `bid msc-token-service` cùng lớp bọc 0.3) |
| 0.5 | Tách Điều NĐ 214/2025, NĐ 349/2026, TT 79/2025, TT 134/2026 (20 Điều mẫu trước) | ✅ | `bid_core/law/corpus.py`. Tách hết 216 Điều (146 + 28 + 35 + 7), anchor tới khoản/điểm, quan hệ "NĐ 349 sửa Điều X NĐ 214" theo khoản. 20/20 Điều mẫu đạt (`eval/golden/law_20_dieu_mau.json`, gồm Điều 79 đã sửa, Điều 26 chưa sửa). TT 79, TT 134, NĐ 349 đọc từ `raw/` vì bản trong `wiki/` là tóm tắt |
| 0.6 | `law_get_article`, `law_check_status` | ✅ | `bid_core/law/tra_cuu.py` + MCP + CLI `bid law`. Trả nguyên văn gốc, nguyên văn phần sửa đổi (chưa hợp nhất), trạng thái theo Điều/khoản, cảnh báo chuyển tiếp theo `ngay`. Thêm `law_verify_quote` (khớp mờ ≥ 0,95) cho cờ 1.7 |
| 0.7 | Sửa 3 lỗi dữ liệu law-wiki (patch tạm) | 🔄 | Lỗi (2) superseded NĐ 24 và (3) trạng thái theo Điều NĐ 214 đã xử lý trong lớp tra luật. Còn lỗi (1) Điều 4 Luật (law-wiki v2.4.0 khôi phục toàn văn Điều 4 **TT 79**, không phải Điều 4 Luật). Thấy thêm: `wiki/documents` của TT 79, TT 134 là tóm tắt; file chương NĐ 214 có callout `> [!NOTE]` do wiki thêm (đã loại khi trích) |
| 0.8 | Nguyên văn NĐ 98/2021 + sửa đổi, TT 14/2023/TT-BYT, Luật 91/2025 | ⬜ | |
| 0.9 | Schema v0.2 (SQLite + JSON Schema) | ✅ | `bid_core/schema.sql`, `references/hsmt_extract.schema.json`, `project-docs/schema/Schema-du-thao-v0.2.md`; thêm `loai_nguon` bằng chứng (PR #3) |
| 0.10 | Golden set 3 HSMT | ⏳ | IB2600622367 người dùng duyệt 02/12/2026 (`project-docs/golden/IB2600622367-gan-nhan.xlsx`, bỏ hậu tố `-nhap`); nháp 2 HSMT nữa (03/12/2026, Claude đọc thẳng toàn văn, chờ người dùng soát dòng tô vàng): `IB2600622133-gan-nhan-nhap.xlsx` (siêu âm, giá đánh giá; 97 yêu cầu, 21 thông số, 11 dòng cần duyệt) và `IB2600617857-gan-nhan-nhap.xlsx` (vật tư, PDF; yêu cầu chung + mặt hàng 1–20/73 + Mục 3; 113 yêu cầu, 24 thông số, 33 dòng cần duyệt). Cả ba golden cùng họ model với hệ thống: chưa có golden gán nhãn độc lập. Giữ nguyên sheet `Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx` (chốt 02/12/2026) |
| 0.11 | Khảo sát tải HSMT | ✅ | Không cần HAR: theo skill `tai-hsmt` của người dùng (kiểm chứng 01/12/2026), E-HSMT là 1 PDF hệ thống sinh + Excel phạm vi cung cấp, tải trên trình duyệt sau khi người dùng tự đăng nhập. Quy trình: `references/tai-hsmt.md` |
| 0.12 | Baseline làm tay | ⏸ | Bỏ (03/12/2026, người dùng quyết định): không bấm giờ làm tay. Mốc so sánh do người dùng đưa: mỗi gói đọc HSMT + làm HSDT mất khoảng 3–5 ngày |

## Giai đoạn 1a / 1b

| # | Hạng mục | Trạng thái | Ghi chú / đầu vào |
|---|---|---|---|
| 1.1 | Parser: chuyển `split_ehsmt.py` vào `bid_core`, `block_id` ổn định | ✅ | `bid_core/parser/`, lệnh `bid parse`, MCP `hsmt_parse`. DOCX + PDF có lớp chữ (pypdfium2, bỏ PyMuPDF AGPL) + phụ lục XLSX; PDF scan báo "cần OCR". `block_id`: `CV:n` (DOCX), `WF:trang.n` (PDF), `CV2:sheet!ô` (XLSX); NFC + offset. Chạy thật 4 HSMT: đủ bản đồ trang, meta, 202 lô + bảo đảm dự thầu, giải nén .rar lồng; golden IB2600622367 khớp 188/188. Còn để 1.6: Chương V PDF chưa tách ranh giới mặt hàng (IB2600617857), một dòng hai thông số, toán tử cho danh sách. 8 bộ lọc kiểm toán và Excel TSKT_SO_SANH vẫn ở script gốc (1.7, 1.8) |
| 1.2 | Trích yêu cầu (skill trong phiên Claude Code) | 🔄 | `references/trich-yeu-cau.md` (prompt `trich-yeu-cau/v1`), `bid extract-prepare/-save/-check`, MCP `hsmt_extract_*`, schema v0.3. IB2600622367: 310 yêu cầu, 136 thông số; recall golden 142/142 (loại trừ 2/2, cốt lõi 21/21), thông số sai 2/40 (5%). Golden do Claude soạn, người dùng đã duyệt. HSMT thứ hai IB2600622133 (máy siêu âm, 1 phần) chạy 03/12/2026: 259 yêu cầu, 98 thông số, 357/357 quote khớp, 30 dòng `Can_xem`; hàng đợi độ phủ bắt 13 dòng LLM bỏ sót (ưu đãi, chứng từ, phạt, tranh chấp), đã bổ sung. Golden nháp 03/12/2026: recall 96/97 (sót CV:100 "Chế độ hậu xử lý: Có"; loại trừ 1/1, cốt lõi 15/15), sau hàng đợi 97/97, thông số sai 0/21, phương pháp đúng. IB2600617857 chưa chạy trích. `TSKT_SO_SANH.xlsx` có sheet đầu `Can_xem` (IB2600622367: 38 dòng) để người duyệt chỉ xem dòng cần quyết định |
| 1.3 | Kiểm `quote` bằng code | ✅ | `bid_core/extract/quote.py`: NFC, khớp đúng hoặc mờ ≥ 0,95, kéo sang tối đa 4 khối sau, lưu offset; không khớp → `needs_review`, `check` dừng nếu còn quote sai mà không `needs_review`. IB2600622367: 446/446 quote khớp |
| 1.4 | Kiểm độ phủ tất định | ✅ | `kiem_do_phu`: khối có từ khóa bắt buộc/toán tử và dòng TSKT regex chưa gắn yêu cầu → hàng đợi duyệt (cao/trung bình/thấp). Golden nháp: không yêu cầu nào lọt cả hai bước |
| 1.5 | Nhận diện phương pháp đánh giá | ✅ | `bid_core/extract/phuong_phap.py`, chạy trong `extract-prepare` (báo sớm `pham_vi_mvp`) và `extract-check` (`ket_qua.json` → `phuong_phap_danh_gia`, dòng tiêu đề sheet `Can_xem`). Tất định, không cần LLM: đọc dòng E-BDL "Đánh giá về kỹ thuật/tài chính: ...", Mục 3, 4 Chương III, phương thức; bằng chứng `block_id` + nguyên văn khối; bỏ câu chỉ dẫn mẫu "đạt/không đạt hoặc phương pháp chấm điểm". Nguồn lệch nhau hoặc không thấy → `needs_review` (dòng đầu `Can_xem`); kỹ thuật chấm điểm hoặc không phải một giai đoạn một túi → `ngoai_pham_vi`. Đọc thêm ngưỡng "chấp nhận được" (30%) cho 1.8. Đúng 4/4 HSMT: IB2600622367 (golden), IB2600617857 giá thấp nhất; IB2600622133 giá đánh giá; IB2600610309 giá thấp nhất; cả 4 kỹ thuật đạt/không đạt |
| 1.6 | Trích bảng thông số, chuẩn hóa đơn vị | ✅ | `bid_core/extract/chuan_hoa.py`: mỗi thông số có `chuan_hoa` {trạng thái, toán tử, min/max hoặc danh sách theo đơn vị chuẩn}; số kiểu Việt Nam, khoảng, kích thước "14 x 17", cộng "5 giờ 30 phút" = 5,5 h, 1 năm = 12 tháng; bảng ~30 đại lượng (không dùng `pint`); đơn vị lạ → `khong_ro_don_vi`, không đoán; "220V, 50Hz" → `can_tach` (`needs_review`); "Dải ..." `trong_khoang` → `bao_phu`. `quy_doi()` dùng lại cho giá trị chào (2.4): thử trên bản nháp cấu hình chào IB2600622367, 23/24 dòng có số quy được về cùng đơn vị với yêu cầu. `bid_core/extract/mat_hang.py`: ranh giới mặt hàng Chương V PDF theo Biểu phạm vi cung cấp, lô có dòng `### Mặt hàng n`, yêu cầu có `mat_hang` (IB2600617857: 73/73). Prompt `trich-yeu-cau/v2` (toán tử danh sách, dải đo, giữ nguyên văn giá trị). Golden IB2600622367 sau khi trích lại chunk TSKT bằng v2: recall 142/142, thông số sai 1/40 (2,5%), quote 100%. Golden CV:170 sửa thành `co` theo người dùng chốt 03/12/2026 ("tối thiểu có 2 mức" là phải có đủ cả 2 mức): thông số sai 0/40 |
| 1.7 | Cờ pháp lý / kiểm toán (nền: 8 bộ lọc của script) | 🔄 | `bid_core/extract/co.py`: luật tất định (nhãn hiệu, xuất xứ G7, giấy phép bán hàng, địa bàn, hồ sơ ngoài webform) + cờ LLM; căn cứ NĐ 214 Đ26, TT 79 Đ26 tra qua `bid law`, cờ chưa đối chiếu được căn cứ ghi rõ. Golden nháp 5/6 cờ (sót CV:104 dẫn TT 59/2025). Chưa có Luật Đấu thầu trong law-wiki; 8 bộ lọc của script chưa chuyển hết |
| 1.8 | Bảng đáp ứng nháp (`TSKT_SO_SANH.xlsx`) | ✅ | `bid_core/extract/xuat.py`: `TSKT_SO_SANH.xlsx` (checklist nộp thầu, audit làm rõ, TSKT so sánh, cần xem lại) + nhận diện mẫu đáp ứng của HSMT (IB2600622367: Mẫu 21C, một file mỗi phần). TSKT_SoSanh thêm cột "Giá trị chuẩn hóa (code)" (nhóm cột thu gọn), tên hàng hóa theo ranh giới mặt hàng. Kiểm giới hạn "chấp nhận được": `bid_core/extract/chap_nhan.py`, lệnh `bid kiem-chap-nhan`, MCP `hsmt_kiem_chap_nhan`: đọc cột Đánh giá của bảng đã điền, đếm theo (phần, nhóm yêu cầu Chương V), so ngưỡng % của HSMT, báo nhóm vượt và dòng "chấp nhận được" đặt trên tiêu chí cơ bản/điều kiện loại trừ → `kiem_chap_nhan_duoc.json`. Giả định: một nhóm yêu cầu Chương V = một tiêu chí tổng quát. Nhận cả bảng chào đáp ứng HSMT tự đặt không có "Mẫu số" (IB2600622133); mẫu xuất một dòng HSMT một dòng |
| 1.9 | Kho năng lực tối thiểu (hồ sơ scan) | ⏳ | Người dùng gửi hồ sơ năng lực sau; 1b |
| 1.15 | Tải HSMT | 🔄 | Làm sớm: `msc_hsmt_import` / `bid hsmt-import` nhận file vừa tải vào `HSMT-HSDT/<IB>/` (PDF phải đúng mã IB, sha256, `manifest.json` có URL + thời điểm tải, không ghi đè). Việc bấm tải do agent điều khiển trình duyệt. Chạy thật 02/12/2026 trên IB2600619054 (CGTTRG, 16 phần): tra cứu + tải + nhận file đạt, không cần đăng nhập; `hsmt_parse` chưa tách được loại chào giá rút gọn (chỉ có Mẫu 01–10). Còn thử thêm 4 mã |
| 1.10–1.16 (còn lại) | Rules engine, nhật ký, skill, đo cổng, HSMT sửa đổi, XLSX hai chiều | ⬜ | 1b |
| 1.17 | Checklist nộp thầu 3 tầng | ⬜ | |
| 1.18 | Cấu hình chào tối thiểu (2 phần của 1 HSMT mẫu) | 🔄 | Bản nháp làm tay ở `data/cau-hinh/` trên máy (không commit vì là nội dung HSDT). Các giả định tạm đã được người dùng chốt; bằng chứng xếp theo pháp lý > hãng > báo giá. Chờ người dùng duyệt rồi mới khóa; code dựng cây cấu hình chưa viết |
| 1.19 | Thư viện cấu hình chuẩn hãng (3–5 model) | ⬜ | Catalogue ở `data/medical-data/` (không commit) |

## Chờ người dùng

- Soát 2 golden nháp (chỉ dòng tô vàng "Cần duyệt? = Có"): `project-docs/golden/IB2600622133-gan-nhan-nhap.xlsx`, `IB2600617857-gan-nhan-nhap.xlsx` (0.10).
- Chặn cổng 1234 trên Windows Firewall. (API key: hoãn đến khi build ứng dụng.)
- Duyệt bảng cấu hình chào (1.18); bổ sung giấy tờ pháp lý còn thiếu (ghi trong file nháp).

## Nhật ký

- 03/12/2026: đổi tên thư mục hồ sơ gói `HSMT/` → `HSMT-HSDT/` (người dùng yêu cầu): mỗi mã IB một thư mục chứa HSMT, kết quả trích (`_parsed/extract/`) và về sau HSDT của gói. Thư mục này không commit.
- 03/12/2026: xong 1.5 (phương pháp đánh giá, bằng code) và 1.6 (chuẩn hóa thông số, đơn vị; ranh giới mặt hàng Chương V PDF), prompt lên `trich-yeu-cau/v2`. Kết quả LLM lần trước của IB2600622367, IB2600622133 không còn (máy cloud cũ); dựng lại từ `TSKT_SO_SANH.xlsx` đã xuất để chạy lại, chunk TSKT của IB2600622367 trích lại bằng v2. IB2600610309: chưa giải nén được `Chương V2511.rar` trong máy cloud (thiếu công cụ rar).
- 03/12/2026: bỏ bước baseline làm tay (0.12); dùng ước lượng của người dùng 3–5 ngày/gói (đọc HSMT + làm HSDT) làm mốc so cho cổng giai đoạn 3. Không còn giữ HSMT nào chưa chạy máy.
- 03/12/2026: plan v1.4 thêm mục **Checklist tiến độ** (thay mục Hiện trạng) và cập nhật trạng thái theo PR #14–#17.
- 03/12/2026: người dùng chọn xem ngay kết quả máy của IB2600622133; baseline tay (0.12) chuyển sang gói khác, dự kiến IB2600617857.
- 03/12/2026: 1.8 xong (kiểm giới hạn "chấp nhận được"); golden nháp IB2600622133 và IB2600617857. IB2600617857 cho "chấp nhận được" với kích thước/dung tích/khối lượng sai số ± 5% khi không có ≥/≤ (M3:2.3): ghi chú cho bước đánh giá.
- 03/12/2026: chạy trích yêu cầu trên IB2600622133. Sửa lõi: nhận bảng chào đáp ứng không có "Mẫu số" (theo tiêu đề "BẢNG ... ĐÁP ỨNG"), mẫu xuất gộp yêu cầu nguyên tử cùng dòng HSMT, dòng TSKT mà LLM xếp "không phải yêu cầu" (tiêu đề nhóm) hạ từ ưu tiên cao xuống trung bình. Golden IB2600622367 không đổi.
- 02/12/2026: người dùng duyệt golden IB2600622367; `TSKT_SO_SANH.xlsx` thêm sheet đầu `Can_xem` gom yêu cầu cần duyệt, cờ chặn/cần xem và khối chưa trích ưu tiên cao/trung bình; cột kiểm của code thu gọn, mọi sheet có bộ lọc.
- 02/12/2026: trích yêu cầu HSMT (1.2–1.4, phần đầu 1.7, 1.8) chạy thật trên IB2600622367 trong phiên Claude Code; `eval/run.py` chấm với golden nháp (khớp theo `block_id`). Lệch còn lại: "5 giờ 30 phút" và "5,5" cần chuẩn hóa đơn vị (1.6); toán tử `co`/`thuoc_danh_sach` ở CV:170. F1 không đuôi file chưa đọc được.
- 02/12/2026: plan lên v1.4 (đổi tên file `-v1.1.md` → `-v1.4.md`): thêm mục Hiện trạng, cột trạng thái, mục Repo phụ trợ (law-wiki v2.4.2; xlvp chỉ cho OCR hồ sơ năng lực scan và soát định dạng Word HSDT, không chuyển HSMT sang Markdown; msc chỉ tham khảo), danh sách sau MVP (parser chào giá rút gọn Mẫu 12C, chấm điểm kỹ thuật, OCR HSMT). `CLAUDE.md` thêm 4 nguyên tắc viết code rút từ `multica-ai/andrej-karpathy-skills` (không cài plugin).
- 02/12/2026: cập nhật ghim law-wiki `9fff129` → `815241c` (v2.4.0–v2.4.2: anchor Điều/Mục cho NĐ 214, NĐ 349, TT 79, TT 134; bộ mẫu TT 79 gồm 4A E-HSMT hàng hóa, 12C chào giá trực tuyến rút gọn, 14A/14B; mẫu thẩm định TT 134). Nguyên văn và khoản/điểm 216 Điều không đổi, 20/20 Điều mẫu và toàn bộ test đạt. Ghi chỉ dẫn mẫu ở `references/mau-ho-so-tt79.md` (đầu vào cho 1.1 loại chào giá rút gọn, 1.7, 1.17). Xem repo `phongsun01/xlvp` (bộ công cụ văn phòng: bóc tách PDF có OCR, soạn/soát DOCX theo NĐ 30, làm sạch Excel; chưa có giấy phép cho phần mã của tác giả): không thay parser HSMT; để dành làm ứng viên OCR hồ sơ năng lực scan (1.9) và kiểm định dạng văn bản HSDT xuất ra (GĐ3).
- 02/12/2026: thử thật tra cứu + tải IB2600619054 trên Chrome người dùng (không đăng nhập): đạt; parser chưa hỗ trợ gói chào giá trực tuyến rút gọn.
- 02/12/2026: gỡ lớp bọc API ẩn `msc_*` và dịch vụ token (lách chặn bot của cổng); tra cứu và tải chuyển sang trình duyệt trên trang công khai, không cần đăng nhập.
- 02/12/2026: tích hợp quy trình tải E-HSMT (`references/tai-hsmt.md`) + `msc_hsmt_import`; 0.11 xong không cần HAR.
- 02/12/2026: chốt tạm chưa dùng API key; LLM chạy trong phiên Claude Code (skill + MCP), `bid_core/llm.py` hoãn (plan v1.3).
- 01/12/2026: 0.4 xong (dịch vụ token chỉ loopback + khóa); 0.3 có lớp bọc `msc_*` + test giả lập, chờ test thật. Ghi nhận lỗi phía `msc` (không sửa): token nằm trong URL/tham số `curl` (lộ qua danh sách tiến trình), `dispatcher.py` gọi `msc_pl_lookup.py` thiếu `--pl`, `msc_exp_unified.py` luôn ghi vào `vendor/msc/reports`, login dùng `muasamcong.mpi.gov.vn` còn API dùng `muasamcong.mof.gov.vn`.
- 01/12/2026: parser 1.1 xong (chạy thử 3 vòng trên 4 HSMT thật); sửa 2 `block_id` lệch trong golden nháp IB2600622367.
- 01/12/2026: repo + CI; schema v0.2 theo quy chuẩn bóc tách; cấu hình chào dời lên GĐ1; quy tắc ưu tiên nguồn bằng chứng (pháp lý > hãng > NCC tự soạn); bản nháp cấu hình chào đầu tiên (lưu ở `data/`).
- 01/12/2026: tách Điều + tra luật (0.5, 0.6) cho NĐ 214/2025, NĐ 349/2026, TT 79/2025, TT 134/2026; CI lấy submodule law-wiki (công khai) để chạy test. Người dùng chốt: không nạp NĐ 165/2026 và NĐ 170/2026 (cũng sửa NĐ 214 nhưng ít liên quan đấu thầu), không cảnh báo về hai văn bản này.
- 01/12/2026: làm rõ theo thiết kế law-wiki: văn bản dưới luật không tách theo Điều trong wiki; eliteDesk chỉ tách lúc chạy, không ghi vào law-wiki, bỏ ý gửi phần tách ngược lên.
