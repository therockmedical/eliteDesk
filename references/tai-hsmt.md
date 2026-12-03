# Tải E-HSMT từ muasamcong (quy trình cho skill)

Dựa trên skill `tai-hsmt` của người dùng (đã kiểm chứng 01/12/2026 trên một gói thật). Dùng trong phiên Claude Code có công cụ trình duyệt (Claude in Chrome) trên máy người dùng. Tra cứu chung: `references/tra-cuu-muasamcong.md`.

## Nguyên tắc

- Tải E-HSMT **không cần đăng nhập** (trang công khai). Nếu cổng đòi đăng nhập hoặc reCAPTCHA thì dừng, nhờ người dùng tự làm; agent không nhập, không lưu mật khẩu, mã 2FA, token hay cookie.
- Agent chỉ bấm: **Tải TBMT**, **Tải về**, **Xuất Excel**, **Đóng**. Không đăng ký, không nộp, không ký (đã chốt 01/12/2026).
- Không gọi VNeGP Client Agent (cổng 1234), không gọi API bằng tay: agent không có endpoint tải E-HSMT.
- Tên file tải về không hiện trong xác nhận của trình duyệt: không đoán tên, để `msc_hsmt_import` tự tìm và kiểm.

## Các bước

1. (Tùy chọn) Đọc tab Thông báo mời thầu theo `references/tra-cuu-muasamcong.md`.
2. Mở https://muasamcong.mof.gov.vn.
3. Tìm mã IB ở ô tìm kiếm lựa chọn nhà thầu, mở trang chi tiết TBMT. Ghi lại URL trang này.
4. Bấm **Tải TBMT**: mở trình xem `/egp/bidonlinefe/viewer`. Nếu hiện popup "400 Bad Request" thì bấm **Đóng**, trình xem vẫn dùng được.
5. Bấm **Tải về**: tải một file PDF do hệ thống sinh (toàn bộ E-HSMT, Mẫu 01–10).
6. Quay lại trang chi tiết, bấm **Xuất Excel**: bảng phạm vi cung cấp.
7. Gọi `msc_hsmt_import(code="IB…", url="<URL bước 3>")` (CLI: `bid hsmt-import IB… --url …`). Công cụ:
   - chỉ nhận PDF có đúng mã IB ở trang đầu (bỏ qua PDF của gói khác);
   - chép vào `HSMT-HSDT/<IB>/E-HSMT_<IB>.pdf` và `Pham_vi_cung_cap_<IB>.xlsx`, tính sha256;
   - ghi `HSMT-HSDT/<IB>/manifest.json` (URL, thời điểm tải, sha256 từng file);
   - không ghi đè: bản khác nội dung (ví dụ HSMT sửa đổi) lưu thêm với hậu tố mã băm và báo cảnh báo.
8. PDF tải về có thể mang tên gây nhầm (ví dụ "Phạm vi cung cấp.pdf") nhưng là toàn bộ E-HSMT: công cụ nhận theo mã IB ở trang đầu, không theo tên. Excel có mã IB trong tên ("Mẫu số 02B. …_IB….xlsx") được nhận thẳng; Excel không có mã trong tên thì ghép theo thời điểm tải và trả `needs_review`.
9. Gói chào giá trực tuyến rút gọn (CGTTRG) chỉ gồm các Mẫu 01–10, không có các Chương như E-HSMT đấu thầu rộng rãi: `hsmt_parse` hiện chưa tách phần/lô và TSKT cho loại này (kiểm thử 02/12/2026 trên IB2600619054).
10. Sau đó chạy `hsmt_parse` trên `HSMT-HSDT/<IB>/`.

## Lỗi thường gặp

| Mã | Ý nghĩa | Xử lý |
|---|---|---|
| `pdf_missing` | Không có PDF tải trong 24 giờ qua | Kiểm thư mục tải (`--src`), tải lại |
| `pdf_wrong_ib` | Chỉ có PDF của gói khác | Tải đúng gói |
| `pdf_invalid` | File hỏng hoặc PDF scan không có mã IB | Tải lại; PDF scan chưa hỗ trợ (chưa làm OCR) |
| Trang đòi đăng nhập hoặc reCAPTCHA | Cổng chặn | Dừng, nhờ người dùng tự xử lý trên trình duyệt |
