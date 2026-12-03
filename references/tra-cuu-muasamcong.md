# Tra cứu muasamcong qua trình duyệt (quy trình cho skill)

Áp dụng từ 02/12/2026. Thay cho lớp bọc API ẩn của `vendor/msc` (đã gỡ vì lách cơ chế chặn bot của cổng).

## Nguyên tắc

- Trang tra cứu TBMT, KHLCNT, biên bản mở thầu, kết quả LCNT và tải E-HSMT trên **muasamcong.mof.gov.vn là công khai, không cần đăng nhập**.
- Agent dùng trình duyệt thật trên máy người dùng (Claude in Chrome), mở trang và đọc như người đọc, mỗi lần một gói, theo nhịp thao tác bình thường.
- **Không** gọi API nội bộ của cổng, **không** dùng lại token reCAPTCHA, **không** chạy Chrome ẩn hay giả User-Agent, **không** quét hàng loạt. Gặp reCAPTCHA hay trang chặn: dừng, nhờ người dùng tự xử lý trên trình duyệt.
- Không đăng ký, không nộp, không ký (đã chốt 01/12/2026).
- Chỉ ghi đúng những gì hiện trên trang; ô không có thì ghi "chưa có", không suy đoán. Số tiền giữ nguyên chuỗi như trên trang (rules engine mới tính).

## Tra một gói theo mã IB

1. Mở https://muasamcong.mof.gov.vn, vào tra cứu lựa chọn nhà thầu, nhập mã IB, mở trang chi tiết. Ghi URL.
2. Tab **Thông báo mời thầu**: số TBMT, tên gói, chủ đầu tư, hình thức, phương thức, giá gói thầu, thời điểm đóng/mở thầu, ngày đăng tải, gia hạn (nếu có).
   → `msc_luu_tra_cuu(loai="tbmt", ma="IB…", du_lieu={…}, url=…)`
3. Tab **Biên bản mở thầu** (nếu đã mở thầu): thời điểm mở thầu, danh sách nhà thầu kèm giá dự thầu, giảm giá, giá sau giảm, hiệu lực HSDT, bảo đảm dự thầu như hiện trên trang.
   → `loai="bien_ban_mo_thau"`
4. Tab **Kết quả lựa chọn nhà thầu** (nếu có): số/ngày quyết định, nhà thầu trúng, giá trúng, mã số thuế, liên danh.
   → `loai="kqlcnt"`
5. Cần E-HSMT: làm tiếp theo `references/tai-hsmt.md`.

Kết quả lưu ở `HSMT-HSDT/<IB>/tra_cuu.json` (không commit), mỗi lần đọc thêm một bản ghi có `url` và `doc_luc`.

## KHLCNT theo mã PL

Tìm mã PL ở mục kế hoạch lựa chọn nhà thầu, đọc thông tin chung và danh sách gói. → `loai="khlcnt"`, lưu ở `data/tra_cuu/khlcnt/<PL>.json`.

## Tra giá trúng thầu

Trang tra cứu giá (nhóm thiết bị, vật tư y tế), nhập từ khóa, đọc trang kết quả đầu (mã TBMT, tên hàng, ký mã hiệu, nhãn hiệu, hãng, xuất xứ, đơn giá, chủ đầu tư, ngày). Chỉ đọc vài trang người dùng cần, không lật hết. → `loai="gia"`, `ma=<từ khóa>`.

## Danh sách theo dõi

`msc_watchlist(action="add", unit_id=…, name=…)` lưu chủ đầu tư cần theo dõi; khi người dùng hỏi "gói mới của các đơn vị theo dõi", agent mở trang tra cứu theo từng đơn vị trên trình duyệt.
