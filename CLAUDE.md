# CLAUDE.md — AI hỗ trợ đấu thầu thiết bị y tế

Trả lời và viết tài liệu bằng **tiếng Việt**. Tên biến, hàm, file: tiếng Anh hoặc tiếng Việt không dấu (`snake_case`).

## Dự án là gì

Hệ thống AI giúp **nhà thầu thiết bị y tế** đọc HSMT, lập và rà soát HSDT cho gói **đấu thầu rộng rãi qua mạng, một giai đoạn một túi**. Mọi đầu ra là **bản dự thảo**; người duyệt và ký cuối cùng.

Repo GitHub: `therockmedical/eliteDesk` (private). Lõi Python tên gói `bid_core`, skill `bid-assistant`; app Tauri `eliteDesk` sau này đặt ở `app/` trong cùng repo.

Hiện trạng: xem **`PROGRESS.md`** (theo dõi từng hạng mục plan; cập nhật trong cùng PR khi bắt đầu/xong một hạng mục).

## Tài liệu (đọc trước khi làm)

| File | Nội dung |
|---|---|
| `PROGRESS.md` | Tiến độ theo hạng mục plan, việc chờ người dùng, nhật ký |
| `project-docs/y-tuong-ai-dau-thau-lightrag-v2.10.md` | Spec hiện hành (thiết kế, luồng 0–3, mô-đun thiết bị y tế, rủi ro) |
| `project-docs/Ke-hoach-trien-khai-AI-dau-thau-v1.5.md` | Plan hiện hành (v1.5): 6 giai đoạn, hạng mục + trạng thái, cổng đo, golden set, repo phụ trợ, đóng gói plugin |
| `project-docs/schema/Schema-du-thao-v0.2.md` | Schema dữ liệu đã chốt (nhóm yêu cầu, checklist 3 tầng, bảng cấu hình) |
| `project-docs/boc-tach-hsmt/` | Quy chuẩn chia 6 chunk E-HSMT + `split_ehsmt.py` (nền cho parser 1.1 và bộ cờ 1.7) |
| `project-docs/docs-reverse-egp-agent/` | Báo cáo về VNeGP Client Agent (ký số, tải/upload hồ sơ trên muasamcong); chỉ có ở máy người dùng, không commit |

Khi spec và plan lệch nhau: plan quyết định thứ tự làm, spec quyết định thiết kế. Có quyết định mới thì sửa tài liệu, ghi vào lịch sử phiên bản.

## Kiến trúc

- **Lõi Python thuần** (`bid_core/`): parser, trích xuất, so sánh cấu hình, rules engine, exporter. Chạy được bằng CLI và pytest, không cần Claude Code.
- **MCP server `sidecar-doc`** (`mcp_server/`): wrapper mỏng bọc lõi thành các nhóm công cụ `msc_*`, `law_*`, `hsmt_*`, `cap_*`, `med_*`, `rules_*`, `export_*`.
- **Plugin Claude Code** `bid-assistant` (từ plan v1.5): skill `muasamcong`, `hsmt-analyze`, `tskt-dap-ung`, `hsdt-draft`, `hsdt-review`, `bid-pdca` (`SKILL.md` ngắn; chi tiết ở `references/`; script sinh file ở `scripts/`) + MCP `sidecar-doc`. Dữ liệu ở thư mục làm việc (`BID_HOME`), không nằm trong plugin; `msc` không đưa vào plugin.
- **Nguồn ngoài:**
  - `phongsun01/msc` (riêng tư, commit `3f695c2`): chỉ để tham khảo, **không chạy** (02/12/2026), không còn là submodule (24/12/2026): script tra cứu/lấy token của nó lách chặn bot của cổng. Tra cứu muasamcong đi qua trình duyệt trên trang công khai (`references/tra-cuu-muasamcong.md`).
  - `phongsun01/law-wiki-bidding-v2`: submodule ở `vendor/`, nguồn luật có trạng thái hiệu lực (ghim commit `815241c`, v2.4.2).
    Văn bản dưới luật trong law-wiki cố ý không tách theo Điều: `bid_core/law/` tách lúc chạy (chỉ mục trong eliteDesk), không ghi gì vào law-wiki, không gửi phần tách ngược lên.
  - Clone: `git clone --recurse-submodules`; cập nhật ghim law-wiki là một commit riêng, kèm chạy lại golden set.
- **Lưu trữ:** SQLite (gói thầu, kho năng lực, cấu hình, nhật ký đối chiếu).
- **LightRAG:** chỉ cho tri thức nền, **hoãn đến giai đoạn 2** và chỉ dùng nếu phép thử truy xuất thắng FTS5 + embedding.
- Sau lõi: artifact trực quan; sau cùng app Tauri `eliteDesk` (chỉ khi qua cổng 3).

## Cách làm việc khi viết code

Rút từ 4 nguyên tắc của `multica-ai/andrej-karpathy-skills` (chỉ chép nguyên tắc, không cài plugin):

1. **Nghĩ trước khi viết.** Nêu giả định ra; yêu cầu mơ hồ thì nêu các cách hiểu, chọn cách hợp lý nhất và nói rõ. Chỗ ảnh hưởng thiết kế hoặc thuộc "Câu hỏi còn mở" thì hỏi, không tự giả định. Có cách đơn giản hơn thì nói.
2. **Đơn giản trước.** Viết ít code nhất giải được việc được giao. Không thêm tính năng, cấu hình, lớp trừu tượng "để sau này dùng"; việc ngoài phạm vi ghi vào danh sách "sau MVP" của plan.
3. **Sửa đúng chỗ.** Chỉ đụng phần cần cho yêu cầu; theo đúng phong cách sẵn có; không tiện tay refactor, đổi tên, định dạng lại code bên cạnh. Chỉ dọn phần thừa do chính thay đổi của mình tạo ra; thấy lỗi khác thì ghi lại, không tự sửa lẫn vào PR.
4. **Làm theo đích kiểm được.** Trước khi làm, đặt tiêu chí xong đo được (test, golden set, cột "Xong khi" của plan); với lỗi thì viết test tái hiện trước. Lặp đến khi `pytest -q`, `ruff check .` và golden set liên quan đạt; chưa kiểm được thì nói rõ, không báo là xong.

## Quy tắc bắt buộc

1. **Không dùng RAG để đọc HSMT của gói đang làm.** LLM đọc toàn văn theo chương/mục.
2. **Mọi dòng trích xuất có `block_id` + `quote`**; `quote` được kiểm bằng code (khớp mờ ≥ 0,95). Không khớp → `needs_review`, không bao giờ trình như đã kiểm.
3. **LLM không tự tính số.** Đạt/không đạt năng lực, ngưỡng, ΔG, ưu đãi, bảo đảm dự thầu do rules engine quyết định.
4. **Cờ pháp lý là cờ, không phải kết luận**; mỗi cờ có mức (chặn / cần xem / tham khảo) và trích dẫn Điều/khoản từ `law_*`.
5. **Tra luật đi thẳng vào file Điều** (`law_get_article`, `law_check_status`), không qua RAG. Luôn kiểm trạng thái hiệu lực theo từng Điều (ví dụ NĐ 349/2026 sửa nhiều Điều NĐ 214/2025).
6. **Thuật ngữ:** "chủ đầu tư" cho lựa chọn nhà thầu; "bên mời thầu" chỉ còn cho lựa chọn nhà đầu tư (Luật 90/2025).
7. **Bằng chứng trống thì ghi "chưa có bằng chứng"**, không để LLM viết thay.
8. **Cấu hình chào có phiên bản và được khóa bằng mã băm**; sửa sau khi khóa tạo phiên bản mới kèm bảng khác biệt.
9. **Ưu tiên nguồn bằng chứng: pháp lý > hãng > nhà cung cấp tự soạn** (giấy lưu hành, CO/CQ, chứng chỉ > catalogue/HDSD hãng > báo giá, bảng tự soạn). Dòng chỉ có báo giá là bằng chứng chưa đủ; hai nguồn lệch nhau thì gắn cờ, không tự chọn. Tài liệu tải từ mạng ghi URL + ngày tải (spec 3.4.1.2).

## Dữ liệu và bảo mật

- `data/` (hồ sơ năng lực, HSDT, cấu hình nội bộ) **không commit, không đưa lên nơi chia sẻ**. HSMT là tài liệu công khai, dùng được cho golden set.
- Chỉ gửi lên LLM (API hay phiên Claude Code đều vậy) dữ liệu đã ẩn danh; hồ sơ nhân sự là dữ liệu cá nhân (Luật 91/2025/QH15). HSDT là thông tin mật trước mở thầu.
- **Không ghi token, cookie, PIN vào log, file hay commit.** API key lưu ở Credential Manager hoặc biến môi trường.
- Dịch vụ cục bộ chỉ nghe `127.0.0.1` (không `0.0.0.0`) hoặc có khóa truy cập.
- **Muasamcong:** chỉ đọc trang công khai qua trình duyệt thật, nhịp người dùng. Không gọi API nội bộ của cổng, không dùng lại token reCAPTCHA, không chạy Chrome ẩn/giả User-Agent, không quét hàng loạt; gặp reCAPTCHA thì để người dùng tự xử lý.
- **VNeGP Client Agent (cổng 1234):** không gọi API của agent bằng cách giả header `Origin`, không gọi các endpoint ký số, không giải mã hay vá phần mềm. Tải HSMT đi qua phiên trình duyệt/Playwright của người dùng; **đã chốt (01/12/2026): hệ thống không tự upload, không tự nộp HSDT và không tự ký số**: chỉ chuẩn bị gói nộp, người dùng tự upload, cắm token, nhập PIN và ký trên trang muasamcong.

## Đo và kiểm thử

- Golden set ở `project-docs/golden/` phải có trước khi viết bước trích xuất. `eval/run.py` so kết quả với nhãn và ghi điểm theo commit.
- Chạy lại golden set mỗi lần sửa prompt, schema, luật, model, hoặc khi law-wiki có văn bản mới.
- Ghim model và phiên bản prompt; log token và chi phí cho từng HSMT.
- Cổng MVP (cuối 1b): xem bảng cổng trong plan v1.5. Mọi trường hợp sót yêu cầu bắt buộc đều phân tích nguyên nhân.

## Lệnh

```bash
pip install -e ".[dev,mcp]"     # cài (Python ≥ 3.11)
pytest -q                       # test
ruff check .                    # lint
bid init-db data/bid.sqlite3    # tạo CSDL theo schema
python -m mcp_server.server     # MCP server sidecar-doc (stdio)
bid law "NĐ 214/2025" 79 3     # tra nguyên văn + trạng thái (cần submodule law-wiki)
bid hsmt-import IB... --url ... # nhận E-HSMT vừa tải trên trình duyệt vào HSMT-HSDT/<IB>/
bid msc-watchlist list          # chủ đầu tư theo dõi
bid duyet-nhap HSMT-HSDT/IB... [--file <bảng đã điền>] --nguoi "..."  # nhập quyết định cột I sheet Can_xem vào SQLite
bid sua-doi HSMT-HSDT/IB... --cu HSMT-HSDT/IB.../_ban_00  # HSMT sửa đổi: khối đổi + yêu cầu cần xem lại
bid doi-chieu IB... --goc data   # bằng chứng đổi/mất → kết luận "cần kiểm lại"
bid nang-luc-nhap data/bang-ke.xlsx  # nhập bảng kê năng lực (mẫu references/mau-bang-ke-nang-luc-tt79-4a.xlsx)
bid nlkn HSMT-HSDT/IB... --phan PP...  # tự kiểm năng lực Bảng số 01 (ngưỡng đọc từ HSMT)
bid cau-hinh-khoa IB... data/cau-hinh/<file>.xlsx --nguoi "..."  # khóa cấu hình chào đã duyệt (sheet CauHinh_Chao)
bid cau-hinh-khoa - data/cau-hinh/chuan-hang/<model>.xlsx --chuan-hang --nguoi "..."  # cấu hình chuẩn hãng (1.19)
bid doan nap data/medical-data   # nạp thư viện đoạn catalogue của các model chuẩn hãng (2.2)
bid doan gan data/<file>.json    # gắn câu nguyên văn cho dòng không có mã (code kiểm khớp)
bid doan doi-chieu data/ocr-trang-anh  # trang ảnh: so câu đã chép với bản đọc lại theo cách boc-tach-pdf
bid doan tim "<mã model>" "<từ khóa>"  # tìm đoạn kèm file, trang, loại nguồn
python eval/so_sanh.py           # chấm bộ ca so thông số (2.4)
bid phu-thuoc IB... PP...        # kiểm cấu hình đã khóa theo luật phụ thuộc (2.3); chuẩn hãng: bid phu-thuoc - "<model>"
bid chao chuan-bi HSMT-HSDT/IB... PP... "<model>"  # phiếu việc dựng cấu hình chào (2.5)
bid chao dung HSMT-HSDT/IB... <đề xuất.json>  # cấu hình chào + bảng đáp ứng bản nháp (2.6); cách điền: skills/tskt-dap-ung
bid boc-tach data/ho-so/<thư mục>  # giấy tờ PDF, ảnh scan → chữ từng trang ở data/boc-tach (bước 2 của hsdt-draft)
bid luu-hanh chuan-bi <phiếu.json> <chao-nhap.json>...  # phiếu kiểm số lưu hành (2.7), rồi: bid luu-hanh kiem <phiếu.json> --goi HSMT-HSDT/IB...
bid uu-dai tinh <phiếu.json> --goi HSMT-HSDT/IB...  # ưu đãi hàng Việt Nam, ΔG, xếp hạng (2.8); bang-gia <file.xlsx>: người dùng tự gõ giá
bid hsdt lap HSMT-HSDT/IB... data/hsdt/IB.../ke-hoach.json  # E-HSDT nháp + gói nộp (GĐ3): skills/hsdt-draft
bid hsdt kiem data/hsdt/IB.../goi-nop  # kiểm lại gói ngay trước khi người dùng tự nộp
```

Chấm golden: `python eval/run.py HSMT-HSDT/<IB> --golden project-docs/golden/<IB>-gan-nhan.xlsx`, bảng cổng: `python eval/cong.py`. Cấu trúc: `bid_core/` lõi, `mcp_server/` wrapper MCP, `references/` schema JSON, `rules/` bộ luật YAML, `project-docs/golden/` golden set, `eval/trich/` kết quả trích đã lưu, `data/` dữ liệu nội bộ (không commit). HSMT mẫu để ở `HSMT-HSDT/` (không commit).

## Câu hỏi còn mở (đừng tự giả định khác)

Đã chốt (01/12/2026): **chế độ B (nhà thầu)** trước; 1 người phát triển 20–25 giờ/tuần, người dùng 4–6 giờ/tuần gán nhãn; ngân sách API 200 USD/tháng; MVP chỉ xử lý kỹ thuật đạt/không đạt (chấm điểm để sau cổng 3); bảng cấu hình chào làm từ giai đoạn 1 (1.18); HSMT đầu vào là DOCX hoặc PDF có lớp chữ (chưa làm OCR HSMT); không tự upload, không tự ký HSDT. Đã chốt (02/12/2026): **tạm chưa dùng API key**; việc cần LLM chạy trong phiên Claude Code theo gói đăng ký (skill gọi MCP `sidecar-doc`), lõi Python chỉ làm việc tất định; lớp gọi API để khi build ứng dụng. HSMT mẫu ở `HSMT-HSDT/<mã IB>/`; hồ sơ năng lực là bản scan (người dùng gửi sau, để ở `data/`). Gán nhãn golden set trên `project-docs/Mau-gan-nhan-golden-set-HSMT-v1.1.xlsx`. Chưa chốt: có được gửi PR vào repo `msc` và law-wiki không (nếu chưa, dùng patch tạm trong repo này).
