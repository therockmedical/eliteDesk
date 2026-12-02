# Tải E-HSMT từ muasamcong (quy trình cho skill)

Dựa trên skill `tai-hsmt` của người dùng (đã kiểm chứng 01/12/2026 trên một gói thật). Dùng trong phiên Claude Code có công cụ trình duyệt (Claude in Chrome) trên máy người dùng.

## Nguyên tắc

- **Người dùng tự đăng nhập** muasamcong.mof.gov.vn (kể cả 2FA). Agent không nhập, không lưu mật khẩu, mã 2FA, token hay cookie.
- Agent chỉ bấm: **Tải TBMT**, **Tải về**, **Xuất Excel**, **Đóng**. Không đăng ký, không nộp, không ký (đã chốt 01/12/2026).
- Không gọi VNeGP Client Agent (cổng 1234), không gọi API bằng tay: agent không có endpoint tải E-HSMT.
- Tên file tải về không hiện trong xác nhận của trình duyệt: không đoán tên, để `msc_hsmt_import` tự tìm và kiểm.

## Các bước

1. `msc_tbmt(code="IB…")` để lấy tên gói, chủ đầu tư, thời điểm đóng thầu (nếu phiên msc còn hạn; không bắt buộc).
2. Mở https://muasamcong.mof.gov.vn. Nếu chưa đăng nhập: dừng, nhờ người dùng đăng nhập, chờ họ báo xong.
3. Tìm mã IB ở ô tìm kiếm lựa chọn nhà thầu, mở trang chi tiết TBMT. Ghi lại URL trang này.
4. Bấm **Tải TBMT**: mở trình xem `/egp/bidonlinefe/viewer`. Nếu hiện popup "400 Bad Request" thì bấm **Đóng**, trình xem vẫn dùng được.
5. Bấm **Tải về**: tải một file PDF do hệ thống sinh (toàn bộ E-HSMT, Mẫu 01–10).
6. Quay lại trang chi tiết, bấm **Xuất Excel**: bảng phạm vi cung cấp.
7. Gọi `msc_hsmt_import(code="IB…", url="<URL bước 3>")` (CLI: `bid hsmt-import IB… --url …`). Công cụ:
   - chỉ nhận PDF có đúng mã IB ở trang đầu (bỏ qua PDF của gói khác);
   - chép vào `HSMT/<IB>/E-HSMT_<IB>.pdf` và `Pham_vi_cung_cap_<IB>.xlsx`, tính sha256;
   - ghi `HSMT/<IB>/manifest.json` (URL, thời điểm tải, sha256 từng file);
   - không ghi đè: bản khác nội dung (ví dụ HSMT sửa đổi) lưu thêm với hậu tố mã băm và báo cảnh báo.
8. Excel được ghép theo thời điểm tải (không kiểm được mã IB bên trong) nên kết quả là `needs_review`: báo người dùng xem lại.
9. Sau đó chạy `hsmt_parse` trên `HSMT/<IB>/`.

## Lỗi thường gặp

| Mã | Ý nghĩa | Xử lý |
|---|---|---|
| `pdf_missing` | Không có PDF tải trong 24 giờ qua | Kiểm thư mục tải (`--src`), tải lại |
| `pdf_wrong_ib` | Chỉ có PDF của gói khác | Tải đúng gói |
| `pdf_invalid` | File hỏng hoặc PDF scan không có mã IB | Tải lại; PDF scan chưa hỗ trợ (chưa làm OCR) |
| Trang chuyển về đăng nhập | Phiên hết hạn | Nhờ người dùng đăng nhập lại |
