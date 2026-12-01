# Quy Chuẩn Chia Nhỏ & Chuẩn Hóa E-HSMT Hàng Hóa 1GĐ1T (Hệ Thống e-GP)

> **Đối tượng sử dụng:** Nhà thầu lập E-HSDT (bộ phận Đấu thầu / Kỹ thuật / Tài chính – Pháp chế) và AI Agent đọc phân tích E-HSMT.  
> **Cơ sở pháp lý đối chiếu:** Luật Đấu thầu 22/2023/QH15 (hợp nhất Luật 57/2024, 90/2025), Nghị định 214/2025/NĐ-CP & Nghị định 349/2026/NĐ-CP, Thông tư 79/2025/TT-BTC (Mẫu số 4A — Hàng hóa 1 giai đoạn 1 túi hồ sơ) và Thông tư 134/2026/TT-BTC (hiệu lực 09/09/2026).  
> **Bộ công cụ đi kèm:** `split_ehsmt.py` (đặt cùng thư mục `raw/HSMT/`).

---

## 1. Giải Phẫu Cấu Trúc Thực Tế Của Bộ E-HSMT Xuất Từ e-GP

Mỗi gói thầu mua sắm hàng hóa tải từ `https://muasamcong.mof.gov.vn` luôn gồm **2 thành phần**:
1. **`Hồ sơ mời thầu*.pdf`**: File PDF do Hệ thống e-GP tự kết xuất từ các Webform (thường dài **140 – 850+ trang** tùy số phần/lô).
2. **`File_IBxxxxxxxxxx.zip`**: Gói file đính kèm do Chủ đầu tư tự tải lên (có thể chứa `.docx`, `.pdf`, `.xlsx`, thậm chí `.rar` lồng bên trong `.zip`).

### Bản đồ trang cố định vs biến đổi trong `Hồ sơ mời thầu.pdf`

| Khu vực trong PDF e-GP | Độ dài thực tế | Tính chất | Xử lý chuẩn hóa |
| :--- | :--- | :--- | :--- |
| **Trang 1 (Bìa)** | 1 trang | Biến đổi | **GIỮ** → trích siêu dữ liệu gói thầu (Số E-TBMT, Tên gói, Dự toán, Ngày phát hành, QĐ phê duyệt). |
| **Chương I (E-CDNT)** | ~32 trang (`tr.1–32`) | **Cố định 100%** (PDF mẫu TT 79) | **CẮT BỎ** khi đọc lần đầu (chỉ tra chiếu ngược khi cần căn cứ pháp lý hỏi làm rõ). |
| **Chương II (E-BDL)** | 8 – 46+ trang | **Biến đổi (Cực quan trọng)** | **TÁCH → Chunk 1**. Với gói nhiều lô, lọc riêng bảng `E-BDL 16.2` & `18.2` theo lô dự thầu. |
| **Chương III — Mục 1 (Hợp lệ)** | ~2 trang | Cố định | **CẮT BỎ** (quy định chuẩn trên Hệ thống). |
| **Chương III — Mục 2 (Năng lực KN)** | 20 – 300+ trang | **Biến đổi** (Webform) | **TÁCH & LỌC THEO LÔ → Chunk 2** (chọn Bảng 01 Thương mại hoặc Bảng 02 NSX). |
| **Chương III — Mục 3 & 4 (trong PDF)** | 2 – 4 trang | Chỉ là trang dẫn tên file | **BỎ PDF → ĐỌC FILE TRONG `.zip`** (`Mục 3`, `Mục 4`). |
| **Chương IV — Mẫu `01A/01B/01C`, `01D`, `01E`** | 4 – 400+ trang | **Biến đổi (Cực quan trọng)** | **TÁCH & LỌC THEO LÔ → Chunk 3** (danh mục hàng, số lượng, xuất xứ, tiến độ, dịch vụ, phụ tùng). |
| **Chương IV — Mẫu `02A` → `15C`** | ~40 – 45 trang | Mẫu trống cố định | **CẮT BỎ** *(script tự động kiểm tra `Mẫu 04A/04B` xem đã đủ 7/8 điều khoản TT 134/2026 chưa)*. |
| **Chương V (trong PDF)** | 1 trang | Chỉ là trang dẫn tên file | **BỎ PDF → GIẢI NÉN `.zip` / `.rar`** đọc Chương V thật. |
| **Chương VI (E-ĐKC)** | ~13 trang | **Cố định 100%** | **CẮT BỎ** khi đọc lần đầu. |
| **Chương VII (E-ĐKCT)** | ~7 – 9 trang | **Biến đổi (Cực quan trọng)** | **TÁCH → Chunk 6** (bảo đảm thực hiện HĐ, CO/CQ, tạm ứng, thanh toán, phạt, bảo hành). |
| **Phần 3B (Thỏa thuận khung)** | *(Nếu mua sắm tập trung)* | Biến đổi ở Chương VII TTK | **TÁCH → Chunk 6** (nếu gói thầu có Phần 3B). |
| **Phần 4 (Biểu mẫu hợp đồng)** | ~11 trang | Mẫu trống cố định | **CẮT BỎ** (chỉ rà soát khi trúng thầu/hoàn thiện hợp đồng). |

> **Hiệu quả cắt rác:** Gói nhỏ 150–165 trang giảm xuống còn **~25 trang PDF + 2–3 file đính kèm** (~80% trang cố định được lược bỏ). Siêu gói 842 trang (202 lô) khi lọc 3–5 lô dự thầu giảm xuống còn **< 30 trang nội dung lõi**.

---

## 2. Sơ Đồ Chia 6 Chunk Chuẩn Hóa (Thư Mục Đầu Ra `_parsed/`)

Khi chạy `split_ehsmt.py` trên một thư mục gói thầu (ví dụ `IB2600622367`), hệ thống tự tạo thư mục con `_parsed/` gồm **6 Chunk Markdown + 1 Báo cáo đối soát tự động + 1 File Excel TSKT so sánh được**:

```text
<PACKAGE_DIR>/_parsed/
├── 00_OVERVIEW_AND_AUDIT.md      # Tóm tắt gói thầu + Cảnh báo mâu thuẫn/bất thường tự động + Checklist khung
├── 01_E_BDL.md                   # Chunk 1: Chương II (E-BDL) — đã lọc lô nếu có tham số --lots
├── 02_NANG_LUC_KINH_NGHIEM.md    # Chunk 2: Chương III Mục 2 — đã lọc theo lô dự thầu
├── 03_PHAM_VI_VA_TIEU_CHUAN.md   # Chunk 3: Mẫu 01A/B/C/D/E (PDF) + File Mục 3 & Mục 4 Chương III (ZIP)
├── 04_CHUONG_V_YEU_CAU_CHUNG.md  # Chunk 4: Phần văn xuôi, yêu cầu chung & biểu mẫu gài thêm (VD: Mẫu 21A-21D)
├── 05_CHUONG_V_TSKT_CHI_TIET.md  # Chunk 5: Toàn bộ bảng Thông số kỹ thuật chi tiết tách theo từng Phần/Lô
├── 06_E_DKCT_HOP_DONG.md         # Chunk 6: Chương VII (E-ĐKCT) + Điều kiện cụ thể Thỏa thuận khung (nếu có)
├── attachments_extracted/        # Thư mục giải nén sạch toàn bộ file từ .zip và .rar lồng bên trong
└── TSKT_SO_SANH.xlsx             # File Excel chuẩn hóa gồm 3 sheet: Checklist | Audit_LamRo | TSKT_SoSanh
```

---

## 3. Ba Quy Chuẩn Nghiệp Vụ Khi Đọc Từng Chunk

### 3.1. Mục tiêu 1 — Lập Checklist Nộp Thầu 3 Tầng (Không bỏ sót nội dung)

| Tầng kiểm soát | Nguồn đọc chính | Nội dung bắt buộc kiểm tra |
| :--- | :--- | :--- |
| **Tầng A — Nộp trước đóng thầu** | Chunk 1 (`E-BDL 10.8`, `18.2`), Chunk 2, Chunk 3, Chunk 4 | • **Webform:** `Mẫu 02A`, `03` (nếu liên danh), `05A/05B`, `06A-C`, `07`, `08`, `09A/B`, `10A`, `10B`, `11`, `12`, `13`, `14`, `15A-C`.<br>• **Scan đính kèm:** Bảo lãnh dự thầu `04A/04B` (nếu $\ge 50$ triệu) hoặc bảo lãnh điện tử; chứng minh HĐ tương tự; cam kết/HĐ nguyên tắc bảo hành; Catalô/datasheet + bản dịch tiếng Việt + bảng kê sai khác (`E-CDNT 15.9`); các biểu mẫu bổ sung ở `E-BDL 10.8` và cuối Chương V (nếu có); chứng minh ưu đãi hàng SX trong nước $\ge 30\%$.<br>• **Quy cách đặt tên / highlight:** Kiểm tra kỹ yêu cầu tách từng Sub-Folder và highlight thông số trên Catalô trong file `Mục 3 Chương III`. |
| **Tầng B — Đối chiếu tài liệu & Ký HĐ** | Chunk 1 (`E-BDL 16.2`), Chunk 6 (`E-ĐKCT 5.2, 9`) | • Chuẩn bị sẵn bản gốc bảo lãnh giấy, HĐ tương tự/nghiệm thu/hóa đơn, BCTC/thuế (nếu tự sửa số liệu từ 2021) để đối chiếu trong **05 ngày làm việc** (`E-CDNT 30`).<br>• **Giấy phép bán hàng của NSX (`E-BDL 16.2`):** Chỉ bắt buộc xuất trình **trước khi ký hợp đồng**, không bị loại nếu chưa đính kèm khi nộp E-HSDT.<br>• Chuẩn bị nguồn làm CO, CQ, tờ khai hải quan, kiểm định bức xạ/chất lượng theo `E-ĐKCT 9` và Bảo đảm thực hiện HĐ (2–10%) theo `E-ĐKCT 5.2`. |
| **Tầng C — Tử huyệt loại thẳng** | Luật Đấu thầu + Điều 27 TT 79 + `E-CDNT` | • Nộp bằng tài khoản **công ty chính**, tuyệt đối không dùng tài khoản chi nhánh (`Điều 27.4 TT 79`).<br>• Liên danh phải dùng **cùng thể thức bảo lãnh** (cùng điện tử hoặc cùng giấy — `E-CDNT 18.1`).<br>• `Mẫu 10B`: Cấm ghi *"theo đề xuất kỹ thuật"* vào Ký mã hiệu / Nhãn hiệu / Xuất xứ / Hãng SX; cấm chào 2 hãng cho 1 ĐVT (`E-CDNT 15.7–15.8`).<br>• `Mẫu 10A`: Ngày giao hàng không được muộn hơn ngày giao hàng muộn nhất.<br>• `E-CDNT 13.4`: Không được tuyên bố giá chưa gồm thuế/phí (tính thuế tại 28 ngày trước đóng thầu). |

### 3.2. Mục tiêu 2 — Quy Tắc Tự Động & Thủ Công Phát Hiện Mâu Thuẫn / Bất Thường (Làm Rõ E-HSMT)

Bộ script `split_ehsmt.py` chạy sẵn **8 bộ lọc kiểm toán tự động** (ghi vào `00_OVERVIEW_AND_AUDIT.md` và sheet `Audit_LamRo`), kết hợp người đọc đối soát thêm:

1. **Bẫy Bảo đảm dự thầu `< 50 triệu` vs `E-BDL 10.8`:** Giá trị bảo đảm dự thầu tại `E-BDL 18.2` nhỏ hơn 50 triệu đồng (chỉ cần cam kết trong đơn dự thầu theo `E-CDNT 18.1, 18.8`) nhưng `E-BDL 10.8` vẫn liệt kê yêu cầu nộp file scan `Mẫu 04A/04B`.
2. **Bẫy `Mẫu 04A/04B` trên e-GP thiếu điều khoản TT 134/2026:** Kiểm tra `Mẫu 04A` trong PDF có đủ cụm *"Chứng nhận bảo hiểm bảo lãnh"* và đủ **7 trường hợp vi phạm** (có điểm *"từ chối thương thảo hợp đồng (nếu có) trong 05 ngày làm việc"*) theo Khoản 3 Điều 6 TT 134/2026 hay không.
3. **Đòi hồ sơ năng lực/tài chính ngoài Webform (trái `Điều 26.3` & `Điều 27.1 TT 79`):** Phát hiện `E-BDL 10.8` hoặc `Chương V` yêu cầu scan ĐKKD, BCTC 3 năm, tờ khai thuế, hoặc bảng kê HĐ tương tự riêng (như `Mẫu 21A/21B`).
4. **Mâu thuẫn Yêu cầu Xuất xứ (`Mẫu 01A` vs `Chương V` vs `Điều 44.2 Luật Đấu thầu`):** `Mẫu 01A` ghi *"theo Chương V"* thay vì ghi rõ nhóm nước; hoặc `Chương V` nêu nhóm nước (G7, EU...) nhưng không ghi kèm chấp nhận xuất xứ Việt Nam (`E-CDNT 15.6`).
5. **Mâu thuẫn `Mẫu 01E` ("Không") vs yêu cầu báo giá phụ tùng/bảo trì ẩn trong `Chương V`:** `Mẫu 01E` tắt (không có webform `Mẫu 14A/14B`), nhưng cuối bảng TSKT hoặc bản cam kết lại yêu cầu báo giá phụ kiện thay thế và bảo trì sau bảo hành.
6. **Chi phí ẩn & Rủi ro Hợp đồng trọn gói:** Kiểm tra từ khóa chi phí ẩn (*kiểm định*, *hiệu chuẩn*, *an toàn bức xạ*, *đào tạo*, *vận chuyển*, *bảo hiểm*) và điều khoản thương lượng lại giá trái bản chất hợp đồng trọn gói (`Điều 64 Luật Đấu thầu`).
7. **Dấu hiệu hạn chế cạnh tranh (`Điều 44.3 Luật Đấu thầu`, `Điều 26.5 & 28 TT 79`):** Nêu nhãn hiệu/model mà thiếu *"hoặc tương đương"*; yêu cầu Giấy phép bán hàng cho hàng thông thường hoặc dọa loại nếu không nộp trong E-HSDT (`E-BDL 16.2`); yêu cầu kinh nghiệm theo địa bàn; yêu cầu hàng mẫu không cho nộp bổ sung trong 05 ngày làm việc.
8. **Lệch cấu trúc tiêu chuẩn kỹ thuật (`Chương III Mục 3`):** Tiêu chí "chấp nhận được" vượt quá 30%, hoặc mức điểm tối thiểu kỹ thuật đặt ngoài khung 70%–90%.

> **Mốc thời hạn làm rõ & kiến nghị bắt buộc:**
> - **Đề nghị làm rõ E-HSMT:** Gửi trên e-GP chậm nhất **03 ngày làm việc trước ngày đóng thầu** (`E-CDNT 7.2`, `Điều 18.3 TT 79`).
> - **Kiến nghị về nội dung E-HSMT:** Gửi trên e-GP tối thiểu **03 ngày làm việc trước thời điểm đóng thầu** (`Điều 15 NĐ 349/2026` sửa `Điều 138 NĐ 214`).

### 3.3. Mục tiêu 3 — Quy Chuẩn Tách Thông Số Kỹ Thuật Thành Dạng So Sánh Được (`TSKT_SO_SANH.xlsx`)

File Excel `TSKT_SO_SANH.xlsx` chuẩn hóa gồm **3 sheet** để dùng trực tiếp cho đội kỹ thuật & đấu thầu:
- **Sheet 1 (`Checklist_NopThau`):** Danh mục toàn bộ tài liệu cần chuẩn bị theo 3 tầng (Webform / Scan / Đối chiếu), cột Người phụ trách, Trạng thái, Hạn hoàn thành.
- **Sheet 2 (`Audit_LamRo_HSMT`):** Các điểm mâu thuẫn, cảnh báo tự động phát hiện bởi script + cột Căn cứ pháp lý + Nội dung dự kiến hỏi làm rõ trên e-GP.
- **Sheet 3 (`TSKT_SoSanh`):** Mỗi yêu cầu kỹ thuật được tách **nguyên tử (1 dòng = 1 thông số)** với 12 cột chuẩn:
  1. `Mã phần (lô)` (`PP2600...`)
  2. `Tên phần (lô) / Hàng hóa`
  3. `Nhóm yêu cầu` (Yêu cầu chung / Cấu hình / Kỹ thuật / Dịch vụ & Bảo hành)
  4. `Nhóm phụ / Bộ phận` (VD: Nguồn phát tia, Bóng X-quang, Tấm nhận ảnh...)
  5. `Tên thông số`
  6. `Toán tử` (`>=`, `<=`, `Min-Max`, `=`, `Bắt buộc`)
  7. `Giá trị / Ngưỡng E-HSMT`
  8. `Đơn vị đo`
  9. `Yêu cầu nguyên văn (E-HSMT)`
  10. `Nguồn tham chiếu` (Tên file / Bảng / Dòng hoặc Trang)
  11. `Đề xuất chào thầu (Model + Giá trị + Trang Catalô)` *(để nhà thầu điền)*
  12. `Đánh giá (Đạt / Chấp nhận / Không đạt) & Ghi chú làm rõ` *(để nhà thầu điền)*

---

## 4. Hướng Dẫn Sử Dụng Bộ Script `split_ehsmt.py`

### Yêu cầu môi trường
- Python 3.9+ với các thư viện: `PyMuPDF` (`fitz`), `python-docx`, `openpyxl`.
- Trên Windows 10/11, công cụ `tar.exe` có sẵn trong hệ điều hành được script tự động dùng để giải nén `.rar` lồng trong `.zip` (như gói `IB2600610309`).

### Các lệnh chạy thực tế

```powershell
# 1. Xử lý trọn bộ 1 gói thầu nhỏ/vừa (xuất 6 Chunk .md + báo cáo Audit + Excel TSKT)
py raw/HSMT/split_ehsmt.py raw/HSMT/IB2600622367

# 2. Xử lý siêu gói nhiều lô (VD: IB2600610309 gồm 202 lô) — CHỈ lọc các lô nhà thầu định tham dự
py raw/HSMT/split_ehsmt.py raw/HSMT/IB2600610309 --lots PP2600481358,PP2600481359

# 3. Quét & liệt kê nhanh toàn bộ danh sách Mã phần (lô) của một gói thầu trước khi lọc
py raw/HSMT/split_ehsmt.py raw/HSMT/IB2600610309 --list-lots

# 4. Xử lý hàng loạt tất cả các gói thầu nằm trong thư mục raw/HSMT
py raw/HSMT/split_ehsmt.py raw/HSMT --all
```

### Khuyến nghị quy trình kết hợp AI Agent sau khi chạy script
1. Chạy `split_ehsmt.py` để cắt bỏ 70–90% trang cố định và sinh thư mục `_parsed/`.
2. Đọc `00_OVERVIEW_AND_AUDIT.md` trước để nắm cảnh báo tự động & thông tin chung.
3. Đưa lần lượt từng cặp Chunk cho AI phân tích sâu (không bị tràn context):
   - **Phiên 1 (Pháp lý & Checklist):** Đọc `01_E_BDL.md` + `02_NANG_LUC_KINH_NGHIEM.md` + `06_E_DKCT_HOP_DONG.md` → hoàn thiện Checklist & rà rủi ro hợp đồng.
   - **Phiên 2 (Làm rõ & Kỹ thuật):** Đọc `03_PHAM_VI_VA_TIEU_CHUAN.md` + `04_CHUONG_V_YEU_CAU_CHUNG.md` → lập công văn hỏi làm rõ E-HSMT (gửi trước đóng thầu $\ge 3$ ngày làm việc).
   - **Phiên 3 (So sánh hàng hóa):** Mở `TSKT_SO_SANH.xlsx` (sheet `TSKT_SoSanh`) + `05_CHUONG_V_TSKT_CHI_TIET.md` đối chiếu trực tiếp với Catalô hãng để chọn cấu hình và điền Webform `Mẫu 10B`.
