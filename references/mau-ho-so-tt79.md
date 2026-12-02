# Mẫu hồ sơ TT 79/2025 trong law-wiki (tham chiếu cho parser, cờ, checklist)

Nguồn: `vendor/law-wiki-bidding-v2` từ v2.4.0–v2.4.2 (ghim `815241c`, 02/12/2026). Đây là tài liệu tham chiếu
cho skill và cho các hạng mục sau; chưa có code đọc tự động.

## Nguồn nào dùng để trích dẫn

| Loại | Đường dẫn | Dùng cho |
|---|---|---|
| Nguyên văn mẫu | `raw/tt79-mau-4a.md`, `raw/tt79-mau-12c-cgttrg-mshh.md`, `raw/tt-79-mau-14a.md`, `raw/tt-79-mau-14b.md`, `raw/tt79-mau-01a-02c.md`, `raw/tt134-03A-bctd-hsmt.md`, `raw/tt134-03C-bctd-ket-qua.md` | Trích dẫn (`quote`) |
| Trang chuẩn hóa | `wiki/documents/tt-79-2025/mau-ho-so/` (4A chia 4 phần trong `mau-4a-hang-hoa/`), `wiki/documents/tt-134-2026/mau-ho-so/` | Đọc nhanh, tìm cấu trúc, anchor `{#mau-..}` |

Trang chuẩn hóa **đã hợp nhất sửa đổi** (TT 134/2026: Mẫu 04A/04B bảo lãnh dự thầu, ngưỡng 100 triệu ở Mẫu 02A)
và có callout `> [!NOTE]`/`> [!IMPORTANT]` do wiki thêm. File `raw/` là nguyên văn gốc, chưa hợp nhất. Khi trích
dẫn phần đã bị TT 134 sửa thì dẫn cả nguyên văn TT 134 (`law_get_article` "TT 134/2026" 6), như với NĐ 349.

## Mẫu liên quan tới chế độ B (nhà thầu thiết bị y tế)

| Mẫu | Là gì | Hạng mục dùng |
|---|---|---|
| **4A** | E-HSMT hàng hóa qua mạng, 1 giai đoạn 1 túi (loại gói chính của dự án) | 1.1 nhận diện chương; 1.7 cờ; 1.17 checklist |
| **12C** | Mời chào giá trực tuyến rút gọn, hàng hóa: chỉ Mẫu 01–10 (webform 01–06, 07–10 đính kèm) | 1.1: parser chưa tách loại này (IB2600619054); dùng 12C làm khung |
| 14A / 14B | Báo cáo đánh giá E-HSDT quy trình 01 / 02 | 1.5 thứ tự đánh giá; chế độ A sau này |
| 01A–02C | Kế hoạch tổng thể / KHLCNT | Tham khảo |
| TT 134 3A / 3C | Báo cáo thẩm định HSMT / kết quả LCNT | Tham khảo |

## Điều quan trọng rút từ Mẫu 4A (trang hub `mau-4a-hang-hoa.md`)

- **Chương I (E-CDNT) và Chương VI (E-ĐKC)**: "Chỉ được sử dụng mà không được sửa đổi", cố định dạng PDF trên Hệ thống.
  → Parser không cần trích yêu cầu từ hai chương này như yêu cầu riêng của gói; bộ cờ 1.7 có thể so với mẫu để phát
  hiện HSMT chèn nội dung khác mẫu.
- **Chương II (E-BDL), Chương III Mục 2 (năng lực, kinh nghiệm), Chương IV, Chương VII (E-ĐKCT)**: webform do chủ đầu tư
  nhập → nơi chứa yêu cầu riêng của gói.
- **Chương III Mục 3 (kỹ thuật), Mục 4 (tài chính), Mục 5 (phương án thay thế) và Chương V**: file PDF/Word chủ đầu tư
  tự soạn → nguồn chính của yêu cầu kỹ thuật và chỗ hay có tiêu chí hạn chế cạnh tranh.
- Chương IV gồm Mẫu 01A–15C (phạm vi cung cấp, đơn dự thầu, bảo lãnh dự thầu 04A/04B mới theo TT 134, kê khai ưu đãi
  hàng sản xuất trong nước): khung cho checklist nộp thầu 3 tầng (1.17).
