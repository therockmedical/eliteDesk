# Ý tưởng: Hệ thống AI hỗ trợ đấu thầu (HSMT → HSDT → Rà soát) trên nền LightRAG

> Phiên bản: 2.10 (01/12/2026): bổ sung tải E-HSMT và chuẩn bị nộp E-HSDT dựa trên báo cáo VNeGP Client Agent; lịch sử các phiên bản trước ở Phụ lục cuối tài liệu.
> Trạng thái: Ý tưởng / thiết kế sơ bộ, chưa triển khai
> Bổ sung 01/12/2026 (vẫn bản 2.10): thứ tự ưu tiên nguồn bằng chứng pháp lý > hãng > nhà cung cấp tự soạn (mục 3.4.1.2).
>
> Ghi chú bản 2.10: (1) thêm mục 3.0.1 tải E-HSMT, đọc biên nhận nộp thầu, chuẩn bị gói nộp E-HSDT, ranh giới không tự upload/không tự ký, lưu ý bảo mật VNeGP Client Agent; (2) thêm `msc_hsmt_download`, `msc_hsdt_prepare` vào mục 9.1; (3) thêm 3 rủi ro ở mục 10; **đã chốt: hệ thống không tự upload, không tự ký E-HSDT**; (4) cập nhật câu hỏi 14 (mục 13); (5) lộ trình chi tiết chuyển sang plan v1.1 (`Ke-hoach-trien-khai-AI-dau-thau-v1.1.md`), mục 11 giữ làm tóm tắt.

---

## 1. Mục tiêu

Dùng AI để:

1. **Đọc và phân tích HSMT**: trích yêu cầu bắt buộc, tiêu chí đánh giá, rủi ro, sinh checklist.
2. **Lập HSDT**: đối chiếu yêu cầu với năng lực nhà thầu, soạn bản thảo, chỉ ra khoảng trống.
3. **Rà soát HSDT**: kiểm tra đáp ứng HSMT, nhất quán nội bộ, tuân thủ pháp luật, ước tính điểm.
4. **Riêng với gói thiết bị y tế (mục 3.4): lập cấu hình thiết bị (cấu hình yêu cầu cho chủ đầu tư, cấu hình chào cho nhà thầu), so sánh cấu hình, lập bảng đáp ứng**, đây là phần kỹ thuật quyết định trúng hay trượt của gói thiết bị y tế, không gộp chung vào checklist chung được.

Nguyên tắc xuyên suốt: **mọi đầu ra là bản dự thảo**, con người rà soát, phê duyệt và ký cuối cùng.

### 1.1. Tóm tắt chức năng của dự án

Dự án ghép bốn thành phần: **`/msc`** (dữ liệu từ cổng Mua sắm công), **law-wiki-bidding-v2** (nguồn luật có hiệu lực), **tvpl** (quy trình lập luận pháp lý) và **LightRAG** (tri thức nền). Phần bid-assistant bổ sung lớp đọc HSMT, lập và rà soát HSDT.

| Nhóm | Chức năng | Thành phần chính |
|---|---|---|
| **A. Thu thập, theo dõi** | Theo dõi TBMT mới theo danh sách đơn vị; mở hồ sơ gói thầu từ mã IB/PL (thông tin gói, kế hoạch lựa chọn nhà thầu, hạn nộp); xem biên bản mở thầu, kết quả; tìm giá dự thầu theo thiết bị, hãng, xuất xứ; báo qua Telegram/Zalo | `/msc` |
| **B. Phân tích HSMT** | Đọc toàn văn, trích yêu cầu, tiêu chí, rủi ro; nhận diện phương pháp đánh giá; checklist; gắn cờ pháp lý (nhãn hiệu cụ thể, điều kiện hạn chế cạnh tranh) | LLM đọc toàn văn, Docling, rules |
| **C. Căn cứ pháp luật** | Trích dẫn đúng Điều/Khoản, kiểm tra hiệu lực và chuyển tiếp; gợi ý Điều liên quan từ yêu cầu HSMT; lập luận tình huống chưa rõ theo thời điểm và xung đột văn bản | law-wiki (nguồn), LightRAG `phap_luat` (ứng viên), tvpl (quy trình) |
| **D. Lập, rà soát HSDT** | Ánh xạ yêu cầu → bằng chứng trong kho năng lực có cấu trúc; báo khoảng trống; soạn biểu mẫu, thuyết minh; rà soát nhất quán, chấm thử; xuất DOCX/XLSX | LightRAG `nang_luc_nha_thau`, rules engine, exporter |
| **E. Thiết bị y tế** | Lập cấu hình yêu cầu hoặc cấu hình chào, so sánh cấu hình, bảng đáp ứng, kiểm tra tương đương, phân loại và số lưu hành, cờ cạnh tranh giữa các hãng; giá tham chiếu từ dữ liệu MSC | Mô-đun 3.4, LightRAG `thiet_bi_y_te`, `/msc` |
| **F. Học hỏi (PDCA)** | Nhật ký đánh giá, golden set; nạp kết quả thật (ai trúng, giá bao nhiêu) từ MSC vào `hsmt_hsdt_cu`; wiki bài học | Mục 7 |

Mọi chức năng được phơi ra qua **skill + MCP** (mục 9.1), nên dùng được từ Claude Code, Claude Desktop hoặc Hermes; ứng dụng desktop làm sau, chỉ là lớp giao diện (mục 9.2).

---

## 2. Nguyên tắc thiết kế

| # | Nguyên tắc | Lý do |
|---|---|---|
| 1 | **Không dùng RAG để đọc HSMT của gói đang làm.** Cho LLM đọc toàn văn theo chương/mục. | Truy xuất theo chunk dễ sót yêu cầu bắt buộc. Với HSMT, bỏ sót một yêu cầu là rủi ro bị loại. |
| 2 | **LightRAG dùng cho tri thức nền**: pháp luật, năng lực nhà thầu, HSMT/HSDT cũ. | Đây là kho lớn, nhiều quan hệ, cần tra cứu có chọn lọc. |
| 3 | **Tách workspace theo mục đích và theo gói thầu.** | Tránh lẫn thông tin giữa các gói, giữa luật và hồ sơ nội bộ. |
| 4 | **Mọi kết luận phải có trích dẫn nguồn** (file, trang, Điều/Khoản). | Người dùng kiểm chứng được. |
| 5 | **Human-in-the-loop**: AI đề xuất, người quyết định. | Trách nhiệm pháp lý thuộc về nhà thầu. |
| 6 | **Năng lực nhà thầu là dữ liệu có cấu trúc, đạt/không đạt do bộ luật cứng quyết định** (mục 6). | Số liệu và ngưỡng cần chính xác, lặp lại được; LLM không tự tính. |
| 7 | **Vận hành theo PDCA, có nhật ký đánh giá** (mục 7). | Hệ thống tốt lên qua từng gói thầu, có số liệu để chứng minh. |
| 8 | **Thiết bị y tế là lĩnh vực ưu tiên, xử lý bằng mô-đun riêng** (mục 3.4). | Cấu hình, thông số kỹ thuật và số lưu hành không thể kiểm bằng checklist chung; sai một thông số có thể bị loại, thiếu một phụ kiện thì máy không chạy được. |
| 9 | **Cờ cảnh báo, không kết luận pháp lý.** Các vấn đề như nêu nhãn hiệu cụ thể, yêu cầu giấy phép bán hàng, thông số định hướng một hãng chỉ được gắn cờ cho người duyệt. | Kết luận vi phạm hay không thuộc người có thẩm quyền; hệ thống chỉ giúp không bỏ sót. |
| 10 | **Cấu hình thiết bị là dữ liệu có cấu trúc, có phiên bản và được khóa khi nộp** (mục 3.4.1). | Model, số lượng, thông số phải thống nhất giữa cấu hình, bảng giá, thuyết minh và catalogue; mỗi lần sửa phải truy vết được. |
| 11 | **Dùng thuật ngữ theo luật hiện hành:** "chủ đầu tư" cho lựa chọn nhà thầu; "bên mời thầu" chỉ còn cho lựa chọn nhà đầu tư. | Tránh gán sai vai; tài liệu cũ và Q&A cũ vẫn dùng "bên mời thầu" nên cần ánh xạ thuật ngữ (mục 5.6). |
| 12 | **Dữ liệu chỉ rời máy theo danh mục được phép.** Hồ sơ nhân sự (CV, bằng cấp, giấy tờ tùy thân) là dữ liệu cá nhân; HSDT là thông tin mật trước mở thầu. | Luật Bảo vệ dữ liệu cá nhân (Luật 91/2025/QH15, hiệu lực 01/01/2026) áp dụng khi gửi dữ liệu lên API ở nước ngoài; mặc định ẩn danh trước khi gửi LLM (mục 10, 12.3). |

---

## 3. Các luồng chức năng (Luồng 0 đến 3) và mô-đun thiết bị y tế

### 3.0. Luồng 0. Tiếp nhận gói thầu từ MSC (đầu vào)

Dùng skill `/msc` có sẵn, không viết lại. Nguồn: repo riêng `phongsun01/msc` (đã đọc commit `3f695c2`, 30/11/2026; bản cài trong Hermes nằm ở `hermes-agent/skills/productivity/msc`). Bid-assistant gắn repo `msc` bằng submodule, ghim commit.

**Hiện trạng `/msc` (đã đọc mã, chưa chạy):**
- Lệnh qua `lib/msc_mvp_router.py`: `msc tbmt <n> <đơn vị>` hoặc `msc tbmt <IB...>`; `msc kh <n> <đơn vị>` hoặc `msc kh <PL...>`; `msc <tab> <từ khóa>` tra giá dự thầu và danh mục hàng hóa (tab `hanghoa`, `thietbi`, `generic`, `bietduoc`...; hỗ trợ nhiều từ khóa); `msc fl list|add|remove|latest|export` (watchlist lưu trong `data/msc.sqlite3`); `msc exp <PL|IB...>` xuất Markdown; `msc status`.
- Chi tiết TBMT (`scripts/msc_tbmt_detail.py`) đã lấy được cả **biên bản mở thầu** và **kết quả lựa chọn nhà thầu** (gom liên danh thành một dòng), đủ cho bước 4 dưới đây.
- **Cần đăng nhập:** API của cổng `muasamcong.mof.gov.vn` đòi `MSC_SESSION_TOKEN` và cookie phiên; skill đăng nhập một lần bằng Chrome thật, lưu profile ở `~/.hermes/msc_profile`, rồi dùng Playwright headless lấy `bearer_token`, `jsessionid`, `csrf_token` qua SSO. Một số script gọi API nội bộ không công bố (`msc_hidden_api_*`). Vì vậy dữ liệu tuy công khai nhưng đường lấy phụ thuộc tài khoản và có thể hỏng khi cổng đổi (mục 10).
- `scripts/msc_token_service.py` (FastAPI, cổng 8789) cấp token qua `GET /msc/tokens` **không có xác thực**, và tài liệu hướng dẫn chạy với `--host 0.0.0.0`: bất kỳ máy nào trong mạng đều lấy được token phiên của tài khoản. Khi dùng cho bid-assistant phải chạy `--host 127.0.0.1` hoặc thêm khóa truy cập.
- **Chưa có chức năng tải file HSMT đính kèm** (đã kiểm: không có mã tải file từ cổng; `file_id` trong router là file đính kèm tin nhắn Telegram). Hướng bổ sung ở mục 3.0.1.

1. **Phát hiện gói mới:** watchlist đơn vị theo dõi (`msc fl`), cron hằng ngày báo TBMT mới. Người dùng chọn gói cần làm.
2. **Mở hồ sơ gói thầu:** từ mã IB/PL, lấy thông tin gói, kế hoạch lựa chọn nhà thầu, hạn nộp và các mốc, tạo mã gói trong hệ thống; hạn nộp là mốc để lùi lịch (bảng điều khiển gói thầu, mục 12.2).
3. **Giá tham chiếu:** tìm giá dự thầu của thiết bị, hãng, xuất xứ tương tự (tab hàng hóa, thiết bị vật tư y tế) làm đầu vào cho dự toán, giá chào và kiểm tra giá bất thường.
4. **Kết quả thật:** sau mở thầu và có kết quả, lấy biên bản mở thầu và kết quả lựa chọn nhà thầu (ai dự thầu, giá, ai trúng) nạp vào `hsmt_hsdt_cu`, làm dữ liệu cho vòng PDCA (mục 7).
5. **Lọc sơ bộ nên dự thầu hay không** (mục 16.4): trước khi đọc sâu, đối chiếu nhanh các điều kiện loại bỏ và điều kiện bắt buộc với hồ sơ năng lực bằng bộ luật cứng; dừng sớm và báo người dùng nếu có điều kiện không thể đáp ứng. Chỉ là cờ để người quyết định. **Phụ thuộc:** cần bản tối thiểu của kho năng lực có cấu trúc (pháp nhân, doanh thu 3 năm, hợp đồng tương tự, chứng chỉ), nên phần này được đưa lên giai đoạn 1 (mục 11).
6. **File HSMT:** skill `/msc` chưa có chức năng tải file HSMT đính kèm (đã kiểm mã, 30/11/2026). Đến hết MVP người dùng đưa file HSMT vào; tự tải file qua phiên đăng nhập của người dùng là công cụ `msc_hsmt_download` (mục 3.0.1), làm sau khi khảo sát đường tải.
7. **Sau khi nộp:** đọc biên nhận nộp thầu do VNeGP Client Agent lưu cục bộ để ghi nhận gói đã nộp (mục 3.0.1).

Thông tin từ MSC là dữ liệu công khai, nhưng **không trộn với hồ sơ năng lực nhà thầu**; lưu vào kho gói thầu, không đưa vào workspace năng lực.

### 3.0.1. Tải E-HSMT và chuẩn bị nộp E-HSDT: dựa trên VNeGP Client Agent (bổ sung v2.10)

**Nguồn:** báo cáo phân tích VNeGP Client Agent ngày 01/12/2026 (`project-docs/docs-reverse-egp-agent/`), phân tích tĩnh thư mục cài đặt, nhật ký vận hành và kiểm thử HTTP cục bộ trên máy người dùng. Chưa thử tải hay nộp hồ sơ thật qua agent.

**Agent là gì (đã quan sát):**
- Dịch vụ nền cục bộ (Java 17, Spring Boot 2.3.12, Tomcat 9.0.65) của Bộ Tài chính / FPT IS, chạy cùng Windows, nghe cổng TCP `1234` trên mọi giao diện (`[::]:1234`). Trình duyệt mở trang `muasamcong.mof.gov.vn` gọi agent để: ký số bằng USB Token (PKCS#11), HSM hoặc ký từ xa; ký và đóng dấu PDF; **tải và upload hồ sơ theo phân đoạn** (`DownloadResource`, `UploadResource`, `StartUploadRequest`, `DownloadChunkTask`...); nộp, mở thầu và nhận biên nhận (`EbidResource`, `BidoBidSubmissionDTO`, `BidOpenReceiptResponse`); bảo lãnh điện tử (`GtResource`).
- Kiểm soát truy cập duy nhất là header `Origin: https://muasamcong.mof.gov.vn`; không có `Origin` thì trả `403`. Không có token riêng cho tiến trình gọi.
- Thư mục dữ liệu: `DOWNLOAD\` (file tải về), `FILE_EBID\RECEIPT\<mã nhà thầu>\` (biên nhận nộp thầu dạng PDF theo mã IB), `UPLOAD\`, `TEMP\`.
- Danh sách file cổng chấp nhận (`agent.json`): `doc`, `docx`, `pdf`, `xlsx`, `xls`, `jpg`, `jpeg`, `png`, `rar`, `zip`, `dwg`, `psd`, `psb`, `dxf`, `7z`, kiểm MIME thật bằng Tika (trừ `psb`, `psd`, `dwg`, `dxf`).
- Mã Java được mã hóa bằng Protector4J; danh sách endpoint, tham số và luồng gọi cụ thể **chưa biết** (chỉ có tên lớp lấy từ bộ nhớ tiến trình).

**Đã chốt cách dùng (ranh giới; người dùng đồng ý không tự upload, không tự ký ngày 01/12/2026):**

| Việc | Làm | Không làm |
|---|---|---|
| **Tải E-HSMT** (`msc_hsmt_download`) | Bước 1, khảo sát: người dùng tải tay 2–3 bộ E-HSMT, ghi HAR để biết file đi qua API của cổng hay qua agent. Bước 2: nếu qua API cổng, tải bằng phiên Playwright đang đăng nhập của `/msc` (cùng cơ chế token hiện có); nếu qua agent, để trình duyệt tải như bình thường rồi lấy file từ thư mục `DOWNLOAD\`. Lưu mã băm, ngày tải, mã IB, phiên bản (gốc hay sửa đổi) | Không gọi trực tiếp API `127.0.0.1:1234` bằng `Origin` giả; không tải hàng loạt hay gói không chọn |
| **Biên nhận nộp thầu** | Đọc PDF biên nhận trong `FILE_EBID\RECEIPT\` (chỉ đọc) để ghi nhận đã nộp, thời điểm, mã IB vào kho gói thầu và nhật ký PDCA | Không sửa, không xóa file của agent |
| **Chuẩn bị nộp E-HSDT** (`msc_hsdt_prepare`) | Dựng gói nộp: thư mục theo danh mục webform, tên file chuẩn, kiểm phần mở rộng và MIME theo danh sách trên, kích thước, file mở được, PDF đã ký chưa, mã băm khớp phiên bản cấu hình đã khóa; xuất checklist và dữ liệu nhập webform | Không upload, không bấm nộp |
| **Upload và ký** | Người dùng tự upload trên trang muasamcong, cắm token, nhập PIN, ký và nộp. Hỗ trợ điền sẵn file vào trang upload bằng trình duyệt (dừng trước bước ký) chỉ xét lại sau giai đoạn 3 nếu người dùng yêu cầu và đã có ý kiến pháp lý | Không gọi `SignedResource`, `UsbTokenResource`, `SignServerResource`, `EbidResource`; không lưu PIN; không ký thay |
| **Phần mềm agent** | Dùng như người dùng bình thường | Không giải mã Protector4J, không vá, không phân tích sâu hơn báo cáo đã có |

**Lý do:**
1. **Chữ ký số có giá trị pháp lý ràng buộc nhà thầu.** E-HSDT ký bằng chứng thư số của nhà thầu là cam kết chính thức; nộp nhầm phiên bản hay nộp thay là rủi ro không đảo ngược được. Nguyên tắc 5 (người quyết định, người ký) áp dụng tuyệt đối ở bước này.
2. **Giả `Origin` là vượt qua cơ chế kiểm soát truy cập** của phần mềm nhà nước, dù chạy trên máy mình. Kết hợp với điều khoản sử dụng Hệ thống mạng đấu thầu quốc gia, quy định về chữ ký số và giao dịch điện tử, và quy định về biện pháp công nghệ bảo vệ phần mềm, đây là vùng rủi ro pháp lý. **Chưa đối chiếu nguyên văn** các văn bản này (Luật Giao dịch điện tử 2023, Luật Sở hữu trí tuệ, Bộ luật Hình sự về truy cập trái phép, điều khoản sử dụng của cổng); cần tra law-wiki/tvpl hoặc hỏi luật sư trước khi mở rộng phạm vi.
3. **API agent chưa được công bố và có thể đổi** mỗi lần agent tự cập nhật (10 phút/lần); bám vào đó dễ hỏng hơn bám vào thao tác trên trang.

**Lưu ý bảo mật cho máy người dùng (từ báo cáo):**
- Agent nghe `[::]:1234` (mọi giao diện mạng) và chỉ lọc bằng `Origin`, header mà mọi chương trình không phải trình duyệt đều giả được. Trên mạng LAN, máy khác có thể gọi được agent. **Khuyến nghị:** chặn cổng 1234 chiều vào từ ngoài máy bằng Windows Firewall (chỉ cho `127.0.0.1`), rút USB Token khi không ký, không để token cắm sẵn qua đêm. Cần kiểm thử lại từ một máy khác trong LAN để xác nhận.
- Mọi tiến trình cục bộ (kể cả mã độc) đều gọi được agent; bid-assistant không được trở thành thêm một tiến trình như vậy.
- Nhật ký agent (`logs\egp-agent-plugin.log`) chứa IP nội bộ và IP công cộng: không đưa vào LLM, không commit.
- Bài học giống `msc_token_service` (mục 3.0): dịch vụ cục bộ phải nghe `127.0.0.1` và có xác thực.

### 3.1. Luồng 1. Đọc và phân tích HSMT

**Đầu vào:** file HSMT (PDF/DOCX), các văn bản sửa đổi (addendum) nếu có.

**AI thực hiện:**
- Trích **yêu cầu bắt buộc** (điều kiện loại bỏ) và **yêu cầu chấm điểm**.
- Lập **checklist** theo nhóm: tư cách hợp lệ, năng lực tài chính, kinh nghiệm tương tự, nhân sự chủ chốt, thiết bị, bảo đảm dự thầu, tiến độ, bảo hành.
- Tóm tắt **tiêu chí đánh giá** và trọng số (đạt/không đạt hoặc thang điểm).
- Gắn cờ **điều khoản rủi ro**: phạt vi phạm, bảo hành, bảo lãnh thực hiện hợp đồng, điều kiện thanh toán.
- Phát hiện **mâu thuẫn hoặc bất thường** (giữa các chương, giữa HSMT với quy định pháp luật).
- **Kiểm tra độ phủ (tất định, chạy sau khi LLM trích):** quét mọi câu có từ khóa bắt buộc ("phải", "bắt buộc", "tối thiểu", "tối đa", "không chấp nhận", "bị loại", "không thấp hơn") hoặc toán tử số học (≥, ≤, "từ ... đến"); câu nào không gắn với một yêu cầu đã trích thì đưa người duyệt, hoặc người duyệt đánh dấu "không phải yêu cầu". Hai lượt trích độc lập vẫn giữ, nhưng không thay được bước này vì hai lượt có thể sai cùng kiểu.
- **Sửa đổi, làm rõ HSMT:** khi có văn bản sửa đổi hoặc trả lời làm rõ, so khác biệt theo phiên bản và đánh dấu các yêu cầu, dòng cấu hình, dòng bảng đáp ứng bị ảnh hưởng.
- Với gói thiết bị y tế: trích **bảng cấu hình và thông số yêu cầu** có cấu trúc; gắn cờ nhãn hiệu/xuất xứ cụ thể, yêu cầu giấy phép bán hàng, thiếu nội hàm "tương đương", thông số có thể định hướng một hãng (mục 3.4).

**Cách xử lý kỹ thuật:** ưu tiên phần dữ liệu có cấu trúc của E-HSMT trên Hệ thống mạng đấu thầu quốc gia nếu lấy được (mục 3.5); phần PDF (chương yêu cầu kỹ thuật, phụ lục) đi qua Docling/OCR → văn bản có cấu trúc theo chương, mục → LLM đọc toàn văn từng phần → xuất JSON có schema cố định, mỗi trường kèm `source_span` và `quote` (mục 16.1) → kiểm tra độ phủ → sinh checklist. Bước đối chiếu pháp luật mới gọi LightRAG. OCR tiếng Việt: ghi rõ engine (Tesseract `vie`, PaddleOCR, hoặc mô hình thị giác-ngôn ngữ làm dự phòng) và đo tỷ lệ lỗi ký tự trên bảng thông số. Văn bản HSMT được đọc nhiều lượt nên dùng prompt caching của API cho phần cố định.

**Đầu ra:** báo cáo phân tích HSMT + checklist dự thầu (DOCX/XLSX).

### 3.2. Luồng 2. Lập HSDT

**Đầu vào:** checklist từ Luồng 1 + kho năng lực nhà thầu (LightRAG).

**AI thực hiện:**
- Ánh xạ từng yêu cầu HSMT → bằng chứng trong hồ sơ năng lực (hợp đồng, nhân sự, thiết bị, báo cáo tài chính).
- Gợi ý **hợp đồng tương tự** phù hợp nhất để kê khai kinh nghiệm.
- Điền các biểu mẫu chuẩn (đơn dự thầu, kê khai, cam kết...).
- **Thư viện đoạn catalogue tái sử dụng** (ý từ ProposalLLM, mục 15): tách catalogue/hướng dẫn sử dụng đã duyệt thành đoạn theo tính năng, mỗi đoạn có nguồn (file, trang) và phiên bản model; thuyết minh và cột bằng chứng của bảng đáp ứng chép nguyên văn đoạn đã duyệt. Không có đoạn phù hợp thì ghi "chưa có bằng chứng" (mục 6.1), không để LLM tự viết mô tả tính năng và không mặc định kết luận "đáp ứng".
- Soạn **thuyết minh kỹ thuật: phạm vi cung cấp, tiến độ giao hàng, lắp đặt, chạy thử, đào tạo, bảo hành, bảo trì** theo đúng cấu trúc HSMT.
- Xuất **báo cáo khoảng trống**: yêu cầu nào chưa có bằng chứng, cần bổ sung gì, kèm cột **"khắc phục được qua làm rõ?"**: tài liệu chứng minh tư cách, năng lực đã có trước thời điểm đóng thầu thường bổ sung được khi chủ đầu tư yêu cầu làm rõ; nội dung làm thay đổi bản chất HSDT (giá, thông số, model chào) thì không. Mục không khắc phục được thì báo đỏ. Căn cứ (đã đối chiếu law-wiki): khoản 1–3 Điều 30 NĐ 214/2025 (thiếu tài liệu về tư cách hợp lệ, hợp đồng tương tự, năng lực sản xuất, báo cáo tài chính, thuế, nhân sự, thiết bị thì được bổ sung; làm rõ không được thay đổi bản chất); với đấu thầu qua mạng, làm rõ qua Hệ thống theo khoản 4 Điều 98.

**Đầu ra:** bản thảo HSDT + báo cáo khoảng trống; với đấu thầu qua mạng, đầu ra gồm dữ liệu để nhập webform và danh mục file đính kèm (mục 3.5).

### 3.3. Luồng 3. Rà soát HSDT

**Đầu vào:** HSMT + HSDT đã soạn (do AI hoặc do con người).

**AI thực hiện:**
- Đối chiếu từng yêu cầu: **Đạt / Thiếu / Cần làm rõ**, kèm vị trí trong HSDT.
- Kiểm tra **nhất quán nội bộ**: số liệu tài chính, tên dự án, ngày tháng, tên nhân sự, giá trị hợp đồng.
- Rà soát **tuân thủ pháp luật** (Luật Đấu thầu 22/2023/QH15 đã hợp nhất các luật sửa đổi, NĐ 214/2025/NĐ-CP, NĐ 349/2026/NĐ-CP, TT 79/2025/TT-BTC, TT 134/2026/TT-BTC) dựa trên kho law-wiki (mục 5.6). Luôn kiểm tra trạng thái hiệu lực trước khi trích; NĐ 24/2024/NĐ-CP và TT 80/2025/TT-BTC đã bị thay thế, chỉ dùng để đối chiếu lịch sử.
- Phát hiện **lỗi hình thức** theo đấu thầu qua mạng (mục 3.5): file không mở được hoặc sai định dạng, file scan không đọc được, trang trắng, sai mẫu, chữ ký số và chứng thư số hết hạn, số liệu nhập webform không khớp file đính kèm.
- Kiểm tra **bảo đảm dự thầu** (luật ở mục 6.3): giá trị, đồng tiền, thời gian hiệu lực, tên gói thầu, bên thụ hưởng, tên nhà thầu/liên danh khớp đơn dự thầu; **hiệu lực E-HSDT** đúng yêu cầu HSMT.
- **Chấm thử** theo tiêu chí HSMT, ước tính điểm và chỉ ra chỗ có thể cải thiện.

**Đầu ra:** báo cáo rà soát + điểm dự kiến + danh sách việc cần sửa.

### 3.4. Mô-đun thiết bị y tế: lập cấu hình, so sánh cấu hình, bảng đáp ứng

Áp dụng khi gói thầu là thiết bị y tế (máy, vật tư, hóa chất xét nghiệm, thiết bị kèm phần mềm...). Mô-đun này chạy **xuyên suốt Luồng 1–3**, không phải bước riêng sau cùng: Luồng 1 trích cấu hình yêu cầu, Luồng 2 lập cấu hình chào, Luồng 3 đối chiếu hai cấu hình trong bảng đáp ứng.

**Phương thức áp dụng:** gói thiết bị y tế theo thực tế là đấu thầu rộng rãi **một giai đoạn một túi hồ sơ**. Luật cho phép lựa chọn: gói thuộc điểm c khoản 1 Điều 31 (thuốc, vật tư y tế, thiết bị y tế) được lựa chọn một giai đoạn một túi hoặc một giai đoạn hai túi (Điều 30 khoản 1 điểm a). Hệ thống nhận diện phương thức từ HSMT ở Luồng 1 và chỉ hỗ trợ một túi ở giai đoạn này. Với một túi, cấu hình, bảng đáp ứng và bảng giá nằm trong cùng một HSDT nên bước 7 (đối chiếu danh mục với bảng giá) là bắt buộc. Theo khoản 7 Điều 26 NĐ 214/2025, gói một giai đoạn một túi không dùng phương pháp kết hợp giữa kỹ thuật và giá hay phương pháp dựa trên kỹ thuật; phương pháp đánh giá cụ thể xem mục 3.4.3.

**Ba chế độ theo vai trò** (cùng một lõi dữ liệu và bộ luật, khác đầu vào và đầu ra):

| Chế độ | Ai dùng | Việc chính | Đầu ra |
|---|---|---|---|
| **A. Lập cấu hình yêu cầu** | Chủ đầu tư, tư vấn | Từ nhu cầu sử dụng lập cấu hình và thông số yêu cầu trung lập; kiểm tra tính cạnh tranh và tuân thủ | Bảng cấu hình yêu cầu, bảng thông số, cờ cạnh tranh/pháp lý |
| **B. Lập cấu hình chào** | Nhà thầu | Từ HSMT chọn thiết bị, dựng cấu hình chào, đối chiếu từng dòng | Bảng cấu hình chào, bảng đáp ứng, danh sách cần làm rõ |
| **C. Đánh giá** | Tổ chuyên gia, thẩm định | Đối chiếu HSDT với HSMT theo từng dòng | Bảng đáp ứng nháp, danh sách điểm cần làm rõ với nhà thầu |

Chế độ C chỉ là bản nháp hỗ trợ; kết luận đánh giá thuộc tổ chuyên gia. Ở mọi chế độ, các vấn đề pháp lý chỉ được **gắn cờ cảnh báo** cho người duyệt, hệ thống không kết luận "vi phạm".

#### 3.4.1. Lập cấu hình thiết bị

##### 3.4.1.1. Cấu hình là gì: mô hình phân cấp

Cấu hình là danh mục đầy đủ các thành phần tạo nên một hệ thống **dùng được**, không chỉ cái máy chính. Mô hình dữ liệu là một cây, mỗi nút là một dòng cấu hình:

```
Gói thầu
└─ Phần/Lô (nếu gói chia phần)
   └─ Hạng mục thiết bị (ví dụ: một hệ thống nội soi)
      ├─ Thiết bị chính        (hãng, model/ký mã hiệu, xuất xứ, năm sản xuất, tình trạng)
      ├─ Thành phần/mô-đun đi kèm
      ├─ Phụ kiện              (bắt buộc / tùy chọn)
      ├─ Vật tư tiêu hao       (ban đầu / thay thế định kỳ)
      ├─ Phần mềm, bản quyền, tính năng mở khóa
      ├─ Tài liệu              (hướng dẫn sử dụng, chứng nhận, catalogue)
      ├─ Dịch vụ               (vận chuyển, lắp đặt, chạy thử, đào tạo, bảo hành, bảo trì)
      └─ Tùy chọn mua thêm     (nếu HSMT có)
```

Mỗi dòng có **vai trò** (`may_chinh`, `thanh_phan`, `phu_kien_bat_buoc`, `phu_kien_tuy_chon`, `vat_tu_ban_dau`, `vat_tu_dinh_ky`, `phan_mem`, `ban_quyen`, `tai_lieu`, `dich_vu`, `tuy_chon_mua_them`). Vai trò quyết định dòng đó có bắt buộc, có tính vào giá, có phải đáp ứng yêu cầu HSMT hay không. Dòng `tuy_chon_mua_them` phải đối chiếu với HSMT: theo khoản 11 Điều 26 NĐ 214/2025, nếu kế hoạch lựa chọn nhà thầu có tùy chọn mua thêm thì HSMT phải nêu khối lượng, số lượng tối đa. Khi HSMT dùng phương pháp giá đánh giá, các dòng `vat_tu_ban_dau`, `vat_tu_dinh_ky` và dịch vụ sau bán hàng là đầu vào quy về ΔG (mục 3.4.3).

Danh mục ví dụ cho một hệ thống nội soi (chỉ để minh họa; danh mục thật do chuyên gia chốt từ cấu hình chuẩn của hãng): ống soi hoặc đầu camera, bộ xử lý hình ảnh, nguồn sáng, màn hình, dây dẫn sáng, xe đẩy, dụng cụ kèm theo, phần mềm.

##### 3.4.1.2. Bốn giai đoạn của một cấu hình, không trộn lẫn

| Giai đoạn | Nguồn | Ghi chú |
|---|---|---|
| **Chuẩn hãng** | Catalogue/datasheet, cấu hình gốc của nhà sản xuất | Nằm trong thư viện (mục 3.4.1.7), có ngày cập nhật và phiên bản model |
| **Yêu cầu** | Chương kỹ thuật, bảng thông số, phụ lục của HSMT | Mỗi dòng ghi nguồn chương/mục/trang |
| **Chào** | HSDT của nhà thầu | Phải ghi đúng model, hãng, nước sản xuất, số lượng; có `delta` so với cấu hình chuẩn hãng |
| **Hợp đồng/bàn giao** | Hợp đồng ký, biên bản nghiệm thu | Là mốc để đối chiếu khi thay thế hàng hóa trong thực hiện hợp đồng |

**Thứ tự ưu tiên nguồn bằng chứng (chốt 01/12/2026).** Khi các nguồn ghi khác nhau cho cùng một thông tin (số lưu hành, phân loại, model, xuất xứ, thông số), lấy theo thứ tự: (1) **tài liệu pháp lý** do cơ quan nhà nước hoặc tổ chức chứng nhận cấp (giấy chứng nhận đăng ký lưu hành, giấy phép nhập khẩu, kết quả phân loại, CO/CQ, chứng chỉ ISO/CE/FDA); (2) **tài liệu của hãng** (catalogue, datasheet, hướng dẫn sử dụng, thư xác nhận của hãng); (3) **tài liệu do nhà cung cấp/nhà thầu tự soạn** (báo giá, bảng thông tin hàng hóa, bảng so sánh). Nguồn bậc 3 chỉ dùng để gợi ý; dòng nào chỉ có nguồn bậc 3 thì trạng thái bằng chứng là "chưa đủ", không được trình như đã có bằng chứng. Khi hai nguồn lệch nhau, code ghi cờ "cần xem" kèm cả hai giá trị, không tự chọn giá trị có lợi. Tài liệu tải từ Internet ghi kèm URL và ngày tải.

Khi nhà thầu đề nghị thay hàng hóa có phiên bản hoặc năm sản xuất mới hơn trong lúc thực hiện hợp đồng, khoản 27 Điều 140 NĐ 214/2025 cho chủ đầu tư chấp thuận nếu đủ các điều kiện: nhà thầu thông báo bằng văn bản; cùng hãng sản xuất và cùng xuất xứ; tính năng kỹ thuật, cấu hình, thông số và yêu cầu kỹ thuật khác tương đương hoặc tốt hơn; phù hợp nhu cầu sử dụng; đơn giá không vượt đơn giá trong hợp đồng. Mô-đun có thể kiểm tra từng điều kiện này theo bảng cấu hình hợp đồng và bảng cấu hình thay thế, kết quả vẫn do chủ đầu tư quyết định.

##### 3.4.1.3. Quy trình lập cấu hình chào (chế độ B, nhà thầu)

1. **Trích yêu cầu (Luồng 1):** bảng yêu cầu có cấu trúc; thông số lưu dạng `{tham số, toán tử, giá trị, đơn vị, điều kiện đo}` (mục 3.4.1.6). Người duyệt xác nhận các dòng AI trích.
2. **Chọn thiết bị ứng viên:** lọc cứng trong thư viện theo loại thiết bị và các thông số bắt buộc; mỗi ứng viên có bảng "đạt bao nhiêu trên tổng, không đạt ở dòng nào" do bộ luật tính. LLM không tự xếp hạng.
3. **Dựng cấu hình từ cấu hình chuẩn hãng của ứng viên:** mọi thêm/bớt/đổi so với chuẩn ghi thành `delta`, kèm lý do và dòng yêu cầu HSMT tương ứng.
4. **Kiểm tra đủ để dùng được:** bộ luật phụ thuộc (mục 6.3) cho biết thành phần nào cần thành phần nào; thiếu phụ kiện bắt buộc thì báo đỏ. Hệ thống có thể **gợi ý** thành phần còn thiếu, nhưng không tự thêm vào cấu hình chào; người duyệt chốt.
5. **Kiểm tra tương thích và hạ tầng lắp đặt:** điện, khí y tế, nước, diện tích, tải sàn, kết nối mạng, tiếp địa; đối chiếu với thông tin mặt bằng trong HSMT (nếu có). Tương thích với HIS/LIS/PACS chỉ kiểm khi HSMT yêu cầu. Kết quả là cảnh báo, không kết luận.
6. **Kiểm tra pháp lý theo từng model:** phân loại, số lưu hành, chứng nhận (mục 3.4.4).
7. **Đối chiếu danh mục với bảng giá:** mọi dòng trong cấu hình có mặt trong bảng giá chào (hoặc ghi rõ đã gộp/miễn phí) và ngược lại; số lượng và đơn vị khớp HSMT. Hệ thống chỉ đối chiếu danh mục, không quyết định giá.
8. **Khóa phiên bản:** số phiên bản, mã băm nội dung, người duyệt, ngày. Sau khi khóa, mọi thay đổi (do HSMT sửa đổi, do làm rõ) tạo phiên bản mới kèm bảng khác biệt. Chỉ nộp bản đã khóa.


##### 3.4.1.4. Lập cấu hình yêu cầu (chế độ A, chủ đầu tư/tư vấn)

- **Đầu vào:** nhu cầu sử dụng (khoa/phòng, công suất, kỹ thuật cần thực hiện), mặt bằng và hệ thống sẵn có, dự toán, thiết bị tương tự đã dùng.
- **Cách viết thông số:** theo chức năng và ngưỡng tối thiểu/khoảng giá trị, dẫn tiêu chuẩn thay vì tên hãng; tách rõ tiêu chí **cơ bản** và **không cơ bản** (hoặc thang điểm nếu dùng phương pháp chấm điểm), kèm thông số tham khảo.
- **Căn cứ pháp lý (đã đối chiếu nguyên văn trong law-wiki-bidding-v2):**
  - Điều 16 khoản 6 điểm i Luật Đấu thầu: cấm nêu yêu cầu cụ thể về nhãn hiệu, xuất xứ hàng hóa trong HSMT đối với gói mua sắm hàng hóa, xây lắp hoặc hỗn hợp khi áp dụng đấu thầu rộng rãi, đấu thầu hạn chế, chào hàng cạnh tranh, trừ các trường hợp tại điểm e khoản 3 Điều 10, khoản 2 Điều 44, khoản 1 Điều 56.
  - Khoản 9 Điều 26 NĐ 214/2025: HSMT không nêu nhãn hiệu, xuất xứ cụ thể (trừ các trường hợp ngoại lệ); được nêu nhãn hiệu, catalô của một sản phẩm để **tham khảo, minh họa**, nhưng phải ghi kèm cụm từ "hoặc tương đương" và **quy định rõ nội hàm tương đương** về đặc tính kỹ thuật, tính năng sử dụng, thiết kế công nghệ, tiêu chuẩn công nghệ và các nội dung khác.
  - Khoản 12 Điều 26 NĐ 214/2025: HSMT không được yêu cầu giấy phép bán hàng (giấy ủy quyền bán hàng, giấy chứng nhận quan hệ đối tác, giấy cam kết hỗ trợ kỹ thuật/bảo hành của nhà sản xuất hoặc đại lý...), trừ khi hàng hóa đặc thù, phức tạp cần gắn với trách nhiệm của nhà sản xuất về dịch vụ sau bán hàng (bảo hành, bảo trì, sửa chữa, phụ tùng, hỗ trợ kỹ thuật...). Mô-đun chỉ gắn cờ khi HSMT yêu cầu mà chưa thấy lập luận thuộc ngoại lệ; không tự kết luận thiết bị nào là "đặc thù, phức tạp".
  - **Hình thức lựa chọn nhà thầu quyết định quy tắc:** quy trình chỉ định thầu có quy tắc riêng (khoản 3 Điều 79 NĐ 214/2025, **đã được thay bởi Điều 5 NĐ 349/2026, bản mới vẫn cho phép** hồ sơ yêu cầu nêu ký mã hiệu, nhãn hiệu, xuất xứ cụ thể; khi trích phải ghi kèm NĐ 349/2026). Vì vậy bước đầu tiên của chế độ A là xác định hình thức lựa chọn nhà thầu rồi mới áp quy tắc "không nêu nhãn hiệu".
- **Kiểm tra tính cạnh tranh của bộ thông số:** chạy bộ thông số qua thư viện datasheet và đếm số hãng/model đáp ứng toàn bộ. Nếu số hãng đáp ứng thấp hơn ngưỡng (mặc định 3 hãng hoặc 3 xuất xứ khác nhau, cấu hình được; dưới 2 thì cờ mạnh), gắn cờ "bộ thông số có thể định hướng về một hãng" và liệt kê các thông số đang loại trừ các model khác để người duyệt xem lại. Đây là cảnh báo kỹ thuật, không phải kết luận vi phạm. **Giới hạn:** thư viện chỉ gồm các model đã nạp, nên có thể sót hãng khác; báo cáo phải ghi rõ phạm vi thư viện đã dùng.
- **Gợi ý thành phần còn thiếu** để hệ thống chạy được, lấy từ cấu hình chuẩn hãng và bộ luật phụ thuộc; người duyệt chốt.
- **Giá gói thầu:** trình tự xây dựng giá gói thầu thiết bị y tế tại cơ sở y tế công lập theo TT 14/2023/TT-BYT (**chưa đối chiếu nguyên văn, cần kiểm tra hiệu lực hiện tại**). Giá trúng thầu lấy từ `/msc` (Luồng 0) là đầu vào tham khảo; hệ thống chỉ tổng hợp nguồn giá, không quyết định giá gói thầu.

##### 3.4.1.5. Cấu trúc dữ liệu một dòng cấu hình

| Trường | Nội dung |
|---|---|
| `id`, `parent_id` | Định danh và nút cha trong cây |
| `giai_doan` | chuẩn hãng / yêu cầu / chào / hợp đồng |
| `vai_tro` | Như mục 3.4.1.1 |
| `ten_goc` | Câu chữ nguyên văn trong nguồn |
| `ten_chuan_hoa` | Tên chuẩn hóa để so sánh |
| `hang`, `model` (ký mã hiệu), `ma_hs` | Hãng sản xuất, ký mã hiệu, mã HS |
| `xuat_xu`, `nam_san_xuat`, `tinh_trang` | Xuất xứ, năm sản xuất, tình trạng (ví dụ mới hoàn toàn chưa qua sử dụng) |
| `so_luong`, `don_vi` | Số lượng và đơn vị |
| `thong_so[]` | Danh sách `{ten, toan_tu, gia_tri, don_vi, dieu_kien}` |
| `tieu_chuan[]` | Tiêu chuẩn, chứng nhận, kèm số hiệu và hiệu lực |
| `so_luu_hanh` | Số lưu hành hoặc số công bố tiêu chuẩn áp dụng, loại phân loại |
| `uu_dai` | Có thuộc diện hưởng ưu đãi hàng sản xuất trong nước không, căn cứ và giấy tờ chứng minh (mục 3.4.3) |
| `cong_khai_gia` | Model đã công khai giá trên Cổng thông tin của Bộ Y tế chưa, ngày, giá công khai (mục 3.4.4) |
| `bang_chung[]` | File, trang (catalogue/datasheet/chứng nhận) |
| `nguon` | Chương/mục/trang của HSMT hoặc vị trí trong HSDT |
| `delta` | Khác biệt so với cấu hình chuẩn hãng (cho giai đoạn chào) |
| `xac_nhan` | Người xác nhận, ngày, trạng thái |
| `phien_ban` | Số phiên bản và mã băm |

Các trường danh mục, ký mã hiệu, nhãn hiệu, năm sản xuất, xuất xứ, hãng sản xuất, cấu hình/tính năng, đơn vị tính, khối lượng, mã HS phù hợp với nội dung gói mua sắm hàng hóa phải công khai theo khoản 4 Điều 20 Thông tư 79/2025/TT-BTC (cùng đơn giá trúng thầu). Nhờ vậy một cấu hình đã chốt có thể xuất sang dạng dữ liệu phục vụ đăng tải mà không nhập lại.

##### 3.4.1.6. Chuẩn hóa thông số

- LLM chỉ **trích và đề xuất** thông số; người duyệt xác nhận; việc **so sánh** do code thực hiện.
- Mọi thông số định lượng lưu đủ bốn phần: toán tử, giá trị, đơn vị (chuẩn hóa về một hệ), **điều kiện đo**. Hai giá trị chỉ so sánh được khi điều kiện đo tương thích; nếu catalogue không ghi điều kiện đo thì kết quả là "Cần làm rõ".
- Thông số khoảng (từ...đến) lưu cả hai cận; thông số có/không lưu kèm mô tả tính năng.
- Chuẩn hóa tên gọi, bí danh model, cách viết hãng giữa HSMT, catalogue và HSDT.

Ví dụ minh họa một dòng thông số (số liệu giả):

```yaml
- id: TS-017
  nguon: "Chương V, mục 2.3, trang 45"
  tham_so: cong_suat_toi_da
  toan_tu: ">="
  gia_tri: 300
  don_vi: W
  dieu_kien: "chế độ hoạt động liên tục"
  loai_tieu_chi: co_ban   # co_ban | khong_co_ban (theo HSMT)
```

##### 3.4.1.7. Thư viện cấu hình chuẩn (nguồn nạp)

Bộ sưu tập cấu hình thiết bị đã có (nội soi, gây mê, máy thở...) được số hóa thành thư viện `cau_hinh_chuan_hang`:
- Mỗi cấu hình là một bản ghi có cấu trúc (theo mục 3.4.1.5) cộng file gốc; mỗi dòng gắn phiên bản model và ngày cập nhật vì hãng thường đổi model.
- **Quy trình nạp:** parse file → LLM đề xuất cấu trúc → chuyên gia xác nhận → trạng thái "đã xác nhận với catalogue hiện hành". Ưu tiên 10–20 cấu hình phổ biến nhất trước.
- LightRAG chỉ lập chỉ mục phần mô tả để tìm "cấu hình tương tự"; số liệu thông số luôn lấy từ bảng có cấu trúc.
- Cấu hình quá cũ (quá hạn rà soát) bị gắn cờ "cần xác nhận lại" trước khi dùng cho gói mới.

##### 3.4.1.8. Kiểm tra chất lượng cấu hình (tự động)

| Kiểm tra | Nội dung |
|---|---|
| Đủ | Mọi thành phần bắt buộc theo bộ luật phụ thuộc đều có mặt |
| Khớp HSMT | Mỗi dòng yêu cầu có dòng chào tương ứng hoặc "không áp dụng" kèm lý do |
| Số lượng | Số lượng và đơn vị chào không thấp hơn yêu cầu |
| Nhất quán chéo | Tên, model, số lượng thống nhất giữa bảng cấu hình, bảng giá, thuyết minh, catalogue, đơn dự thầu |
| Hạ tầng | Yêu cầu lắp đặt của thiết bị chào so với thông tin mặt bằng |
| Xác nhận | Không còn dòng chưa xác nhận trong bản khóa |

**Đầu ra của mục 3.4.1:** bảng cấu hình yêu cầu hoặc cấu hình chào (XLSX theo mẫu HSMT nếu có; DOCX cho phụ lục HSDT), báo cáo khác biệt so với cấu hình chuẩn hãng, danh sách thành phần thiếu, danh sách mục cần làm rõ HSMT.

#### 3.4.2. So sánh cấu hình thiết bị

So sánh theo từng dòng, theo ba cặp: yêu cầu HSMT với cấu hình chào; cấu hình chào với catalogue/datasheet của hãng; cấu hình chào với số lưu hành và chứng nhận (mục 3.4.4). Ở giai đoạn thực hiện hợp đồng có thêm cặp cấu hình hợp đồng với cấu hình thay thế (mục 3.4.1.2).

**Các loại so sánh:**
- **Thông số định lượng:** ví dụ dải đo, độ chính xác, công suất, tốc độ, dung lượng. So sánh bằng bộ luật cứng (`>=`, `<=`, trong khoảng), có tính đến điều kiện đo; không để LLM tự kết luận. LLM chỉ giải thích kết quả.
- **Tính năng:** có/không (ví dụ có chế độ X hay không, có kết nối mạng hay không).
- **Tương thích:** phụ kiện có dùng chung được không; phần mềm có tương thích với hệ thống sẵn có không (ví dụ HIS/LIS/PACS, chỉ kiểm khi HSMT yêu cầu); nguồn điện, điều kiện lắp đặt, diện tích phòng có phù hợp không.
- **Tiêu chuẩn và chứng nhận:** ghi đúng tên tiêu chuẩn/chứng nhận mà HSMT yêu cầu, kèm số hiệu và hiệu lực; không tự thay bằng tiêu chuẩn khác.

**Quy tắc "tương đương"** (căn cứ khoản 9 Điều 26 NĐ 214/2025, xem mục 3.4.1.4):
1. HSMT nêu nhãn hiệu/catalô tham khảo **kèm "hoặc tương đương" và có định nghĩa nội hàm**: đánh giá theo đúng nội hàm đó; mỗi tiêu chí trong nội hàm là một dòng riêng trong bảng đáp ứng.
2. HSMT nêu "hoặc tương đương" nhưng **không định nghĩa nội hàm**: không tự suy diễn; ghi "Cần làm rõ" và đưa vào yêu cầu làm rõ HSMT.
3. HSMT nêu nhãn hiệu, xuất xứ cụ thể mà chưa thấy thuộc trường hợp ngoại lệ: gắn **cờ pháp lý** (Điều 16 khoản 6 điểm i Luật), đề xuất kiến nghị hoặc làm rõ; người duyệt quyết định.
4. Nhà thầu tự ghi "tương đương" mà không có căn cứ kỹ thuật: không chấp nhận. Đây là một trong các bẫy hay bị loại nhất (mục 3.4.5).

#### 3.4.3. Bảng đáp ứng (compliance matrix): đầu ra bắt buộc của gói thiết bị y tế

Mỗi yêu cầu kỹ thuật trong HSMT là một dòng trong bảng đáp ứng. Không gộp nhiều yêu cầu vào một dòng, không để trống cột bằng chứng.

| Cột | Nội dung |
|---|---|
| STT | Số thứ tự theo HSMT |
| Hạng mục / thông số yêu cầu | Ghi đúng câu chữ HSMT, kèm chương/mục/trang |
| Tiêu chí tổng quát | Nhóm tiêu chí theo HSMT mà dòng này thuộc về |
| Loại tiêu chí | Cơ bản / không cơ bản theo HSMT; nếu HSMT chấm điểm thì ghi thêm điểm tối đa của tiêu chí |
| Giá trị yêu cầu | Giá trị, khoảng giá trị, hoặc tính năng yêu cầu (kèm điều kiện đo) |
| Giá trị chào | Giá trị, model, hãng của thiết bị chào (kèm điều kiện đo) |
| Bằng chứng | Catalogue/datasheet (tên file, trang), chứng nhận, số lưu hành |
| Vị trí trong HSDT | Nơi nhà thầu chứng minh nội dung này |
| Kết quả | **Đáp ứng / Không đáp ứng / Chấp nhận được / Không áp dụng / Cần làm rõ** |
| Cờ | Vượt yêu cầu, theo "tương đương", điều kiện đo khác, bằng chứng gián tiếp, cần xác nhận kỹ thuật |
| Ghi chú | Giải thích ngắn, hoặc căn cứ khi có cờ |

**Phương pháp đánh giá phải đọc từ HSMT trước khi lập bảng** (căn cứ khoản 4 điểm b, c, d và khoản 7 Điều 26 NĐ 214/2025, gói mua sắm hàng hóa một giai đoạn một túi):

| Nội dung | Quy định | Ý nghĩa với bảng đáp ứng |
|---|---|---|
| Kỹ thuật theo đạt/không đạt | Tiêu chí tổng quát và tiêu chí chi tiết cơ bản chỉ dùng đạt/không đạt; tiêu chí chi tiết không cơ bản được thêm "chấp nhận được", không quá 30% số tiêu chí chi tiết trong tiêu chí tổng quát đó; tiêu chí tổng quát đạt khi mọi tiêu chí cơ bản đạt và tiêu chí không cơ bản đạt hoặc chấp nhận được | Kết quả từng dòng; tổng hợp lên tiêu chí tổng quát và kiểm tra giới hạn 30% do code thực hiện |
| Kỹ thuật theo chấm điểm | Có điểm tối thiểu và tối đa cho từng tiêu chí tổng quát; điểm tối thiểu về kỹ thuật không thấp hơn 70% tổng điểm tối đa; gói yêu cầu kỹ thuật cao từ 80% đến 90%; gói cần chú trọng yếu tố kỹ thuật có thể quy định không thấp hơn 80% | Thêm cột điểm; kiểm tra ngưỡng tối thiểu |
| Giá thấp nhất | Xác định giá dự thầu, sửa lỗi, hiệu chỉnh sai lệch, trừ giảm giá, cộng ưu đãi, so sánh | Vượt yêu cầu không đổi kết quả |
| Giá đánh giá | GĐG = G ± ΔG + ΔƯĐ; ΔG quy về mặt bằng vòng đời hàng hóa, gồm thời gian giao hàng, tiến độ thanh toán, chi phí vật tư và phụ tùng thay thế thời gian đầu, khả năng cung cấp vật tư, phụ tùng, dịch vụ sau bán hàng, chi phí vòng đời, hiệu suất và công suất, đấu thầu bền vững, kết quả thực hiện hợp đồng, chất lượng hàng hóa đã sử dụng (gồm xuất xứ), yếu tố khác | Dòng vật tư ban đầu, vật tư định kỳ, dịch vụ sau bán hàng trong cấu hình là đầu vào quy về ΔG; tính bằng code theo công thức trong HSMT |
| Ưu đãi (ΔƯĐ) | Ưu đãi hàng hóa có xuất xứ Việt Nam theo Điều 10 Luật và Điều 5–10 NĐ 214/2025 (đã đối chiếu law-wiki): ví dụ khoản 1 Điều 6, với giá thấp nhất hoặc giá đánh giá, hàng không được ưu đãi bị cộng 7,5% giá dự thầu sau sửa lỗi, hiệu chỉnh sai lệch, trừ giảm giá; mức khác cho hàng có chi phí sản xuất trong nước từ 50% (khoản 2) | Xác định hàng chào có được ưu đãi không (trường `uu_dai`); khi so sánh, tính phần cộng ưu đãi vào giá của hàng không được ưu đãi bằng code. Thiết bị y tế nhập khẩu thường ở phía bị cộng |
| Phương pháp bị loại | Một giai đoạn một túi không dùng phương pháp kết hợp giữa kỹ thuật và giá hay phương pháp dựa trên kỹ thuật (khoản 7) | Cờ nếu HSMT dùng phương pháp này |

**Quy tắc chấm kết quả:**
- **Đáp ứng:** giá trị chào khớp yêu cầu, có bằng chứng.
- **Không đáp ứng:** một tiêu chí chi tiết cơ bản không đáp ứng làm tiêu chí tổng quát không đạt, hậu quả theo HSMT (có thể bị loại), nên phải báo đỏ, không giấu trong ghi chú.
- **Chấp nhận được:** chỉ áp dụng cho tiêu chí chi tiết không cơ bản và chỉ khi HSMT có quy định; hệ thống kiểm tra giới hạn 30% khi đọc HSMT và gắn cờ nếu vượt. Ở phía nhà thầu, đây chỉ là dự báo, kết luận thuộc tổ chuyên gia.
- **Không áp dụng:** bắt buộc ghi lý do.
- **Cần làm rõ:** HSMT mơ hồ, hoặc catalogue không đủ thông tin, hoặc không so sánh được do điều kiện đo; đưa vào danh sách yêu cầu làm rõ HSMT, không tự đoán. Thời hạn gửi yêu cầu làm rõ lấy từ HSMT, không đặt mặc định; hệ thống nhắc theo hạn đó.
- **Vượt yêu cầu** là **cờ**, không phải một loại kết quả: giá trị chào tốt hơn yêu cầu và có bằng chứng. Ảnh hưởng tùy phương pháp trong HSMT: với đạt/không đạt kết hợp giá thấp nhất thì không đổi kết quả; với chấm điểm thì theo thang điểm của HSMT; với giá đánh giá thì các yếu tố như hiệu suất, công suất, chi phí vòng đời được quy về giá theo công thức HSMT. Người duyệt vẫn phải xét có làm thay đổi bản chất gói thầu, có phù hợp mặt bằng và hệ thống sẵn có không.
- Bảng đáp ứng xuất theo đúng mẫu trong HSMT (nếu HSMT có mẫu sẵn thì dùng mẫu đó, không tự chế mẫu khác). Gói thiết bị y tế theo thực tế là một giai đoạn một túi hồ sơ, nên bảng đáp ứng và bảng giá nằm trong cùng một HSDT và phải khớp danh mục (mục 3.4.1.3, bước 7).

#### 3.4.4. Kiểm tra pháp lý chuyên ngành thiết bị y tế

**Trạng thái kiểm tra (23/11/2026, chưa kiểm lại đến bản 2.9):** phần Luật Đấu thầu, NĐ 214/2025, TT 79/2025 đã đối chiếu nguyên văn trong law-wiki-bidding-v2. Phần chuyên ngành **chưa đối chiếu nguyên văn**: các nguồn đã đọc là kết quả tìm kiếm, bản tóm tắt NĐ 04/2025 và một bản dự thảo thông tư của Bộ Y tế; trang tra cứu Điều 4 NĐ 98/2021 và trang hỏi đáp về giấy phép nhập khẩu không mở được trong lần kiểm tra này. Trước khi dùng trong văn bản chính thức phải tra lại nguyên văn trên Thư viện Pháp luật và kiểm tra trạng thái hiệu lực tại thời điểm đóng thầu.

**Khung văn bản chuyên ngành (ghi nhận):**
- Nghị định 98/2021/NĐ-CP về quản lý trang thiết bị y tế. Theo các nguồn đã thấy, đã được sửa đổi bởi NĐ 07/2023/NĐ-CP và NĐ 04/2025/NĐ-CP (ban hành 01/01/2025; theo bản tóm tắt thì sửa Điều 76 về quy định chuyển tiếp, các mốc chuyển tiếp ghi 30/6/2025 đã qua); dự thảo thông tư của Bộ Y tế còn nhắc NĐ 96/2023 trong căn cứ.
- TT 14/2023/TT-BYT về trình tự, thủ tục xây dựng giá gói thầu mua sắm hàng hóa và cung cấp dịch vụ thuộc lĩnh vực trang thiết bị y tế tại cơ sở y tế công lập (bổ sung ở v2.9; cần kiểm tra hiệu lực).
- Thông tư cần tra (mới thấy tên trong kết quả tìm kiếm): TT 05/2022/TT-BYT, TT 59/2025/TT-BYT (sửa đổi TT 05/2022) và TT 57/2025/TT-BYT (tên theo kết quả tìm kiếm: phân nhóm thiết bị y tế theo tiêu chuẩn kỹ thuật). Chưa đọc nội dung TT 57/2025, cần xem có áp dụng cho việc nêu yêu cầu kỹ thuật và phân nhóm trong HSMT hay không.
- **Dự thảo cần theo dõi (không dùng làm căn cứ):** dự thảo thông tư của Bộ Y tế năm 2026 (chưa có số, ngày trong bản đã đọc; chưa rõ đã ban hành) có điều khoản thử nghiệm an toàn và tính năng kỹ thuật đối với thiết bị mua sắm sau 30/6/2027, và với mua sắm trước 01/7/2027 thì hoàn tất thử nghiệm trước 01/01/2028.

**Các kiểm tra theo từng thiết bị chào:**
- **Phân loại theo mức độ rủi ro (Điều 4 NĐ 98/2021, đã đối chiếu nguyên văn 29/12/2026):** loại A (rủi ro thấp), B (trung bình thấp), C (trung bình cao), D (rủi ro cao).
- **Số lưu hành (Điều 21 NĐ 98/2021, đã đối chiếu nguyên văn 29/12/2026):** loại A, B dùng số công bố tiêu chuẩn áp dụng; loại C, D dùng số giấy chứng nhận đăng ký lưu hành. Số lưu hành có giá trị không thời hạn, trừ trường hợp cấp khẩn cấp. Với số lưu hành cấp theo chế độ cũ (ví dụ thiết bị chẩn đoán in vitro cấp 2014–2019), kiểm tra mốc chuyển tiếp ở Điều 76 (nhiều loại giấy cũ hết giá trị 30/6/2025).
- Loại phân loại có khớp số lưu hành không; số lưu hành có đúng model, đúng chủ sở hữu không; còn hiệu lực không.
- **Giá thiết bị y tế** (Điều 44, 45 NĐ 98/2021, đã đối chiếu nguyên văn 29/12/2026): niêm yết giá và kê khai giá theo pháp luật về giá, thay cho "công khai giá". Giá chào so với giá niêm yết. Chỉ gắn cờ.
- **Các mục khác (ghi vào checklist theo từng gói, không mặc định có hay không):** giấy phép nhập khẩu (không đặt mặc định bắt buộc; điều kiện áp dụng phải tra nguyên văn), chứng nhận chất lượng, hướng dẫn sử dụng, bảo hành và bảo trì, đào tạo sử dụng, kiểm định/hiệu chuẩn đối với thiết bị đo và thiết bị bức xạ theo pháp luật chuyên ngành.

**Điều khoản Luật Đấu thầu và NĐ 214/2025 liên quan riêng đến thiết bị y tế (đã thấy trong law-wiki, cần đọc nguyên văn trước khi áp dụng):**
- Điều 95 NĐ 214/2025 (Chương VI): khoản 1, thiết bị y tế, vật tư xét nghiệm thuộc danh mục mua sắm tập trung nhưng chưa có hoặc không có kết quả lựa chọn nhà thầu, hoặc thỏa thuận khung hết hiệu lực, thì cơ sở khám bệnh, chữa bệnh được tự mua sắm theo thông báo của đơn vị mua sắm tập trung (bổ sung v2.9; liên quan câu hỏi 11).
- Điều 30 khoản 1 điểm a và Điều 31 khoản 1 điểm c: gói mua thiết bị y tế được lựa chọn một giai đoạn một túi hoặc hai túi hồ sơ; thực tế của người dùng là một túi (mục 3.4.1.3).
- Điều 28: đàm phán giá, có trường hợp mua thuốc, thiết bị y tế, vật tư xét nghiệm chỉ có 01 hoặc 02 hãng sản xuất; Bộ Y tế quyết định việc áp dụng và ban hành danh mục.
- Điều 96 khoản 4 (quy định chuyển tiếp): hợp đồng vật tư, hóa chất kèm trách nhiệm cung cấp trang thiết bị y tế để sử dụng vật tư, hóa chất đó được ký trước ngày luật có hiệu lực thì tiếp tục thực hiện trong thời hạn hợp đồng nhưng không quá 05 năm. Nếu gói thầu có mô hình "hóa chất/vật tư kèm thiết bị", mô-đun phải tách riêng cấu hình thiết bị đi kèm và gắn cờ để người duyệt đối chiếu quy định hiện hành.

**Khoảng trống đã biết:** law-wiki-bidding-v2 chỉ nhắc thiết bị y tế rải rác, chưa có bộ văn bản chuyên ngành đầy đủ (mục 5.6). Workspace `phap_luat` cần bổ sung một nhánh chuyên ngành thiết bị y tế (mục 5.1), có đủ trạng thái hiệu lực và quan hệ sửa đổi theo chuẩn của law-wiki.

#### 3.4.5. Bẫy thường gặp với gói thiết bị y tế

*Nhóm 0: phía hồ sơ chào (đã có từ bản 2.3)*
- Cấu hình thiếu phụ kiện bắt buộc nên máy về không chạy được, hoặc phải mua thêm sau.
- Chào một model, catalogue đính kèm lại là model khác.
- Thông số chào khác yêu cầu nhưng ghi "tương đương" không có căn cứ.
- Số lưu hành sai loại, sai model, sai chủ sở hữu, hoặc đã hết hiệu lực (đối với trường hợp cấp khẩn cấp có thời hạn).
- Phụ kiện, vật tư tiêu hao, phần mềm không tương thích với máy chính hoặc với hệ thống sẵn có.
- Bảo hành ngắn hơn yêu cầu, hoặc không ghi rõ bảo trì, phụ tùng thay thế.
- Giá chào chưa tính đủ vật tư tiêu hao, phụ kiện, lắp đặt, đào tạo, trúng thầu rồi mới phát sinh.
- Thiết bị đã qua sử dụng hoặc tân trang nhưng hồ sơ không ghi rõ, trong khi HSMT yêu cầu thiết bị mới.

Nhóm 1 đã đối chiếu với luật; nhóm 2 và 3 là gợi ý, cần chuyên gia bổ sung và hiệu chỉnh theo kinh nghiệm thực tế.

*Nhóm 1: phía HSMT (gắn cờ cho người duyệt)*
- HSMT nêu nhãn hiệu, xuất xứ cụ thể mà chưa thấy thuộc ngoại lệ, hoặc nêu "hoặc tương đương" mà không định nghĩa nội hàm.
- HSMT yêu cầu giấy phép bán hàng/ủy quyền mà không lập luận thuộc trường hợp hàng hóa đặc thù, phức tạp.
- Bộ thông số chỉ có một model đáp ứng (nguy cơ định hướng một hãng).
- Thay thế hàng hóa trong thực hiện hợp đồng không đủ điều kiện tại khoản 27 Điều 140 NĐ 214/2025.

*Nhóm 2: phía hồ sơ chào (gợi ý)*
- So sánh giá trị theo điều kiện đo khác với yêu cầu mà không ghi chú.
- Bỏ sót các yếu tố quy về giá đánh giá (vật tư và phụ tùng thay thế ban đầu, dịch vụ sau bán hàng, chi phí vòng đời) khi HSMT dùng phương pháp giá đánh giá (mục 3.4.3).
- Hạ tầng/mặt bằng không đáp ứng (điện, khí, nước, diện tích, tải sàn, mạng).
- Vật tư tiêu hao ràng buộc một hãng (hệ thống kín), chi phí vật tư dài hạn không được cân nhắc.
- Phần mềm bản quyền theo thời hạn hoặc tính năng mở khóa phải trả riêng.
- Không ghi năm sản xuất, tình trạng, xuất xứ rõ ràng ở từng dòng cấu hình.
- Dẫn số lưu hành cũ thuộc giai đoạn chuyển tiếp đã hết mốc.

*Nhóm 3: bảo đảm dự thầu, giá và ưu đãi (bổ sung ở v2.9)*
- Bảo đảm dự thầu sai giá trị, thiếu thời gian hiệu lực, sai tên gói hoặc bên thụ hưởng, sai tên thành viên liên danh.
- Kê khai hàng được hưởng ưu đãi nhưng thiếu giấy tờ chứng minh, hoặc bỏ qua phần cộng ưu đãi khi dự báo thứ hạng giá.
- Số liệu nhập webform (giá, số lượng, model) không khớp bảng giá và catalogue đính kèm.

### 3.5. Đấu thầu qua mạng: E-HSMT và E-HSDT (bổ sung v2.9)

Gói thiết bị y tế đấu thầu rộng rãi được tổ chức trên Hệ thống mạng đấu thầu quốc gia (Chương VII NĐ 214/2025; Điều 98 đã được sửa một phần bởi Điều 9 NĐ 349/2026). Các điểm đã đối chiếu: khoản 1 điểm a Điều 98, yêu cầu về hợp lệ, năng lực, kinh nghiệm của gói hàng hóa nằm trong bảng dữ liệu, tiêu chuẩn đánh giá trên hệ thống, chủ đầu tư không được đính kèm file yêu cầu khác; khoản 3, gói hàng hóa một giai đoạn một túi, giá thấp nhất, không hồ sơ nào có ưu đãi thì hệ thống tự động xếp hạng theo giá; khoản 4, làm rõ qua hệ thống; khoản 6, chủ đầu tư đối chiếu tài liệu với nhà thầu trước khi trao hợp đồng. Vì vậy đầu vào và đầu ra của Luồng 1 đến 3 phải theo cấu trúc của hệ thống, không phải bộ hồ sơ giấy:

| Nội dung | Ảnh hưởng đến thiết kế |
|---|---|
| E-HSMT có phần webform (tiêu chuẩn đánh giá, phạm vi cung cấp, bảng giá) và phần file đính kèm (chương yêu cầu kỹ thuật, phụ lục) | Luồng 1 lấy phần có cấu trúc nếu được (câu hỏi 14), chỉ parse PDF cho phần file |
| E-HSDT gồm dữ liệu nhập webform và file đính kèm, ký bằng chữ ký số | Luồng 2 xuất dữ liệu để nhập webform và danh mục file; không mặc định xuất bộ DOCX hoàn chỉnh |
| Một phần năng lực kinh nghiệm được khai trên cơ sở dữ liệu nhà thầu của hệ thống | Kho năng lực (mục 6) phải đối chiếu với dữ liệu đã khai trên hệ thống; lệch là cờ (câu hỏi 17) |
| Lỗi hình thức kiểu hồ sơ giấy (thiếu chữ ký, dấu) ít còn ý nghĩa | Luồng 3 kiểm chữ ký số, file đọc được, khớp webform với file (mục 3.3) |

Giới hạn: định dạng và chức năng của hệ thống thay đổi theo từng đợt cập nhật; cần kiểm lại khi hệ thống đổi phiên bản (mục 10).

---

## 4. Kiến trúc tổng thể

```
HSMT (PDF/DOCX/scan) ──► [Parser: Docling + OCR] ──► Văn bản có cấu trúc (chương/mục/bảng)
                                                          │
                                                          ▼
                                             [LLM đọc toàn văn theo mục]
                                                          │
                                                          ▼
                                       Checklist + yêu cầu (JSON) ──► Luồng 1

┌──────────────────────── Kho tri thức (LightRAG) ────────────────────────┐
│  ws_phap_luat        ws_nang_luc_nha_thau        ws_hsmt_hsdt_cu         │
│  (luật, NĐ, TT,      (hợp đồng, nhân sự,         (HSMT/HSDT đã làm,      │
│   công văn)           thiết bị, tài chính)        bài học kinh nghiệm)   │
└──────────────────────────────────────────────────────────────────────────┘
          ▲                         ▲                         ▲
          │ tra cứu                 │ tra cứu                 │ tra cứu
          └───────────────┬─────────┴─────────────┬───────────┘
                          ▼                       ▼
                 [Agent đối chiếu]        [Agent soạn thảo / rà soát]
                          │                       │
                          └──────────┬────────────┘
                                     ▼
                         [Bộ sinh đầu ra: DOCX / XLSX / PDF]
                                     ▼
                      Người dùng rà soát, chỉnh sửa, ký duyệt
```

Sơ đồ trên chỉ vẽ phần lõi RAG; bốn nguồn `/msc`, law-wiki, tvpl, rules engine và lớp MCP xem mục 1.1 và 9.1 (cần vẽ lại sơ đồ đầy đủ khi chốt kiến trúc).

Ngoài ba workspace trên còn workspace `thiet_bi_y_te` (cấu hình chuẩn hãng, datasheet, cấu hình đã chào, số lưu hành; mục 5.1) phục vụ mô-đun thiết bị y tế (mục 3.4).

**Điều phối:** Hermes Agent (hoặc Claude Code) gọi từng bước, gửi thông báo khi xong.

**Lớp công cụ (MCP):** các khối trên được bọc thành MCP server (mục 9.1). `/msc` cấp dữ liệu gói thầu đầu vào (Luồng 0); law-wiki và tvpl cấp căn cứ pháp lý; LightRAG cấp tri thức nền; rules engine và exporter chạy tất định.

---

## 5. Thiết kế LightRAG

### 5.1. Workspace

| Workspace | Nội dung | Vòng đời |
|---|---|---|
| `phap_luat` | Luật, nghị định, thông tư, công văn hướng dẫn đấu thầu; **nhánh chuyên ngành trang thiết bị y tế (mục 3.4.4): NĐ 98/2021/NĐ-CP và các văn bản sửa đổi (NĐ 07/2023, NĐ 04/2025), TT 05/2022, TT 59/2025, TT 57/2025, văn bản về phân loại và số lưu hành; cần bổ sung vì law-wiki hiện chỉ nhắc rải rác.** Nguồn chính: repo `law-wiki-bidding-v2` (mục 5.6) | Dài hạn, cập nhật khi có văn bản mới |
| `thiet_bi_y_te` (mới, mục 3.4) | Danh mục thiết bị y tế đã làm: cấu hình chuẩn của hãng, cấu hình đã chào, bảng đáp ứng các gói trước, catalogue/datasheet, số lưu hành. Chỉ lập chỉ mục phần mô tả để tìm cấu hình tương tự; số liệu thông số lấy từ bảng có cấu trúc (mục 3.4.1.7) | Dài hạn, cập nhật sau mỗi gói, rà soát định kỳ vì hãng đổi model |
| `nang_luc_nha_thau` | Hồ sơ năng lực: pháp nhân, tài chính, hợp đồng, nhân sự, thiết bị, chứng chỉ | Dài hạn, cập nhật định kỳ |
| `hsmt_hsdt_cu` | HSMT/HSDT các gói đã làm, kết quả trúng/trượt, lý do | Dài hạn |
| `goi_thau_<mã>` (tùy chọn) | Tài liệu riêng của một gói đang làm (HSMT, addendum, Q&A làm rõ). **Chỉ dùng cho hỏi đáp tự do, không dùng để trích yêu cầu** (nguyên tắc 1) | Theo gói, lưu trữ sau khi đóng thầu |

### 5.2. Loại thực thể (entity types) gợi ý

**Pháp luật:** `VanBan`, `Dieu`, `Khoan`, `Diem`, `KhaiNiem` (ví dụ: nhà thầu liên danh, hợp đồng tương tự), `HinhThucLuaChon`, `PhuongThucDauThau`, `ThoiHan`, `MucPhat`.

**Năng lực nhà thầu:** `NhaThau`, `HopDong`, `ChuDauTu`, `DuAn`, `NhanSu`, `ChungChi`, `ThietBi`, `BaoCaoTaiChinh`, `LinhVuc`, `BaoLanh`.

**Đấu thầu:** `GoiThau`, `YeuCau`, `TieuChiDanhGia`, `BieuMau`, `RuiRo`.

**Thiết bị y tế (mới, mục 3.4):** `ThietBiYTe`, `CauHinh`, `DongCauHinh`, `PhienBanCauHinh`, `ThongSoKyThuat`, `DieuKienDo`, `PhuKien`, `PhanMem`, `SoLuuHanh`, `ChungNhan`, `BangDapUng`, `CoCanhBao`.

### 5.3. Quan hệ (relations) gợi ý

- `Dieu` —thuộc→ `VanBan`; `Khoan` —thuộc→ `Dieu`
- `VanBan` —hướng dẫn→ `VanBan`; `VanBan` —sửa đổi→ `VanBan`; `VanBan` —thay thế→ `VanBan`
- `YeuCau` —căn cứ→ `Dieu`
- `HopDong` —thực hiện bởi→ `NhaThau`; `HopDong` —thuộc→ `LinhVuc`; `HopDong` —chủ đầu tư→ `ChuDauTu`
- `NhanSu` —tham gia→ `HopDong`; `NhanSu` —có→ `ChungChi`
- `HopDong` —chứng minh→ `YeuCau` (quan hệ lập theo từng gói khi ánh xạ)
- `HSDT_cu` —dự thầu→ `GoiThau`; `GoiThau` —kết quả→ trúng/trượt
- `ThietBiYTe` —có→ `CauHinh`; `CauHinh` —gồm→ `PhuKien`; `ThongSoKyThuat` —thuộc→ `ThietBiYTe`; `ThietBiYTe` —có→ `SoLuuHanh`; `BangDapUng` —đối chiếu→ `YeuCau` và `ThongSoKyThuat`
- `CauHinh` —gồm→ `DongCauHinh` (cây cha-con); `CauHinh` —có→ `PhienBanCauHinh`; `DongCauHinh` —đáp ứng→ `YeuCau`; `DongCauHinh` —cần→ `DongCauHinh` (quan hệ phụ thuộc); `CoCanhBao` —căn cứ→ `Dieu`

### 5.4. Quy tắc nạp dữ liệu

1. **Văn bản pháp luật:** tách theo từng Điều (mỗi chunk là một Điều, kèm tên văn bản, chương, mục, hiệu lực). Không cắt ngang Điều. Phần này đã có sẵn trong law-wiki-bidding-v2 (mục 5.6), chỉ nạp lại.
2. **Hồ sơ năng lực:** mỗi hợp đồng, nhân sự, thiết bị là một tài liệu có trường cấu trúc (giá trị, ngày, chủ đầu tư, phạm vi). Ưu tiên nhập từ bảng tính có cấu trúc thay vì PDF scan.
3. **Metadata bắt buộc:** tên file, số trang, số hiệu văn bản, Điều/Khoản, ngày hiệu lực, trạng thái hiệu lực (còn/hết).
4. **Bảng và scan:** xử lý trước bằng Docling/OCR, kiểm tra mẫu trước khi nạp. Cân nhắc RAG-Anything nếu cần đa phương thức.
5. **Model trích xuất:** dùng model rẻ cho bước trích entity khi index, model mạnh cho bước trả lời và soạn thảo.
6. **Tên thực thể đủ định danh (bổ sung v2.9):** LightRAG gộp nút cùng tên, nên "Điều 26" của Luật, của NĐ 214/2025 và của NĐ 24/2024 có thể bị trộn. Tên thực thể pháp luật luôn có văn bản và tọa độ (`NĐ 214/2025 Điều 26 khoản 9`); tương tự với hợp đồng (số hợp đồng + chủ đầu tư) và model thiết bị (hãng + model). Phần luật nạp bằng chèn đồ thị tùy chỉnh từ frontmatter của law-wiki, không để LLM tự trích; nghị định, thông tư phải tách Điều trước (mục 5.6). Chỉ nạp bản `active` vào chỉ mục tìm ứng viên; bản cũ ở workspace lịch sử riêng.
7. **Tiếng Việt:** đặt ngôn ngữ đầu ra tiếng Việt và danh sách entity type (mục 5.2) trong cấu hình LightRAG; chọn embedding đa ngôn ngữ (ví dụ BGE-M3, multilingual-E5) và đưa vào phép thử 5.7. Chuẩn hóa Unicode NFC trước khi nạp.
8. **Cập nhật và xóa:** khi văn bản bị sửa đổi/thay thế, xóa tài liệu cũ theo doc id; ghim phiên bản LightRAG và backend lưu trữ; có test "nạp → sửa → xóa → truy vấn không còn trả bản cũ" trong golden set; kiểm tra `workspace` thực sự cô lập với backend đã chọn.

### 5.5. Chế độ truy vấn

| Tác vụ | Chế độ gợi ý | Ghi chú |
|---|---|---|
| Tra một Điều/Khoản cụ thể | **Không dùng RAG**: đọc trực tiếp file law-wiki theo metadata | Cần chính xác, có trích dẫn |
| Câu hỏi tổng hợp ("điều kiện nhà thầu liên danh gồm gì?") | `mix` (đồ thị + vector, kèm reranker) hoặc `hybrid` | Cần gom nhiều Điều và văn bản hướng dẫn |
| Tìm hợp đồng tương tự trong kho năng lực | `hybrid` + lọc theo lĩnh vực, giá trị, thời gian | Kiểm tra lại bằng bộ lọc cứng (ngày, giá trị) |
| Kiểm tra số liệu (doanh thu, giá trị hợp đồng) | **Không dùng RAG**, đọc từ dữ liệu có cấu trúc | Tránh sai số khi LLM tự tổng hợp |
| Mốc so sánh trong phép thử | `naive` (vector thuần) | Để biết đồ thị có thêm giá trị không (mục 5.7) |

### 5.6. Tích hợp law-wiki-bidding-v2 (kho pháp luật đã có)

**Hiện trạng** (đã đọc repo, commit `9fff129`, bản clone nông; kiểm lại 30/11/2026):
- Khoảng 1.760 trang trong `wiki/` theo pattern LLM Wiki, cộng 1.570 bản gốc Q&A trong `raw/`.
- `articles/`: 100 Điều của Luật Đấu thầu hợp nhất, mỗi Điều một file, frontmatter có `effective_date`, `status` (50 active, 46 amended, 4 repealed), `related_articles`, `anchors` tới từng khoản/điểm.
- `documents/`: NĐ 214/2025, NĐ 349/2026, TT 79/2025, TT 134/2026; NĐ 24/2024 và TT 80/2025 đánh dấu `superseded` kèm `superseded_by`.
- **Độ chi tiết khác nhau:** Luật tách theo Điều, có `anchors` tới khoản/điểm. NĐ 214/2025 và TT 79/2025 chỉ tách theo **chương** (`documents/nd-214-2025/chuong-01.md` … `chuong-14.md`), không có anchor theo Điều, quan hệ chỉ có `related_law_articles` ở cấp chương; NĐ 349/2026 và TT 134/2026 là một file. Trạng thái `amended` của NĐ 214/2025 chỉ ở cấp văn bản. Wikilink trong file Điều chủ yếu trỏ tới Q&A và chương, không sang Điều của nghị định.
- **Lỗi dữ liệu đã thấy (nên sửa ở repo law-wiki):** (1) `articles/dieu-4-giai-thich-tu-ngu.md` ghi 4 lần "Luật 57/2024 thay 'bên mời thầu' bằng 'chủ đầu tư'" và chú thích 13 ghi "Luật 22/2023", trong khi bản gốc ghi Luật 90/2025; (2) `documents/nd-24-2024.md` có `superseded_by: ["superseded"]` thay vì trỏ tới NĐ 214/2025; (3) không có trạng thái theo từng Điều của NĐ 214/2025 sau khi NĐ 349/2026 sửa. (Bổ sung 01/12/2026, khi làm hạng mục 0.5) (4) bản NĐ/TT trong `wiki/documents/` không đồng nhất: TT 79/2025 và TT 134/2026 ở đó là **tóm tắt**, nguyên văn chỉ có ở `raw/`; file chương NĐ 214/2025 có chú thích `> [!NOTE]` do wiki tự thêm. Lớp tra luật (`bid_core/law/`) chỉ đọc nguyên văn và loại chú thích. NĐ 165/2026 và NĐ 170/2026 cũng sửa NĐ 214/2025 nhưng không nạp (người dùng chốt: ít liên quan đấu thầu).
- `concepts/` (38), `chapters/` (10), `syntheses/` (15 chuyên đề), `qa/` (1.570 tình huống, có `related_articles`), cùng `INDEX`, `SCHEMA`, `LOG`, `scripts/lint.py` và skill `tra-cuu-luat-dau-thau`.

**Kết luận:** đây chính là lớp `phap_luat` đã dựng sẵn. Với **Luật** thì đã tách theo Điều và có trạng thái hiệu lực, chỉ cần ghép vào. Với **nghị định, thông tư** vẫn phải viết bước tách Điều (theo dòng `**Điều N.**` trong file chương), sinh anchor theo Điều/khoản, và gắn quan hệ "sửa đổi" từ NĐ 349/2026 (Điều 1–19 của NĐ 349 sửa NĐ 214) vào từng Điều bị sửa. (Sửa 01/12/2026) Theo thiết kế của law-wiki, văn bản dưới luật (nghị định, thông tư, quyết định) cố ý **không** tách thành từng Điều; vì vậy eliteDesk chỉ tách lúc chạy và giữ chỉ mục trong `bid_core/law/`, không ghi file đã tách vào law-wiki và không gửi phần tách ngược lên law-wiki. Nguồn trích dẫn vẫn là file nguyên văn của wiki (đường dẫn + dòng).

**Cách ghép (ba lớp)**
1. **Nguồn sự thật và trích dẫn:** wiki là nguồn chuẩn. Mọi trích dẫn pháp luật của hệ thống trỏ về `wiki/articles/dieu-X-...md#khoan-N` hoặc `wiki/documents/...`. Khi đã biết số Điều thì đọc trực tiếp file, không qua RAG.
2. **Tìm theo ngữ nghĩa:** từ một yêu cầu HSMT cần tìm Điều liên quan thì dùng chỉ mục LightRAG (workspace `phap_luat`) nạp từ `wiki/` (articles, documents, concepts, syntheses; Q&A nạp riêng hoặc gắn nhãn). LightRAG chỉ trả **ứng viên**; bước cuối luôn mở lại file wiki để lấy đúng câu chữ và kiểm tra `status`. Wikilink và `related_articles` đã là đồ thị quan hệ, nên cân nhắc nạp trực tiếp quan hệ này thay vì để LightRAG tự suy (LightRAG có cơ chế chèn đồ thị tùy chỉnh, cần kiểm tra theo phiên bản đang dùng) để giảm chi phí và tránh trùng lặp.
3. **Kiểm tra hiệu lực bằng luật cứng:** không trích trang có `status: superseded/repealed` trừ khi đối chiếu lịch sử; so mốc của gói thầu với `effective_date`; mốc dùng để so lấy theo điều khoản chuyển tiếp của từng văn bản (phê duyệt kế hoạch lựa chọn nhà thầu, phát hành HSMT hay ký hợp đồng tùy văn bản), lưu thành trường `moc_chuyen_tiep` của văn bản thay vì một quy tắc chung; trường hợp gói thầu bắt đầu trước thời điểm đổi luật thì gắn cờ để người duyệt xét điều khoản chuyển tiếp.

**Đóng gói:** giữ hai repo tách nhau (luật cập nhật độc lập). Repo bid-assistant gắn law-wiki bằng git submodule hoặc đường dẫn cấu hình; skill `bid-assistant` gọi lại skill `tra-cuu-luat-dau-thau` cho việc tra cứu thuần túy, và bổ sung bước "từ yêu cầu HSMT → Điều ứng viên".

**Ghép skill tvpl (quy trình lập luận pháp lý)**

tvpl (`hermes-agent/docs-project/tvpl`, tên skill `tu-van-phap-luat`, nằm trong bộ LegalKit-VN) là quy trình, không phải kho luật: định danh vấn đề theo 5 trục (đối tượng, hành vi, tác động, phạm vi, **thời điểm**), dựng bảng nguồn sự thật (SOT) gồm trích dẫn nguyên văn có tọa độ (văn bản, số hiệu, Điều, Khoản, Điểm), chạy vòng PDCA mở rộng, giải quyết xung đột theo *lex superior / posterior / specialis*, và lưu vết từng phase.

Phân vai để không trùng nhau:
- **law-wiki** là nơi lấy nguyên văn và `status`. Bảng SOT của tvpl lấy trích dẫn từ law-wiki, **không tìm trên web** khi law-wiki đã có; chỉ tra ngoài (Thư viện Pháp luật) cho phần law-wiki chưa phủ, ví dụ luật chuyên ngành thiết bị y tế.
- **LightRAG `phap_luat`** gợi ý Điều ứng viên cho bước tìm keyword ban đầu.
- **tvpl** chỉ chạy khi gặp tình huống cần lập luận (yêu cầu bất thường, xung đột văn bản, chuyển tiếp hiệu lực, căn cứ chuyên ngành); việc tra Điều thuần túy vẫn dùng `tra-cuu-luat-dau-thau`.
- Đầu ra pháp lý của hệ thống luôn kèm tọa độ trích dẫn và là **cờ cho người duyệt**, không phải kết luận (nguyên tắc ở mục 3.4.4).

**Vấn đề cần xử lý**
- **Q&A phần lớn là thực tiễn theo luật cũ.** Trong 1.570 bài, khoảng 1.149 (73%) hỏi từ 2014-2021 và khoảng 754 bài (48%) dẫn NĐ 63/2014 hoặc Luật 43/2013. Chỉ dùng làm tham khảo thực tiễn, không làm căn cứ pháp lý; lọc theo năm và văn bản được dẫn, và gắn nhãn "căn cứ cũ" khi trích.
- **Thuật ngữ cũ–mới.** Theo Điều 4 khoản 1 Luật hợp nhất, "bên mời thầu" chỉ còn dùng cho lựa chọn nhà đầu tư; với lựa chọn nhà thầu dùng "chủ đầu tư" (**đã đối chiếu bản hợp nhất gốc `raw/luat-dau-thau-22-57-90.md`:** khoản 1 Điều 4 sửa theo điểm a khoản 3 Điều 1 Luật 90/2025/QH15, cụm từ "bên mời thầu" thay bằng "chủ đầu tư" theo khoản 50, 51 Điều 1 Luật 90/2025/QH15, hiệu lực 01/7/2025; bản 2.8 ghi Luật 57/2024 là sai, do trang wiki Điều 4 gắn nhãn sai; NĐ 214/2025 dùng "chủ đầu tư" 341 lần và không dùng "bên mời thầu"). Q&A cũ, HSMT cũ và tài liệu của hãng/đại lý vẫn dùng "bên mời thầu". Cần bảng ánh xạ thuật ngữ khi nạp dữ liệu và khi viết prompt để hệ thống không gán sai vai.
- **Phạm vi chưa phủ** (theo những gì mình thấy trong repo): chưa có bộ mẫu HSMT/HSDT chuẩn theo loại gói thầu như tài liệu riêng (chỉ có mẫu hồ sơ yêu cầu chỉ định thầu ở TT 134), và chưa có văn bản chuyên ngành như trang thiết bị y tế (chỉ được nhắc rải rác trong khoảng 40 trang). Cần bổ sung nếu hệ thống phục vụ các gói đó.
- **Cập nhật thủ công:** wiki được ingest từng đợt (xem `LOG.md`). Cần quy trình theo dõi văn bản mới và chạy `lint.py` trước khi dùng.
- **Skill hiện có** viết cho tra cứu bằng grep theo `related_articles`; chưa có chức năng đối chiếu theo yêu cầu HSMT, đó là phần bid-assistant bổ sung.

### 5.7. GraphRAG hay LightRAG: quyết định và phép thử

**Quyết định: giữ LightRAG.** Chưa có nghiên cứu nào so sánh hai bên trên văn bản đấu thầu tiếng Việt, nên đây là quyết định theo đặc điểm của hệ thống, kèm phép thử để xác nhận.

**Lý do**
1. **Dữ liệu liên tục có tài liệu mới** (HSMT/HSDT cũ, kết quả từ MSC, cấu hình thiết bị). LightRAG gộp nút và cạnh vào đồ thị sẵn có; GraphRAG của Microsoft phải dựng lại cấu trúc cộng đồng khi cập nhật (theo bài gốc LightRAG).
2. **Chi phí truy xuất:** bài LightRAG nêu truy xuất dưới 100 token và một lần gọi API, so với khoảng 610.000 token và hàng trăm lần gọi của GraphRAG ở bộ dữ liệu Legal. Lưu ý chi phí **dựng chỉ mục** của hai bên ngang nhau và cao (GraphRAG-Bench: khoảng 83,9 triệu token với LightRAG, 79,9 triệu với GraphRAG), nên lợi thế nằm ở truy xuất và cập nhật, không phải ở lập chỉ mục. Prompt của LightRAG vẫn khoảng 10⁴ token, cần kiểm soát độ dài ngữ cảnh.
3. **Đồ thị pháp lý đã có sẵn** trong law-wiki (`related_articles`, wikilink, trạng thái hiệu lực, mục 5.6); không cần để GraphRAG dựng cộng đồng và báo cáo cộng đồng cho phần luật.
4. **Bài toán chính là tra cứu và đối chiếu chính xác** (điều khoản nào, thông số nào, hồ sơ nào đạt). Nghiên cứu "When to Use Graphs in RAG" cho thấy với câu hỏi tra cứu đơn giản RAG thường đã đủ; đồ thị có lợi hơn ở suy luận phức tạp và tổng hợp. Điều này khớp với thiết kế: bộ luật cứng quyết định đạt/không đạt, RAG chỉ đưa ứng viên.

**Chênh lệch chất lượng giữa hai bên là nhỏ.** Bài LightRAG: tỉ lệ thắng trước GraphRAG khoảng 50-55% ở các tiêu chí chính (riêng "đa dạng" cao hơn), bộ Mix gần hòa; giám khảo và bộ sinh là cùng một mô hình. GraphRAG-Bench: độ chính xác sinh câu trả lời LightRAG 71,22, Microsoft GraphRAG 72,50, mốc không dùng RAG 70,68.

**Khi nào mới cân nhắc GraphRAG:** nhu cầu tổng hợp trên cả kho (ví dụ xu hướng yêu cầu kỹ thuật của các gói thầu cùng loại qua nhiều năm). Nếu cần, chỉ thử trên workspace `hsmt_hsdt_cu`.

**Phép thử (làm khi có golden set, mục 7):** ba cấu hình là vector/hybrid thường (`naive`), LightRAG (`mix`, `hybrid`), và GraphRAG nếu cần; thử ít nhất hai mô hình embedding đa ngôn ngữ. Đo: trúng đúng Điều/Khoản, trúng đúng thông số hoặc hồ sơ, tỉ lệ bỏ sót, token và thời gian cho lập chỉ mục, cập nhật và truy vấn. Riêng workspace `nang_luc_nha_thau` (chủ yếu dữ liệu có cấu trúc và vài đoạn mô tả), thử thêm cấu hình đơn giản **SQLite FTS5 + embedding** (rag-tender dùng cách này, không dùng đồ thị) để biết có cần LightRAG cho kho này không. Mọi số liệu trong tài liệu tham khảo là tiếng Anh/Trung và dùng GPT-4o-mini; không thay được phép thử này. Với kho luật (đã có đồ thị sẵn trong law-wiki), cũng thử FTS5 + embedding + duyệt `related_articles`: nếu đủ, LightRAG chỉ cần cho `hsmt_hsdt_cu` và `thiet_bi_y_te`.

**Cải tiến nhỏ đáng thử sau:** khi một câu hỏi cần nhiều kho (luật, năng lực, HSDT cũ), chia ngân sách ngữ cảnh theo từng kho để nguồn lớn không lấn át nguồn nhỏ (ý từ W-RAG, mục 15).

---

## 6. Kho năng lực nhà thầu (dữ liệu kê khai sẵn)

Thông tin nhà thầu và năng lực đã được kê khai sẵn. Đây là **dữ liệu có cấu trúc**, không phải tài liệu để RAG "đoán". Mô hình tham khảo: TenderIQ (LLM đọc HSMT, bộ luật cứng có phiên bản kiểm tra hồ sơ năng lực thực tế).

### 6.1. Nguyên tắc

1. **Một nguồn sự thật duy nhất** (SQLite/PostgreSQL hoặc YAML/JSON có phiên bản). LightRAG chỉ lập chỉ mục phần mô tả (thuyết minh dự án cũ, mô tả kinh nghiệm), không giữ số liệu gốc.
2. **Mỗi bản ghi có bằng chứng và vòng đời:** link file bằng chứng, hiệu lực từ/đến, người xác nhận, ngày xác nhận, trạng thái (còn hiệu lực / sắp hết hạn / hết hạn).
3. **Đạt/không đạt do code quyết định.** Các ngưỡng định lượng (doanh thu bình quân, giá trị hợp đồng tương tự, số năm kinh nghiệm, số nhân sự, thời hạn chứng chỉ, hạn mức bảo lãnh) được kiểm tra bằng bộ luật cứng. LLM chỉ giải thích kết quả, không tự tính.
4. **Không bịa năng lực.** Yêu cầu nào chưa có bằng chứng thì hệ thống ghi "chưa có bằng chứng", không điền cho đủ. Kê khai không trung thực là rủi ro bị loại hoặc bị xử lý theo quy định.
5. **Xác nhận trước mỗi gói:** người phụ trách xác nhận lại dữ liệu liên quan trước khi dùng vào HSDT.

### 6.2. Gợi ý bảng dữ liệu

| Bảng | Trường chính |
|---|---|
| `nha_thau` | tên, mã số thuế, địa chỉ, người đại diện, ngành nghề, ngày thành lập |
| `bao_cao_tai_chinh` | năm, doanh thu, lợi nhuận, tổng tài sản, nợ, file kiểm toán |
| `hop_dong` | số hợp đồng, chủ đầu tư, lĩnh vực, giá trị, ngày ký/nghiệm thu, vai trò (độc lập/liên danh/thầu phụ), tỉ lệ đảm nhận, file bằng chứng |
| `nhan_su` | họ tên, chức danh, chứng chỉ, số năm kinh nghiệm, dự án đã tham gia, trạng thái hợp đồng lao động |
| `thiet_bi` | loại, số lượng, sở hữu/thuê, năm sản xuất, tình trạng, giấy tờ |
| `chung_chi` | loại, số, cơ quan cấp, hiệu lực từ/đến, file |
| `bao_lanh` | ngân hàng, hạn mức, hiệu lực |
| `bang_chung` | id, loại, đường dẫn file, hash, ngày tải lên, người xác nhận |
| `thiet_bi_y_te` (mới, mục 3.4) | tên thiết bị, hãng, model, nước sản xuất, loại phân loại (A/B/C/D), số lưu hành, ngày cấp, chủ sở hữu số lưu hành, file catalogue/datasheet |
| `cau_hinh` (mới, mục 3.4.1) | mã cấu hình, mã gói, giai đoạn (chuẩn hãng/yêu cầu/chào/hợp đồng), phiên bản, mã băm, người duyệt, ngày khóa |
| `dong_cau_hinh` (mới, mục 3.4.1.5) | mã dòng, mã cha, vai trò, tên gốc, tên chuẩn hóa, hãng, model, xuất xứ, năm sản xuất, tình trạng, số lượng, đơn vị, mã HS, nguồn, delta so với chuẩn hãng, xác nhận |
| `thong_so_ky_thuat` (mới, mục 3.4.1.6) | mã dòng, tham số, toán tử, giá trị, đơn vị, điều kiện đo, loại tiêu chí (cơ bản/không cơ bản), điểm tối đa (nếu chấm điểm), bằng chứng |
| `cau_hinh_chuan_hang` (mới, mục 3.4.1.7) | hãng, model, phiên bản/năm, cấu hình chuẩn, file gốc, ngày cập nhật, trạng thái xác nhận với catalogue hiện hành |
| `bang_dap_ung` (mới, mục 3.4.3) | mã gói, STT yêu cầu, tiêu chí tổng quát, loại tiêu chí (cơ bản/không cơ bản), điểm tối đa (nếu chấm điểm), giá trị yêu cầu, giá trị chào, bằng chứng, vị trí trong HSDT, kết quả (Đáp ứng/Không đáp ứng/Chấp nhận được/Không áp dụng/Cần làm rõ), cờ (vượt/tương đương/điều kiện đo khác...), ghi chú |

### 6.3. Bộ luật kiểm tra (rules pack)

- Lưu dưới dạng file khai báo (YAML) có **phiên bản**, ví dụ: `doanh_thu_binh_quan >= X trong N năm gần nhất`, `so_hop_dong_tuong_tu >= K với giá trị >= Y%`, `chung_chi.con_hieu_luc_den >= ngay_dong_thau`.
- Mỗi luật gắn với **Điều/Khoản** trong `phap_luat` hoặc **mục cụ thể trong HSMT**, để kết quả truy về căn cứ.
- Đầu ra mỗi luật: `Đạt / Không đạt / Thiếu dữ liệu`, kèm giá trị đã dùng và bằng chứng.
- **Nhóm luật thiết bị y tế (mục 3.4):** (a) luật phụ thuộc, thành phần nào đòi thành phần nào (`phu_kien_bat_buoc.yaml`); (b) luật so sánh thông số theo toán tử và điều kiện đo; (c) luật số lưu hành: loại phân loại, model, chủ sở hữu, hiệu lực; (d) luật cờ pháp lý khi đọc HSMT: nêu nhãn hiệu/xuất xứ cụ thể, yêu cầu giấy phép bán hàng, thiếu nội hàm "tương đương", chỉ một model đáp ứng; (e) luật kiểm tra thay thế hàng hóa trong thực hiện hợp đồng (khoản 27 Điều 140 NĐ 214/2025). Mỗi luật gắn với điều khoản căn cứ trong law-wiki.
- **Hợp đồng tương tự đếm theo từng dự án** (từ rag-tender, mục 16): không cộng gộp giá trị của nhiều hợp đồng khác nhau để đạt ngưỡng, trừ khi HSMT cho phép rõ; mỗi hợp đồng đối chiếu riêng với điều kiện về tính chất, quy mô và thời gian.
- **Bảo đảm dự thầu và hiệu lực E-HSDT (bổ sung v2.9):** giá trị và đồng tiền theo HSMT; thời gian hiệu lực của bảo đảm không ngắn hơn yêu cầu (thường bằng hiệu lực E-HSDT cộng 30 ngày, tra lại Điều 14 Luật); tên gói, bên thụ hưởng, tên nhà thầu hoặc đủ thành viên liên danh; hiệu lực E-HSDT không ngắn hơn yêu cầu HSMT.
- **Ưu đãi (bổ sung v2.9):** hàng chào có thuộc diện ưu đãi không, đủ giấy tờ chứng minh không; tính phần cộng ưu đãi khi dự báo thứ hạng giá (mục 3.4.3).
- **Ngôn ngữ biểu thức:** luật YAML dùng một ngôn ngữ biểu thức an toàn (ví dụ JSONLogic hoặc CEL), không dùng `eval`; đơn vị chuẩn hóa bằng thư viện (ví dụ `pint`) cộng bảng đơn vị chuyên ngành (mmHg, cmH₂O, lp/mm...).
- **Chứng chỉ, giấy phép kiểm theo ngày đóng thầu**, không theo ngày hiện tại (có sẵn `con_hieu_luc_den >= ngay_dong_thau`; áp dụng nhất quán cho mọi loại chứng chỉ, kể cả số lưu hành và giấy phép bán hàng).

### 6.4. Quy trình cập nhật

1. Nhập hoặc sửa dữ liệu qua form/bảng tính có kiểm tra định dạng.
2. Gắn bằng chứng, người xác nhận ký duyệt.
3. Cảnh báo định kỳ các mục sắp hết hạn (chứng chỉ, bảo lãnh, báo cáo tài chính năm mới).
4. Đồng bộ phần mô tả sang LightRAG `nang_luc_nha_thau` sau khi dữ liệu đã được xác nhận.

---

## 7. Vòng cải tiến PDCA

Áp dụng PDCA ở **hai vòng lồng nhau**: vòng theo từng gói thầu và vòng cải tiến hệ thống qua nhiều gói. Giai đoạn đầu chỉ cần nhật ký đối chiếu (mục 16.5) và diff checklist; họp quý và wiki bài học (mục 7.4) làm khi đã có vài gói thật.

### 7.1. Vòng 1: theo từng gói thầu

| Bước | Nội dung |
|---|---|
| **Plan** | Phân tích HSMT, lập checklist, xác định yêu cầu bắt buộc, phân công, đặt mốc thời gian lùi từ ngày đóng thầu |
| **Do** | Ánh xạ năng lực, soạn HSDT, thu thập bằng chứng còn thiếu |
| **Check** | Rà soát tuân thủ, nhất quán nội bộ, lỗi hình thức, chấm thử |
| **Act** | Sửa, bổ sung, gửi yêu cầu làm rõ HSMT nếu cần; lặp Check-Act đến khi đạt trước hạn nộp |

### 7.2. Vòng 2: cải tiến hệ thống

| Bước | Nội dung |
|---|---|
| **Plan** | Đặt chỉ số: tỉ lệ sót yêu cầu bắt buộc (mục tiêu gần 0), tỉ lệ đề xuất AI bị người sửa, số lỗi bắt được trước khi nộp, thời gian lập hồ sơ, độ lệch giữa điểm chấm thử và điểm thực tế |
| **Do** | Chạy hệ thống trên gói thật; ghi lại mọi đề xuất của AI và mọi chỉnh sửa của người |
| **Check** | Đối chiếu với kết quả thật: kết quả lựa chọn nhà thầu, lý do bị loại hoặc bị trừ điểm, yêu cầu làm rõ; so sánh với bộ test chuẩn (golden set) |
| **Act** | Cập nhật prompt, schema JSON, bộ luật, kho tri thức, danh mục bẫy thường gặp; ghi lại thay đổi và đo lại ở vòng sau |

### 7.3. Dữ liệu cần ghi để PDCA chạy được (nhật ký đánh giá)

Mỗi gói thầu lưu một bản ghi gồm:
- HSMT gốc và addendum (có phiên bản).
- Checklist AI sinh ra và bản người đã sửa (diff).
- Báo cáo rà soát, điểm chấm thử.
- Kết quả cuối: trúng/trượt, điểm thực tế, lý do (nếu công bố hoặc nhận được thông báo).
- Thời gian từng bước và số lần sửa.
- **Nhật ký đối chiếu theo từng tiêu chí** (mục 16.5): yêu cầu gốc, vị trí nguồn, bằng chứng, luật áp dụng, kết quả do code tính, giải thích của LLM, người duyệt và thời điểm.

Bản ghi này đồng thời được nạp vào `hsmt_hsdt_cu` để làm nguồn học cho gói sau, và dùng để mở rộng golden set.

### 7.4. Wiki học từ kinh nghiệm (lớp llm-wiki thứ hai)

Bước **Act** của PDCA ghi vào một wiki riêng `bid-lessons-wiki/`, dùng chung chuẩn với law-wiki (`SCHEMA.md`, `LOG.md`, `lint.py`): trang bẫy thường gặp, bài học theo lĩnh vực, ghi chú theo chủ đầu tư. Mỗi trang phải trích dẫn về Điều trong law-wiki và về gói thầu gốc; người duyệt phê chuẩn trước khi trang có hiệu lực. Wiki này nằm trong git và chính là phần `references/` của skill. Đây là chỗ duy nhất llm-wiki bổ sung giá trị mới; phần pháp luật đã có law-wiki.

### 7.5. Chu kỳ rà soát

- **Sau mỗi gói:** họp rút kinh nghiệm ngắn, cập nhật danh mục bẫy và bộ luật.
- **Hàng quý:** xem chỉ số, quyết định thay đổi prompt/schema/model.
- **Khi có văn bản pháp luật mới:** cập nhật `phap_luat`, chạy lại golden set để phát hiện suy giảm chất lượng.

---

## 8. Quy trình xử lý một gói thầu (end-to-end)

1. **Tiếp nhận:** lấy gói từ MSC (Luồng 0, mục 3.0) hoặc nhận file HSMT và addendum từ người dùng, đặt mã gói.
2. **Parse:** Docling/OCR → văn bản theo chương, mục; kiểm tra chất lượng bảng biểu.
3. **Phân tích (Luồng 1):** LLM đọc toàn văn → JSON yêu cầu, tiêu chí, rủi ro → checklist. Với gói thiết bị y tế: trích thêm bảng cấu hình yêu cầu (mục 3.4.1).
4. **Đối chiếu pháp luật:** với mỗi yêu cầu bất thường, truy vấn `phap_luat` để kiểm tra có phù hợp quy định không. Với gói thiết bị y tế: kiểm tra thêm phân loại và số lưu hành (mục 3.4.4).
5. **Ánh xạ năng lực (Luồng 2):** truy vấn `nang_luc_nha_thau` → bằng chứng cho từng yêu cầu → báo cáo khoảng trống. Với gói thiết bị y tế: lập cấu hình chào và so sánh cấu hình (mục 3.4.1.3 và 3.4.2).
6. **Soạn thảo:** điền biểu mẫu, viết thuyết minh, tham khảo `hsmt_hsdt_cu`.
7. **Rà soát (Luồng 3):** đối chiếu, kiểm tra nhất quán, chấm thử. Với gói thiết bị y tế: lập bảng đáp ứng (mục 3.4.3) và kiểm tra các bẫy ở mục 3.4.5.
8. **Người duyệt:** sửa, bổ sung, ký đóng dấu. Với gói thiết bị y tế: duyệt và **khóa phiên bản cấu hình** (mục 3.4.1.3) trước khi nộp.
9. **Lưu trữ:** nạp HSDT và kết quả vào `hsmt_hsdt_cu` để học cho các gói sau.

---

## 9. Công nghệ đề xuất

| Lớp | Công cụ |
|---|---|
| RAG | **LightRAG** (đồ thị tri thức + vector) |
| Parser | Docling, PDFPlumber, OCR cho bản scan |
| LLM | Claude (đọc toàn văn, soạn thảo, rà soát); model nhỏ rẻ cho trích entity khi index |
| Điều phối | Hermes Agent hoặc Claude Code |
| Đầu ra | python-docx (DOCX), openpyxl (XLSX) |
| Lưu trữ cấu trúc | SQLite/PostgreSQL cho hồ sơ năng lực dạng bảng |
| Giao diện | Giai đoạn đầu: skill + MCP gọi từ Claude Code, Claude Desktop, Hermes; **sau khi xong lõi: ứng dụng desktop `eliteDesk` (Tauri v2 + React 19)** |
| Tích hợp sẵn có | `/msc` (dữ liệu Mua sắm công), law-wiki-bidding-v2, tvpl, LightRAG |

### 9.1. Lõi: skill + MCP (làm trước)

Lõi gồm `sidecar-doc` (Python) và các skill. Làm xong, chạy thử trên HSMT thật bằng Claude Code/Hermes, rồi mới làm ứng dụng (mục 9.2).

- **Thành phần của `sidecar-doc`:** Parser (`Docling` / `PDFPlumber` / OCR), `LightRAG` (4 workspace), `rules_engine.py` (so sánh thông số và kiểm tra luật cứng), Exporter (`python-docx` / `openpyxl`).
- **Chế độ gọi LLM mặc định (API Key BYOK):** gọi trực tiếp Claude API / Gemini API bằng API Key lưu cục bộ (Keychain / Credential Manager) cho các luồng chạy ngầm (đọc toàn văn HSMT → JSON, LightRAG indexing, rà soát).
- **Chế độ MCP Server:** `sidecar-doc` đồng thời mở MCP Server nối vào SQLite gói thầu, `law-wiki-bidding-v2`, `LightRAG`, `rules_engine.py` và skill `/msc`, để dùng Claude Desktop / Claude Code (gói Pro/Max hợp lệ sẵn có) đọc sâu, hỏi đáp, soạn HSDT trên kho dữ liệu của hệ thống.
- **Nhóm công cụ MCP (tên gợi ý):**

| Nhóm | Công cụ gợi ý | Nguồn |
|---|---|---|
| `msc_*` | `msc_tbmt` (gồm biên bản mở thầu, kết quả), `msc_khlcnt`, `msc_price` (lệnh `msc <tab>`), `msc_watchlist` (`msc fl`), `msc_export` (`msc exp`), `msc_status`; gọi qua `lib/msc_mvp_router.py`. Bổ sung (mục 3.0.1): `msc_hsmt_download` (tải E-HSMT qua phiên đăng nhập hoặc lấy từ thư mục `DOWNLOAD\` của agent), `msc_receipt_read` (đọc biên nhận nộp thầu), `msc_hsdt_prepare` (gói nộp đã kiểm, **không upload, không ký**) | bọc script của skill `/msc` (submodule, ghim commit), không sao chép; phần bổ sung viết trong `bid-assistant`, đề xuất upstream sau |
| `law_*` | `law_get_article`, `law_search_candidates`, `law_check_status`, `law_sot_build` (với nghị định, thông tư cần bước tách Điều ở mục 5.6) | law-wiki, LightRAG `phap_luat`, quy trình tvpl |
| `hsmt_*` | `hsmt_parse`, `hsmt_extract`, `hsmt_flags` | parser, LLM đọc toàn văn, bộ luật cờ |
| `cap_*` | `cap_map_evidence`, `cap_gap_report` | kho năng lực có cấu trúc, LightRAG `nang_luc_nha_thau` |
| `med_*` | `med_build_config`, `med_compare_config`, `med_check_registration` | mô-đun 3.4, LightRAG `thiet_bi_y_te` |
| `rules_*`, `export_*` | `rules_check`, `export_docx`, `export_xlsx` | rules engine, exporter |

- Các script tất định (bộ luật, kiểm tra nhất quán, xuất file) chạy ngoài LLM, như nguyên tắc ở mục 12.3.

### 9.2. Ứng dụng desktop `eliteDesk` (làm sau khi xong lõi)

- **Nền tảng:** Tauri v2 + Rust + SQLite (`rusqlite`) + React 19 / TypeScript (bỏ hoàn toàn kênh trình duyệt/Muse).
- **Điều kiện bắt đầu:** lõi ở các giai đoạn 0 đến 3 (mục 11) đã đạt tiêu chí, đo trên HSMT thật.
- **Phạm vi mỏng:** chỉ làm những việc skill làm kém: duyệt và sửa bảng đáp ứng, khóa phiên bản cấu hình, quản lý hồ sơ năng lực, hàng đợi gói thầu và hạn nộp, ký duyệt.
- **Không viết lại lõi:** ứng dụng gọi `sidecar-doc` qua MCP/IPC, dùng cùng schema và cùng SQLite.
- **Lợi thế của app so với artifact:** dữ liệu năng lực lưu và xử lý cục bộ, không đi qua môi trường đám mây của artifact (mục 12.3); nhưng nội dung gửi tới API Claude/Gemini vẫn ra khỏi máy, cần quy định rõ loại dữ liệu nào được gửi.

---

## 10. Rủi ro và cách giảm thiểu

| Rủi ro | Mức độ | Giải pháp |
|---|---|---|
| HSMT scan kém, bảng phức tạp | Cao | OCR + kiểm tra mẫu + người rà soát bảng quan trọng |
| Sót yêu cầu bắt buộc | Cao | Đọc toàn văn (không dựa truy xuất chunk), chạy hai lượt độc lập rồi so sánh |
| Trích dẫn pháp luật sai hoặc văn bản hết hiệu lực | Cao | Metadata hiệu lực, cập nhật kho định kỳ, bắt buộc kèm Điều/Khoản |
| LLM sai số liệu tài chính | Cao | Lấy số từ dữ liệu có cấu trúc, không để LLM tự tính |
| Lẫn dữ liệu giữa các gói/nhà thầu | Trung bình | Tách workspace, kiểm soát quyền truy cập |
| Chi phí index LightRAG lớn | Trung bình | Model rẻ cho trích entity, index theo lô, chỉ nạp tài liệu cần thiết |
| HSMT sửa đổi phút chót | Trung bình | Quản lý phiên bản, chạy lại phân tích khi có addendum |
| Lộ thông tin nhạy cảm của nhà thầu | Trung bình | Triển khai nội bộ hoặc ẩn dữ liệu nhạy cảm, kiểm soát log |
| Phụ thuộc hoàn toàn vào AI | Cao | Giữ nguyên tắc người duyệt và ký cuối, ghi rõ "bản dự thảo" |
| Cấu hình thiết bị y tế thiếu phụ kiện, máy về không chạy được | Cao | Bảng cấu hình phải liệt kê đủ thành phần dùng được (mục 3.4.1); người duyệt chốt danh mục trước khi nộp |
| Chào "tương đương" không có căn cứ, hoặc số lưu hành sai model/loại | Cao | So sánh bằng bộ luật cứng, kết luận "tương đương" phải có căn cứ và người duyệt đồng ý; kiểm tra số lưu hành theo từng model (mục 3.4.4) |
| Catalogue/model chào không khớp nhau | Trung bình | Đối chiếu ba cặp ở mục 3.4.2 (HSMT – cấu hình chào – catalogue) trước khi lập bảng đáp ứng |
| Thư viện cấu hình chuẩn lỗi thời (hãng đổi model/phiên bản) | Trung bình | Gắn ngày cập nhật và trạng thái xác nhận với catalogue hiện hành; cảnh báo quá hạn rà soát (mục 3.4.1.7) |
| Kiểm tra cạnh tranh sai vì thư viện thiếu hãng, hoặc bộ thông số chỉ một model đáp ứng | Trung bình | Chỉ gắn cờ, ghi rõ phạm vi thư viện đã dùng, người duyệt quyết định (mục 3.4.1.4) |
| Chào không phù hợp phương pháp đánh giá của HSMT (đạt/không đạt, chấm điểm, giá thấp nhất, giá đánh giá), hoặc bỏ sót yếu tố quy về giá đánh giá | Cao | Nhận diện phương pháp đánh giá từ HSMT ở Luồng 1; tính tổng hợp tiêu chí và giá đánh giá bằng code theo công thức trong HSMT (mục 3.4.3) |
| Căn cứ pháp lý chuyên ngành thiết bị y tế chưa đối chiếu nguyên văn | Cao | Chưa dùng trong văn bản chính thức; bổ sung nhánh chuyên ngành có trạng thái hiệu lực vào `phap_luat` (mục 3.4.4) |
| Đóng gói `sidecar-doc` (Docling, OCR, LightRAG kéo theo nhiều phụ thuộc nặng) làm app khó cài và cập nhật | Trung bình | Làm lõi dạng skill + MCP trước; chỉ đóng gói vào app sau khi lõi ổn định; ghim phiên bản phụ thuộc |
| Dùng gói Claude Pro/Max qua MCP cho quy trình thường xuyên: điều khoản và giới hạn sử dụng chưa kiểm tra | Trung bình | Kiểm tra điều khoản trước khi dựa vào; giữ chế độ API Key làm phương án dự phòng |
| Dữ liệu mật gửi lên API LLM dù lưu trữ cục bộ | Trung bình | Quy định loại dữ liệu được gửi; ẩn thông tin nhạy cảm; ghi log |
| Trích dẫn từ tvpl lấy trên web thay vì từ law-wiki (sai hiệu lực) | Trung bình | Bảng SOT lấy từ law-wiki trước, chỉ tra ngoài phần chưa phủ (mục 5.6) |
| Vi phạm quy định bảo vệ dữ liệu cá nhân khi gửi hồ sơ nhân sự lên API ở nước ngoài (Luật 91/2025/QH15) | Cao | Sự đồng ý của nhân sự; hồ sơ đánh giá tác động chuyển dữ liệu ra nước ngoài; mặc định ẩn danh; tra nghị định hướng dẫn hiện hành |
| Chế độ C (tổ chuyên gia) làm lộ thông tin đánh giá, hoặc một cài đặt phục vụ cả nhà thầu lẫn tổ chuyên gia | Cao | Chế độ C chỉ chạy cục bộ, dữ liệu tách hẳn khỏi cài đặt phía nhà thầu; không gửi HSDT của nhà thầu khác lên API |
| `/msc` hỏng khi cổng Mua sắm công đổi giao diện, API nội bộ, cơ chế đăng nhập hoặc giới hạn truy cập; phiên đăng nhập hết hạn | Trung bình | Ghim commit, test hằng tuần trên vài mã gói mẫu (`msc status` trước mỗi lượt); kiểm tra điều khoản sử dụng của cổng; Luồng 0 luôn có đường nhập tay |
| Token phiên MSC bị lộ qua `msc_token_service` (không xác thực, hướng dẫn chạy `0.0.0.0`) | Trung bình | Chỉ chạy `127.0.0.1` hoặc thêm khóa; không ghi token vào log (mục 3.0) |
| Dùng VNeGP Client Agent sai cách (giả `Origin` gọi API cục bộ, gọi endpoint ký số, giải mã phần mềm) | Cao | Chỉ tải qua phiên trình duyệt/Playwright hoặc đọc thư mục tải; cấm gọi API agent trong `CLAUDE.md`; không tự upload, không tự ký (mục 3.0.1) |
| Nộp nhầm phiên bản HSDT hoặc ký nhầm file | Cao | `msc_hsdt_prepare` kiểm mã băm từng file khớp phiên bản cấu hình đã khóa; người dùng tự upload và ký |
| Agent nghe `[::]:1234` chỉ lọc `Origin`: máy khác trong LAN hoặc tiến trình cục bộ gọi được chức năng ký khi token đang cắm | Trung bình | Chặn cổng 1234 chiều vào bằng Windows Firewall; rút token khi không ký; kiểm thử lại từ máy khác (mục 3.0.1) |
| Hệ thống mạng đấu thầu quốc gia đổi mẫu webform/định dạng E-HSDT | Trung bình | Tách lớp ánh xạ webform (mục 3.5) khỏi lõi; kiểm lại sau mỗi đợt cập nhật hệ thống |
| LightRAG gộp nhầm thực thể cùng tên (Điều cùng số của các văn bản khác nhau, bản cũ và bản sửa) | Cao | Tên thực thể đủ định danh, nạp đồ thị luật tùy chỉnh, chỉ nạp bản `active` (mục 5.4) |

---

## 11. Lộ trình triển khai

**Nguyên tắc thứ tự (đã chốt 28/11/2026): lõi là skill + MCP trước; xong lõi mới làm ứng dụng desktop.**

> Từ v2.10: hạng mục, tuần và cổng đo chi tiết nằm ở plan `Ke-hoach-trien-khai-AI-dau-thau-v1.5.md` (tên file đổi theo phiên bản; trước v1.4 là `-v1.1.md`) (giai đoạn 1 tách 1a/1b, cổng đo theo giai đoạn). Phần dưới chỉ là tóm tắt; khi lệch nhau, theo plan.

**Giai đoạn 0: Khung lõi và ghép nguồn sẵn có (khoảng 2-3 tuần)**
- Dựng khung repo `bid-assistant` (mục 12.1) và MCP server ban đầu.
- Ghép `/msc` (submodule, ghim commit) thành nhóm `msc_*`; kiểm tra Luồng 0 trên vài gói thật (mở gói từ mã IB/PL, tìm giá tham chiếu).
- Ghép law-wiki-bidding-v2 thành nhóm `law_*`; nối quy trình tvpl với law-wiki (SOT lấy từ law-wiki).
- Tra **nguyên văn** NĐ 98/2021 và các văn bản sửa đổi, TT 14/2023/TT-BYT (bước 8, mục 14) trước khi viết luật số lưu hành.
- Tiêu chí: gọi được các công cụ này từ Claude Code, trả đúng kết quả và đúng trích dẫn.

**Giai đoạn 1 (khoảng 1-2 tháng): Phân tích HSMT, có lát cắt thiết bị y tế**
- Parser + LLM đọc toàn văn → checklist + báo cáo.
- Ghép law-wiki-bidding-v2 vào `phap_luat` (đã tách theo Điều, mục 5.6); không viết lại script tách Điều.
- **Lát cắt thiết bị y tế** (vì lĩnh vực đã chốt): trích bảng cấu hình và thông số yêu cầu từ HSMT thiết bị y tế, gắn cờ pháp lý (nhãn hiệu cụ thể, giấy phép bán hàng, thiếu nội hàm "tương đương"), sinh bảng đáp ứng nháp (chưa có cấu hình chào).
- **Kho năng lực tối thiểu** (pháp nhân, doanh thu 3 năm, hợp đồng tương tự, chứng chỉ, bảo lãnh) để chạy lọc sơ bộ (mục 16.4); phần đầy đủ vẫn ở giai đoạn 3.
- Kiểm tra độ phủ tất định cho Luồng 1 (mục 3.1).
- Tiêu chí hoàn thành: chạy thử trên 5-10 HSMT thật (ưu tiên HSMT thiết bị y tế), so với checklist và bảng thông số làm tay; recall yêu cầu bắt buộc ≥ 99% và mọi trường hợp sót đều được phân tích nguyên nhân; đo tỉ lệ dòng thông số trích sai và thời gian lập bảng đáp ứng so với làm tay.

**Giai đoạn 2: Rà soát HSDT (ước lượng 1-2 tháng)**
- Người soạn HSDT, AI đối chiếu và báo lỗi.
- Bổ sung kiểm tra nhất quán và chấm thử.
- Với gói thiết bị y tế: thử mô-đun 3.4 trên 1-2 gói thật: số hóa 10-20 cấu hình phổ biến vào thư viện (mục 3.4.1.7), lập cấu hình chào (chế độ B), lập bảng đáp ứng đầy đủ, kiểm tra phân loại và số lưu hành, ghi lại bẫy gặp phải để đưa vào danh mục bẫy.
- Chế độ A (lập cấu hình yêu cầu, kiểm tra cạnh tranh) và chế độ C (đánh giá) để sau khi chế độ B đạt tiêu chí (đề xuất ở câu hỏi 1, mục 13); chế độ C chỉ thử trên dữ liệu đã ẩn danh và chạy cục bộ.

**Giai đoạn 3: Lập HSDT (ước lượng 1-2 tháng)**
- Chuẩn hóa kho năng lực có cấu trúc và bộ luật (mục 6), sau đó đồng bộ phần mô tả sang `nang_luc_nha_thau`.
- Ánh xạ yêu cầu → bằng chứng, soạn bản thảo, báo cáo khoảng trống.

**Giai đoạn 4: Vòng học (PDCA) (chạy liên tục từ khi có gói thật đầu tiên)**
- Vận hành nhật ký đánh giá và các chỉ số (mục 7).
- Nạp kết quả trúng/trượt vào `hsmt_hsdt_cu`, rút kinh nghiệm cho gói sau.

**Giai đoạn 5: Ứng dụng desktop `eliteDesk` (chỉ bắt đầu khi lõi đạt tiêu chí ở các giai đoạn 0 đến 3)**
- Ứng dụng Tauri mỏng gọi lõi qua MCP/IPC (mục 9.2): duyệt bảng đáp ứng, khóa cấu hình, quản lý hồ sơ năng lực, hàng đợi gói thầu.
- Tiêu chí bắt đầu: tỉ lệ sót yêu cầu bắt buộc gần bằng 0 và tỉ lệ dòng thông số trích sai ở mức chấp nhận được trên 5-10 HSMT thật; có người dùng thật cần thao tác trên giao diện.

**Xuyên suốt: đóng gói skill + artifact** (mục 12). Có thể bắt đầu từ giai đoạn 0 với một skill `hsmt-analyze` và artifact checklist, rồi mở rộng dần.

---

## 12. Đóng gói thành Claude skill, kèm artifact trực quan

Hệ thống có thể đóng gói thành một **skill của Claude** (thư mục chứa `SKILL.md` cùng script và tài liệu tham chiếu), và dùng **artifact** để hiển thị kết quả trực quan.

### 12.1. Cấu trúc repo/skill đề xuất

```
bid-assistant/                      # repo cũng là thư mục skill
├── SKILL.md                        # mô tả khi nào dùng, quy trình tổng, quy tắc bắt buộc
├── references/
│   ├── hsmt_schema.json            # schema JSON kết quả phân tích HSMT
│   ├── checklist_template.md       # khung checklist theo nhóm yêu cầu
│   ├── tieu_chi_cham_thu.md        # cách chấm thử, thang điểm
│   ├── thuat_ngu.md                # ánh xạ thuật ngữ cũ–mới (bên mời thầu → chủ đầu tư...)
│   ├── bay_thuong_gap.md           # danh mục bẫy trong HSMT
│   └── thiet_bi_y_te/              # mô-đun 3.4
│       ├── cau_hinh_schema.json    # schema dòng cấu hình (mục 3.4.1.5)
│       ├── phu_kien_bat_buoc.yaml  # luật phụ thuộc thành phần
│       ├── mau_bang_dap_ung.xlsx   # mẫu bảng đáp ứng (mục 3.4.3)
│       └── bay_tbyt.md             # danh mục bẫy thiết bị y tế (mục 3.4.5)
├── scripts/
│   ├── parse_hsmt.py               # Docling/OCR → văn bản theo chương/mục
│   ├── rules_engine.py             # bộ luật cứng kiểm tra năng lực
│   ├── lightrag_client.py          # gọi LightRAG (phap_luat, nang_luc, hsmt_cu)
│   ├── check_consistency.py        # kiểm tra nhất quán nội bộ HSDT
│   ├── export_docx_xlsx.py         # xuất DOCX/XLSX
│   ├── build_config.py             # dựng, khóa phiên bản, so khác biệt cấu hình (mục 3.4.1)
│   ├── compare_config.py           # so sánh thông số bằng bộ luật cứng (mục 3.4.2)
│   └── check_registration.py       # kiểm tra phân loại, số lưu hành (mục 3.4.4)
├── mcp/                            # MCP server bọc các script: msc_*, law_*, hsmt_*, cap_*, med_*, rules_*, export_* (mục 9.1)
├── vendor/                         # submodule ghim commit: skill msc, law-wiki-bidding-v2
├── rules/                          # bộ luật (YAML, có phiên bản)
├── data/                           # hồ sơ năng lực và thư viện cấu hình (có cấu trúc), KHÔNG đưa lên nơi chia sẻ
└── eval/                           # golden set, nhật ký PDCA
```

Nguyên tắc: `SKILL.md` giữ ngắn (khi nào dùng, các bước, quy tắc cứng); chi tiết nằm ở `references/`, việc tất định nằm ở `scripts/`.

Có thể chia thành vài skill nhỏ nếu muốn gọi riêng: `hsmt-analyze`, `hsdt-draft`, `hsdt-review`, `bid-pdca`, và `tbyt-config` (mô-đun thiết bị y tế, ba chế độ A/B/C). Các skill sẵn có được dùng lại, không viết lại: `msc` (dữ liệu Mua sắm công), `tra-cuu-luat-dau-thau` (tra Điều), `tu-van-phap-luat` (lập luận pháp lý).

### 12.2. Artifact cho trực quan

| Artifact | Nội dung | Dùng ở |
|---|---|---|
| **Bảng điều khiển gói thầu** | Thông tin gói, mốc thời gian lùi từ ngày đóng thầu, tiến độ từng bước | Luồng 1-3, PDCA vòng 1 |
| **Checklist yêu cầu** | Bảng lọc/sắp xếp: yêu cầu bắt buộc, trạng thái Đạt/Thiếu/Cần làm rõ, bằng chứng, trích dẫn nguồn | Luồng 1, 3 |
| **Ma trận yêu cầu → bằng chứng** | Mỗi yêu cầu HSMT nối với hợp đồng, nhân sự, thiết bị, chứng chỉ; làm nổi bật khoảng trống | Luồng 2 |
| **Bảng cấu hình thiết bị** | Cây cấu hình theo vai trò dòng, so khác biệt giữa các phiên bản và với cấu hình chuẩn hãng, cờ thành phần thiếu; lọc theo giai đoạn | Mô-đun 3.4.1 |
| **Bảng đáp ứng thiết bị y tế** | Bảng ở mục 3.4.3: yêu cầu, giá trị chào, bằng chứng, kết quả Đáp ứng/Không đáp ứng/Chấp nhận được/Không áp dụng/Cần làm rõ, cờ | Mô-đun 3.4.3 |
| **Cờ cạnh tranh và pháp lý (HSMT)** | Danh sách dòng bị gắn cờ: nhãn hiệu cụ thể, giấy phép bán hàng, thiếu nội hàm tương đương, thông số định hướng một model; kèm căn cứ | Mô-đun 3.4.1.4 |
| **Điểm chấm thử** | Điểm theo từng tiêu chí, so với điểm tối đa, chỗ có thể cải thiện | Luồng 3 |
| **Sức khỏe dữ liệu năng lực** | Mục sắp hết hạn, thiếu bằng chứng, chưa xác nhận | Kho năng lực |
| **Bảng chỉ số PDCA** | Xu hướng theo gói: tỉ lệ sót, tỉ lệ AI bị sửa, thời gian, độ lệch điểm | PDCA vòng 2 |
| **Báo cáo phân tích HSMT** | Tài liệu dạng doc để người duyệt đọc, bình luận, xuất Word/PDF | Luồng 1 |

Phân loại theo loại đầu ra: báo cáo và biểu mẫu là tài liệu (xuất DOCX/PDF), bảng số liệu là bảng tính, các màn hình theo dõi là dashboard/trang HTML.

### 12.3. Giới hạn cần tính trước

1. **Artifact chỉ là lớp hiển thị.** Dữ liệu đi qua Claude: skill chạy script, lấy kết quả, rồi dựng artifact. Artifact không tự gọi LightRAG hay DB nội bộ của bạn.
2. **Môi trường chạy quyết định khả năng nối LightRAG.**
   - **Claude Code chạy trên máy/mạng nội bộ:** skill gọi trực tiếp LightRAG (localhost/LAN) và DB. Đây là cách phù hợp nhất với stack hiện tại.
   - **Môi trường đám mây của Claude:** mạng bị giới hạn theo danh sách cho phép, nên thường không với tới LightRAG tự lưu trữ. Cần mở endpoint có xác thực hoặc chuyển dữ liệu qua file.
3. **Dữ liệu nhạy cảm.** Hồ sơ năng lực và HSDT là dữ liệu mật của nhà thầu. Artifact mặc định riêng tư nhưng chỉ cần một lần chia sẻ là ra ngoài; quy định rõ: không chia sẻ artifact chứa dữ liệu thật, hoặc ẩn/thay dữ liệu nhạy cảm khi demo.
4. **Giữ script tất định ngoài LLM.** Bộ luật, kiểm tra nhất quán, xuất DOCX/XLSX chạy bằng script để kết quả lặp lại được; Claude đọc, giải thích và điều phối.
5. **Cập nhật skill như phần mềm:** quản lý phiên bản `rules/`, `references/`, và chạy golden set mỗi khi sửa (gắn với PDCA vòng 2).

### 12.4. Tái sử dụng sẵn có

- Repo `law-wiki-bidding-v2` và skill `tra-cuu-luat-dau-thau` làm nguồn pháp luật (mục 5.6); không cần dựng lại kho luật.
- Hermes Agent đảm nhiệm thông báo, lịch nhắc hết hạn và kích hoạt chạy định kỳ; skill đảm nhiệm phần suy luận và sinh đầu ra.
- Skill `/msc` (repo `phongsun01/msc`, bản cài trong `hermes-agent`) làm đầu vào Luồng 0, giá tham chiếu và kết quả cho PDCA (mục 3.0).
- Skill tvpl (`hermes-agent/docs-project/tvpl`) làm quy trình lập luận pháp lý, ghép với law-wiki (mục 5.6).
- `hermes-zalo-plugin` chỉ là cầu nối Zalo ↔ Hermes dùng để báo mã gói và hạn nộp; không gửi nội dung HSDT hay hồ sơ năng lực qua kênh này (zca-js là API Zalo không chính thức, có thể bị giới hạn hoặc khóa tài khoản).

### 12.5. Vai trò của skill, artifact và ứng dụng desktop

| Lớp | Vai trò | Khi nào dùng |
|---|---|---|
| Skill + MCP | **Lõi**: mọi chức năng và dữ liệu | Từ giai đoạn 0 |
| Artifact | Hiển thị và demo, dùng dữ liệu giả hoặc đã ẩn danh | Báo cáo, trình bày |
| Ứng dụng `eliteDesk` | Thao tác duyệt, sửa, khóa cấu hình, ký duyệt trên dữ liệu thật, cục bộ | Giai đoạn 5, sau khi lõi xong |

Ba lớp dùng chung một lõi và một schema, nên không có hai bản logic.

---

## 13. Câu hỏi mở cần chốt

1. Đối tượng dùng: nhà thầu dự thầu, chủ đầu tư/tư vấn, hay tổ chuyên gia/thẩm định? (Quyết định làm trước chế độ A, B hay C của mô-đun thiết bị y tế ở mục 3.4; ảnh hưởng đến Luồng 2 và 3.) **Đã chốt (01/12/2026): làm chế độ B (nhà thầu) trước**, vì Luồng 0–3 đều viết cho nhà thầu và chế độ A cần thư viện datasheet lớn mới kiểm tra cạnh tranh có ý nghĩa.
2. Lĩnh vực ưu tiên: **đã chốt là thiết bị y tế** (người dùng chuyên làm về thiết bị y tế, 23/11/2026; xem mục 3.4). Câu còn lại: ngoài thiết bị y tế, có mở rộng sang hàng hóa, xây lắp, tư vấn không, hay chỉ tập trung thiết bị y tế trước?
3. Triển khai nội bộ hay dùng API đám mây? (Ảnh hưởng đến dữ liệu nhạy cảm và khả năng nối LightRAG từ skill.)
4. Định dạng đầu ra bắt buộc: theo mẫu HSDT nào?
5. **Đã trả lời (01/12/2026): bản scan, người dùng gửi sau; cần OCR + xác nhận khi nhập (plan 1.9).** Dữ liệu năng lực kê khai sẵn đang ở dạng nào (bảng tính, DB, hồ sơ giấy, hay trên hệ thống mạng đấu thầu quốc gia)? Có cần đồng bộ hai chiều không?
6. Skill chạy ở đâu: Claude Code cục bộ, hay môi trường đám mây? Ai được xem artifact?
7. Chỉ số PDCA nào được chọn làm thước đo thành công, và kết quả thật của gói thầu lấy từ nguồn nào?
8. Mở rộng law-wiki thế nào: bổ sung mẫu HSMT/HSDT chuẩn theo loại gói thầu và luật chuyên ngành (ví dụ thiết bị y tế), hay giữ phạm vi hiện tại?
9. Xử lý 1.570 Q&A thế nào: chỉ giữ bài dẫn căn cứ còn hiệu lực, hay giữ toàn bộ nhưng gắn nhãn "căn cứ cũ"?
10. Bộ sưu tập cấu hình thiết bị hiện có đang ở định dạng nào (PDF, Word, Excel, ảnh scan), khoảng bao nhiêu cấu hình, nhóm thiết bị nào dùng nhiều nhất? (Quyết định thứ tự số hóa thư viện, mục 3.4.1.7.)
11. **Đã chốt (25/11/2026):** gói thiết bị y tế dùng đấu thầu rộng rãi một giai đoạn một túi hồ sơ, không dùng hai túi. Câu còn lại: các hình thức khác có gặp không (chào hàng cạnh tranh, chỉ định thầu, mua sắm tập trung) và phương pháp đánh giá hay gặp (giá thấp nhất hay giá đánh giá; kỹ thuật đạt/không đạt hay chấm điểm)? (Quyết định bộ quy tắc ở mục 3.4.1.4 và 3.4.3.)
12. Có gói dạng hóa chất/vật tư kèm thiết bị (thiết bị đặt kèm) không? (Cần đọc kỹ Điều 96 khoản 4 và hướng dẫn hiện hành, mục 3.4.4.)
13. Thông tin mặt bằng và hạ tầng của đơn vị sử dụng (điện, khí, nước, diện tích) lấy từ nguồn nào? (Phục vụ bước kiểm tra hạ tầng, mục 3.4.1.3.)
14. File HSMT lấy từ đâu: người dùng đưa vào, hay cần bổ sung chức năng tự tải từ MSC cho `/msc`? **Đề xuất v2.10:** MVP người dùng đưa vào; sau đó `msc_hsmt_download` qua phiên đăng nhập, sau khi khảo sát HAR cho biết file đi qua API cổng hay qua VNeGP Client Agent (mục 3.0.1). Còn mở: điều khoản sử dụng của cổng có cho phép tải tự động không; có cần ý kiến luật sư trước khi xét hỗ trợ upload không.
15. Dữ liệu giá từ MSC dùng đến mức nào: chỉ tham khảo, hay làm đầu vào kiểm tra giá bất thường và dự toán? Giữ lịch sử giá bao lâu?
16. Gọi LLM theo chế độ nào cho từng luồng: API Key (chạy ngầm) hay Claude Desktop/Claude Code qua MCP (đọc sâu, soạn)? Dữ liệu loại nào được phép gửi lên API?
17. Dữ liệu năng lực đã khai trên cơ sở dữ liệu nhà thầu của Hệ thống mạng đấu thầu quốc gia có dùng làm nguồn đối chiếu không, và lấy ra bằng cách nào? (Mục 3.5, 6.)
18. Hàng chào thường là nhập khẩu hay sản xuất trong nước? (Quyết định mức ưu tiên của luật ưu đãi, mục 3.4.3 và 6.3.)

---

## 14. Bước tiếp theo đề xuất

Chỉ thực hiện sau khi bản ý tưởng được chốt:

1. Thiết kế **schema JSON** cho kết quả phân tích HSMT (yêu cầu, tiêu chí, rủi ro).
2. Thiết kế **schema bảng năng lực nhà thầu** và **bộ luật (rules pack)** mẫu.
3. Viết **prompt** cho Luồng 1 và thử trên 2-3 HSMT thực tế; lập golden set đầu tiên.
4. Ghép **law-wiki-bidding-v2** (submodule), nạp `wiki/` vào LightRAG workspace `phap_luat` ở chế độ tìm ứng viên, viết bước "yêu cầu HSMT → Điều ứng viên → mở file wiki kiểm tra `status`" và thử trên vài yêu cầu thật.
5. Khung `SKILL.md` và 2-3 artifact mẫu (checklist, ma trận yêu cầu → bằng chứng, bảng chỉ số PDCA) bằng dữ liệu giả.
6. Chốt **schema dòng cấu hình** và **schema thông số** (mục 3.4.1.5 và 3.4.1.6), viết mẫu bảng cấu hình và bảng đáp ứng (mục 3.4.1, 3.4.3), thử trích trên 1-2 HSMT thiết bị y tế thật.
7. Số hóa **10-20 cấu hình phổ biến** vào thư viện (mục 3.4.1.7) và viết luật phụ thuộc (`phu_kien_bat_buoc.yaml`) cho các nhóm thiết bị đó, do chuyên gia xác nhận.
8. Tra **nguyên văn** NĐ 98/2021/NĐ-CP và các văn bản sửa đổi (NĐ 07/2023, NĐ 04/2025), TT 05/2022, TT 59/2025, TT 57/2025 trên Thư viện Pháp luật để bổ sung nhánh chuyên ngành vào `phap_luat`; theo dõi dự thảo thông tư của Bộ Y tế năm 2026.
9. Viết bộ **luật cờ pháp lý** cho HSMT (nhãn hiệu cụ thể, giấy phép bán hàng, nội hàm tương đương, cạnh tranh) và bộ HSMT mẫu để kiểm thử.
10. Dựng khung repo `bid-assistant` và MCP server; ghép `/msc` (submodule, ghim commit) thành nhóm `msc_*`, thử Luồng 0 trên vài gói thật (mở gói, tìm giá tham chiếu).
11. Nối quy trình tvpl với law-wiki: bảng SOT lấy trích dẫn từ law-wiki; thử trên 2-3 tình huống (yêu cầu bất thường, chuyển tiếp hiệu lực).
12. Thiết kế nạp kết quả từ MSC (biên bản mở thầu, kết quả lựa chọn nhà thầu) vào `hsmt_hsdt_cu` và nhật ký PDCA.
14. Thêm vào schema trích xuất HSMT các trường `source_span`, `quote`, `trang_thai_bang_chung`; viết bước kiểm `quote` bằng code và thử trên 2-3 HSMT thật (mục 16.1, 16.2).
15. Viết bước lọc sơ bộ nên dự thầu hay không (mục 16.4) và hai luật mới ở mục 6.3; thử trên vài gói lấy từ `/msc`.
16. Thiết kế bảng nhật ký đối chiếu theo tiêu chí (mục 16.5) cùng cơ chế đánh dấu kiểm lại khi bằng chứng đổi (mục 16.3).
17. Viết bước kiểm tra độ phủ cho Luồng 1 (mục 3.1) và đo trên golden set.
18. Viết luật bảo đảm dự thầu, hiệu lực E-HSDT và ưu đãi (mục 6.3).
19. Lập bảng ánh xạ webform E-HSMT/E-HSDT cho gói thiết bị y tế (mục 3.5).
20. Chỉ khi lõi đạt tiêu chí: lập kế hoạch ứng dụng `eliteDesk` (mục 9.2, giai đoạn 5).

**Nhóm MVP (làm trước):** 1, 3, 6, 8, 9, 14, 17. Các bước còn lại sau khi MVP đạt tiêu chí giai đoạn 1.

---

## 15. Tham khảo nghiên cứu (arXiv) và dự án GitHub

Chỉ nêu những bài đã đọc nội dung. Không bài nào đánh giá trên hồ sơ thầu tiếng Việt, nên chỉ dùng làm gợi ý thiết kế; số liệu của chúng không thay cho golden set của dự án (mục 7).

| Bài | Nội dung | Đáng lưu ý | Hạn chế | Áp dụng ở |
|---|---|---|---|---|
| **2410.09077** | Khung LLM sinh tài liệu thầu bán cấu trúc từ mẫu Word có thẻ; GraphRAG (Neo4j/Cypher) chỉ làm kho gợi ý danh mục mua sắm; truy xuất mẫu chính là hybrid dense + sparse + re-rank; khoảng 1.406 tài liệu thầu y tế | Điền mẫu theo thẻ thay vì để LLM viết tự do | Đánh giá nhỏ; bảng và văn bản không nhất quán; không so sánh GraphRAG với LightRAG | Luồng 2: điền biểu mẫu |
| **2410.05779 (LightRAG)** | Đồ thị + vector, truy xuất hai tầng, cập nhật tăng dần | Truy xuất rẻ (dưới 100 token, một lần gọi); gộp tài liệu mới không dựng lại | Thắng GraphRAG sát nút ở nhiều tiêu chí; giám khảo là chính mô hình sinh; bộ dữ liệu không phải tiếng Việt | Mục 5, 5.7 |
| **2506.02404 (GraphRAG-Bench)** | 9 phương pháp đồ thị trên 1.018 câu hỏi từ 20 giáo trình tin học | Đồ thị cải thiện suy luận; chi phí dựng chỉ mục của LightRAG và GraphRAG cao nhất nhóm | Lĩnh vực tin học, không phải pháp lý; một số phương pháp đồ thị kém hơn mốc không dùng RAG | Mục 5.7 |
| **2506.05690 (When to Use Graphs in RAG)** | 11 khung GraphRAG, hai bộ dữ liệu (hướng dẫn y khoa, tiểu thuyết) | Tra cứu đơn giản: RAG thường đã đủ; đồ thị có lợi ở suy luận phức tạp, tổng hợp; prompt của LightRAG khoảng 10⁴ token | Chủ yếu GPT-4o-mini; số token của MS-GraphRAG không nhất quán giữa bảng và văn bản | Mục 5.7 |
| **2608.22081 (W-RAG)** | Truy xuất có trọng số, chia ngân sách token theo từng kho, mỗi đoạn giữ nhãn nguồn | Nguồn lớn không lấn át nguồn nhỏ khi truy xuất nhiều kho | 100 tài liệu tự viết, dữ liệu tổng hợp, **không phải hồ sơ thầu**; số "tiết kiệm giờ" là phản hồi người dùng nội bộ; bảng có ô lỗi | Mục 5.7: chia ngữ cảnh theo kho |
| **2412.08593** | Graph-RAG và prompt (CoT, ToT) để kiểm tra yêu cầu có tuân thủ quy định | Lớp không tuân thủ: F1 86,3 và 87,9 với Graph-RAG + GPT-4o, so với 69,1 và 75,6 của RAG thường | Hai bộ dữ liệu, lỗi chèn thủ công; chi phí cao; đồ thị tĩnh khó cập nhật; cần người rà soát | Đối chiếu tuân thủ theo đồ thị (law-wiki) |
| **2510.26309 (GraphCompliance)** | Đồ thị chính sách và đồ thị ngữ cảnh, "cổng tuân thủ" căn chỉnh hai đồ thị trước khi LLM đánh giá | Duyệt theo tham chiếu chéo để tìm ngoại lệ: tắt đi thì giảm 9,6 điểm micro-F1 | Chỉ GDPR, 300 tình huống bán tổng hợp, không công bố được; micro-F1 chỉ 51,7 đến 57,1 (hơn mốc 4 đến 7 điểm); khuyến nghị LLM chỉ gắn cờ | Mục 16.6: duyệt `related_articles` tìm ngoại lệ |

**Dự án GitHub đã đọc README và cấu trúc** (chưa chạy, chưa đọc kỹ mã; mọi dự án đều là demo hoặc giai đoạn đầu, không có đánh giá trên hồ sơ thầu tiếng Việt):

| Dự án | Giấy phép | Điểm học được | Lưu ý |
|---|---|---|---|
| `HunterLzap/rag-tender` | MIT | Bằng chứng gắn nguồn; mô hình trả `block_id + quote` và code kiểm lại; số, ngày do chương trình kiểm; thiếu bằng chứng thì `needs_review`; đổi bằng chứng thì kết luận cũ bị đánh dấu kiểm lại; dùng SQLite FTS5 + embedding, không đồ thị; chú thích ô trống trên ảnh trang gốc | Tiếng Trung; repo ghi độ chính xác thực tế chưa nghiệm thu |
| `GiorgosPanagopoulos/bidpilot` | MIT | Agent ReAct đọc PDF, trích checklist, đối chiếu năng lực bằng logic thuần, soạn từng mục có trích dẫn; mọi nháp `needs_review`, không có đường tự nộp | Dữ liệu TED (châu Âu) và Hy Lạp |
| `aminrj/procurement-ai` | không thấy file LICENSE | Ba bước lọc, chấm, sinh văn bản, dừng sớm; có module đánh giá | Chỉ lấy ý tưởng |
| `Biku4321/tendersense-ai` | không thấy file LICENSE | Log kiểm toán chỉ ghi thêm, ký SHA-256; OCR tin cậy thấp thì chuyển người xem | Bối cảnh Ấn Độ; chỉ lấy ý tưởng |
| `aniilhr/TenderIQ` | không thấy file LICENSE | AI trích xuất, bộ luật có phiên bản quyết định điều kiện đủ (nguồn của mô hình ở mục 6) | Khác repo cùng tên `Astik97/TenderIQ` (Flask, so sánh điều khoản giữa các hồ sơ thầu) |
| `aadrikasingh/AI-Powered-RFP-Analyzer` | có LICENSE | Chia vai agent kiểm tuân thủ và kiểm nhất quán | Triển khai trên Azure bằng Semantic Kernel, ít hợp hướng chạy cục bộ |
| `William-GuoWei/ProposalLLM` (đã đọc README và prompt, 30/11/2026) | Apache-2.0 | Tách sổ tay sản phẩm thành đoạn theo tính năng, ánh xạ vào bảng yêu cầu, chép nguyên đoạn (giữ ảnh, bảng) vào thuyết minh theo style Heading 1–3; sinh bảng sai lệch | Khoảng 750 dòng Python, tiếng Trung, commit cuối 11/2024. Prompt luôn trả "hoàn toàn đáp ứng" và để LLM tự viết tính năng khi thiếu tài liệu: **không dùng phần này** (trái mục 6.1 và 16.3) |
| `vinades/mcp-dauthau` | GPL-2.0 | MCP tra cứu dữ liệu đấu thầu qua dịch vụ DauThau | Cần tài khoản, API key/secret và khóa cổng do DauThau cấp; chưa biết giá và điều khoản; ưu tiên thấp vì đã có `/msc`; chỉ gọi qua MCP, không nhúng mã |

**Đã xem và không dùng (30/11/2026):** DeepRFP (trang quảng cáo sản phẩm thương mại deeprfp.com, không có mã nguồn); "DocmentAI" (tổ chức GitHub `document-ai` chỉ có README kế hoạch, không có mã); Paperless-ngx, Mayan EDMS, Docspell (quản lý tài liệu, chưa cần vì phiên bản và nhật ký đã có trong SQLite/git; xét lại khi nhiều người cùng soạn hồ sơ). Unstructured và Apache Tika là phương án dự phòng nếu Docling lỗi định dạng.

**Chưa kiểm chứng được:** bài **arXiv 2610.01345 (ARCCS)** do người dùng đưa (yêu cầu nguyên tử, điểm tin cậy): không tìm thấy bài và không mở được trang. Ý tưởng được xét độc lập ở mục 16.2; không dùng bài làm căn cứ.

**Chưa đọc nội dung (chỉ thấy tiêu đề khi tìm kiếm):** bài của KIT (Đức) về phân tích tender phía nhà thầu và bài CEUR (Colombia, SECOP II) về sàng lọc gói thầu. Không dùng làm căn cứ cho đến khi đọc.

**Điểm chung củng cố thiết kế:** có người duyệt cuối; mọi kết quả kèm nguồn; đạt/không đạt do bộ luật cứng hoặc truy vết, không để LLM quyết; HSMT đọc toàn văn, không dựa truy xuất chunk (nguyên tắc 1, mục 2).

**Nguồn:** arxiv.org/abs/2410.09077, 2410.05779, 2506.02404, 2506.05690, 2608.22081, 2412.08593, 2510.26309; các repo GitHub ở bảng trên.

---

## 16. Bổ sung thiết kế từ tham khảo (v2.8)

Chọn lọc từ các nguồn ở mục 15; chỉ lấy ý tưởng, không sao chép mã. Mọi mục dưới đây cần kiểm chứng trên golden set trước khi tin vào hiệu quả.

### 16.1. Bằng chứng gắn nguồn, `quote` kiểm lại bằng code

- Mỗi yêu cầu, sự kiện, giá trị trích ra phải có `source_span` (file, phiên bản, trang, mục, tọa độ nếu có) và `quote` (đoạn nguyên văn).
- LLM trả `block_id + quote`; **code kiểm `quote` có thật trong khối văn bản đó**. Không khớp thì loại, hoặc đánh dấu `needs_review`.
- Trước khi so: chuẩn hóa Unicode NFC (PDF tiếng Việt hay lẫn dựng sẵn/tổ hợp), gộp khoảng trắng, bỏ gạch nối cuối dòng. Cho phép khớp mờ có ngưỡng (ví dụ ≥ 0,95) và lưu offset ký tự; dưới ngưỡng thì `needs_review`.
- Trích theo từng trang hoặc cụm nhỏ (ví dụ vài khối mỗi lượt) và lưu kết quả theo từng trang, để lỗi một trang không làm mất cả lượt.
- Bản trích HSMT lưu theo phiên bản tài liệu (có addendum), tránh trích lại khi không đổi.

### 16.2. Yêu cầu nguyên tử và trạng thái bằng chứng

- Mỗi tiêu chí HSMT là **một dòng** trong bảng yêu cầu và bảng đáp ứng; không gộp nhiều yêu cầu vào một dòng.
- Mỗi dòng có **trạng thái bằng chứng** do code xác định: `du`, `thieu`, `ocr_thap`, `mo_ho`, `can_xem`. Đây là khóa sắp xếp ưu tiên người duyệt.
- Điểm tin cậy do LLM tự chấm (`do_tin_cay`, nếu có) chỉ là tham khảo: chưa hiệu chỉnh trên golden set thì không dùng làm căn cứ lọc.

### 16.3. `needs_review` là mặc định

- Yêu cầu bắt buộc thiếu bằng chứng thì chuyển `needs_review`, **không tự cho qua**.
- Không có đường tự nộp: mọi bản nháp đánh dấu bản nháp cho đến khi người duyệt xác nhận (như nguyên tắc ở mục 2).
- **Đổi bằng chứng thì kết luận cũ bị đánh dấu kiểm lại** (cập nhật hồ sơ năng lực, thay file, addendum mới); chạy lại bộ luật cứng, không cần trích lại bằng LLM nếu văn bản không đổi.
- Số, ngày, đơn vị, số lượng do chương trình kiểm; LLM chỉ kiểm chủ thể và phạm vi (ý từ rag-tender).

### 16.4. Lọc sơ bộ nên dự thầu hay không (Luồng 0)

- Bước chạy sớm, dừng sớm, chạy bằng bộ luật cứng trên các điều kiện đọc nhanh từ HSMT: điều kiện loại bỏ, năng lực kinh nghiệm bắt buộc, chứng chỉ, nhãn hiệu cụ thể, thời hạn.
- Đầu ra: danh sách điều kiện không đáp ứng hoặc chưa đủ dữ liệu, **không kết luận bỏ thầu**; người quyết định.
- Chỉ sau bước này mới đọc sâu và soạn (Luồng 1 đến 3).

### 16.5. Nhật ký đối chiếu theo từng tiêu chí

- Lưu vào SQLite, mỗi tiêu chí một bản ghi: yêu cầu gốc ↔ `source_span` ↔ bằng chứng ↔ luật áp dụng ↔ kết quả do code tính ↔ giải thích của LLM ↔ người duyệt và quyết định.
- Chỉ ghi thêm, không sửa bản ghi cũ; bản sửa là bản ghi mới. Có thể thêm mã băm nối chuỗi để phát hiện sửa; chỉ cần nếu có yêu cầu kiểm toán.
- Dùng cho rà soát HSDT (Luồng 3), chế độ C của mô-đun thiết bị y tế và vòng học PDCA (mục 7).

### 16.6. Duyệt tham chiếu chéo để tìm ngoại lệ

- Với mỗi Điều dẫn ra làm căn cứ cho một cờ pháp lý hoặc một kết luận "không đạt", **duyệt các Điều liên quan** (`related_articles` trong law-wiki) để tìm ngoại lệ hoặc điều khoản chuyển tiếp trước khi báo cờ.
- Chỉ là bản nhẹ của "căn chỉnh chính sách–ngữ cảnh": không dựng đồ thị ngữ cảnh riêng; cấu hình thiết bị đã có bảng thông số và bộ luật cứng.
- Kết quả vẫn là cờ cho người duyệt, kèm trích dẫn tọa độ (mục 5.6).

### 16.7. Ghi chú cho ứng dụng `eliteDesk` (giai đoạn 5)

- Biểu mẫu HSDT: nhận diện ô trống, ô gộp, ô tích, chỗ ký đóng dấu trên ảnh trang gốc; hiện giá trị gợi ý trên ảnh kèm nguồn; người dùng chấp nhận, sửa hoặc từ chối; ký đóng dấu luôn do người làm (ý từ rag-tender).
- Công việc nền có lưu trạng thái và khôi phục khi tiến trình chết; xuất gói ZIP gồm báo cáo kiểm tra, danh sách nội dung điền và ảnh chú thích.
- Chế độ không gọi mô hình: người dùng vẫn thêm yêu cầu có nguyên văn, sửa chữ quét, đánh dấu vị trí điền, duyệt bằng chứng.

### 16.8. Không áp dụng (đã cân nhắc)

- **Điểm tin cậy của LLM làm căn cứ quyết định:** chưa hiệu chỉnh thì không dùng.
- **Đồ thị ngữ cảnh cho cấu hình thiết bị y tế:** thừa vì đã có bảng thông số và bộ luật cứng.
- **`mcp-dauthau` ở giai đoạn đầu:** ưu tiên thấp vì có `/msc`; xét lại nếu cần dữ liệu mà `/msc` không có.
- **Khung triển khai gắn nhà cung cấp đám mây** (ví dụ Azure): không hợp hướng chạy cục bộ.

---

## Phụ lục. Lịch sử phiên bản

> Ghi chú bản 2.9: (1) thêm mục 3.5 đấu thầu qua mạng (E-HSMT/E-HSDT); (2) thêm kiểm tra độ phủ tất định cho Luồng 1; (3) LightRAG: đặt tên thực thể pháp luật đủ định danh, cấu hình tiếng Việt, thêm chế độ `mix`/`naive` (mục 5.4, 5.5); (4) luật cứng mới: bảo đảm dự thầu, ưu đãi (ΔƯĐ), khắc phục được qua làm rõ (mục 6.3); (5) thiết bị y tế: TT 14/2023/TT-BYT, công khai giá, ngưỡng cạnh tranh 3 hãng (mục 3.4); (6) dữ liệu cá nhân theo Luật 91/2025/QH15, cách ly chế độ C (mục 2, 10); (7) lộ trình: kho năng lực tối thiểu và tra nguyên văn NĐ 98/2021 lên sớm, chốt làm chế độ B trước (đề xuất, chờ người dùng xác nhận); (8) sửa lỗi nhất quán ("Chấp nhận được" ở 6.2 và 12.2, đánh số 7.x, bước 14–16 lạc chỗ); (11) đối chiếu `/msc` với repo `phongsun01/msc` (mục 3.0, 9.1, 10); (10) thêm thư viện đoạn catalogue tái sử dụng (mục 3.2) và đánh giá các nguồn tham khảo từ Copilot (mục 15); (9) đối chiếu lại với law-wiki commit `9fff129` (cả bản gốc `raw/`): sửa căn cứ bỏ "bên mời thầu" thành Luật 90/2025, ghi các điều NĐ 214/2025 bị NĐ 349/2026 sửa, thêm căn cứ Điều 5–10, 30, 95, 98 NĐ 214/2025, và ghi rõ nghị định/thông tư trong law-wiki tách theo chương chứ không theo Điều (mục 5.6).
> Phiên bản: 2.8 (bổ sung thiết kế từ tham khảo đã kiểm chứng: mục 16; sửa mục 15) — kế thừa 2.7 (thêm mục 5.7 GraphRAG so với LightRAG và mục 15 tham khảo nghiên cứu) và 2.6 (lõi skill + MCP làm trước, app desktop Tauri làm sau; ghép skill `/msc` và tvpl; thêm tóm tắt chức năng và Luồng 0) và 2.5 (gói thiết bị y tế dùng đấu thầu rộng rãi một giai đoạn một túi hồ sơ; dùng thuật ngữ "chủ đầu tư"; bảng đáp ứng theo phương pháp đánh giá của NĐ 214/2025)
> Ghi chú bản 2.3 (23/11/2026): người dùng chuyên làm về thiết bị y tế, nên lĩnh vực ưu tiên đã chốt là thiết bị y tế (xem câu hỏi 2, mục 13). Mô-đun mới dùng được cho cả hai vai: chủ đầu tư lập cấu hình yêu cầu, nhà thầu lập cấu hình chào.
> Ghi chú bản 2.4 (23/11/2026): (1) mở rộng phần lập cấu hình (mục 3.4.1): ba chế độ A/B/C, mô hình cây cấu hình, quy trình lập, cấu trúc dữ liệu, thư viện cấu hình chuẩn, bộ kiểm tra; (2) đối chiếu căn cứ đấu thầu với nguyên văn trong law-wiki (Điều 16, 28, 31, 96 Luật; Điều 26, 79, 140 NĐ 214/2025; Điều 20 TT 79/2025), còn phần chuyên ngành thiết bị y tế vẫn **chưa đối chiếu nguyên văn** (mục 3.4.4); (3) sửa: đánh số mục 3, "Đáp ứng vượt" chuyển từ kết quả sang cờ, quy tắc "tương đương" theo khoản 9 Điều 26 NĐ 214/2025, lộ trình, cấu trúc skill, bảng rủi ro, câu hỏi mở.
> Ghi chú bản 2.5 (25/11/2026): (1) gói thiết bị y tế thực tế là đấu thầu rộng rãi một giai đoạn một túi hồ sơ: bỏ nội dung hai túi khỏi thiết kế (Điều 30 khoản 1 điểm a Luật cho chủ đầu tư được lựa chọn một túi hoặc hai túi nên đây là lựa chọn hợp lệ; hệ thống nhận diện phương thức từ HSMT); (2) thuật ngữ: dùng "chủ đầu tư" thay cho "bên mời thầu" (Điều 4 khoản 1 Luật hợp nhất: bên mời thầu chỉ còn dùng cho lựa chọn nhà đầu tư); (3) bảng đáp ứng sửa theo khoản 4 và khoản 7 Điều 26 NĐ 214/2025: thêm kết quả "Chấp nhận được", phân loại tiêu chí cơ bản/không cơ bản, điểm khi chấm điểm, và yếu tố ΔG khi dùng giá đánh giá.
> Ghi chú bản 2.6 (28/11/2026): (1) **thứ tự xây dựng đã chốt: lõi là skill + MCP trước; xong lõi mới làm ứng dụng desktop** (mục 9.1, 9.2, 11); (2) thêm mục 1.1 tóm tắt chức năng của toàn dự án; (3) thêm Luồng 0 tiếp nhận gói thầu từ skill `/msc` (mục 3.0), dùng thêm cho giá tham chiếu và dữ liệu kết quả cho PDCA; (4) ghép skill tvpl (quy trình lập luận pháp lý) với law-wiki và LightRAG (mục 5.6); (5) cập nhật cấu trúc repo, tái sử dụng, câu hỏi mở và bước tiếp theo.
> Ghi chú bản 2.7 (28/11/2026): thêm mục 5.7 (quyết định giữ LightRAG, lý do, phép thử trên dữ liệu thật) và mục 15 (tham khảo nghiên cứu: chỉ nêu điều đã đọc và hạn chế từng bài).
> Ghi chú bản 2.8 (28/11/2026): đã đọc và kiểm tra các nguồn GitHub/arXiv do người dùng đưa (README và cấu trúc repo, chưa chạy hay đọc kỹ mã). (1) thêm mục 16: bằng chứng gắn nguồn và `quote` kiểm lại bằng code, `needs_review` mặc định, bước lọc sơ bộ nên dự thầu, log kiểm toán theo tiêu chí, duyệt tham chiếu chéo tìm ngoại lệ; (2) thêm hai luật vào mục 6.3 và bước lọc sơ bộ vào Luồng 0; (3) mục 5.7: thêm phép thử FTS5 + embedding cho kho năng lực; (4) mục 15: thêm các nguồn đã kiểm chứng, đánh dấu ARCCS (2610.01345) chưa kiểm chứng được.
