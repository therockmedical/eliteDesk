# Kiểm số lưu hành (2.7) và tính ưu đãi, ΔG (2.8): cách điền phiếu

Phiếu để ở `data/phap-ly/` (không commit). Mọi đường dẫn trong phiếu tính từ thư mục chứa phiếu.

## 1. Phiếu số lưu hành

1. `bid luu-hanh chuan-bi data/phap-ly/<IB>-so-luu-hanh.json <chao-nhap.json>...` lập phiếu trống. Mỗi máy chính và mỗi món
   của hãng khác hoặc mua ngoài là một mục. Với thư viện chuẩn hãng: thêm `--chuan-hang`, bỏ danh sách file.
2. Bóc tách giấy tờ (`bid boc-tach`), rồi điền:
   - `ngay_dong_thau`: `dd/mm/yyyy`, lấy ở E-TBMT. Chưa biết thì để trống. `boc_tach`: thư mục bản bóc tách.
   - `loai_hang`: `tbyt`, `phan_mem` hoặc `khong_phai_tbyt` (phải ghi `ly_do`). Chưa chắc thì để trống, không đoán.
   - `nguon_goc`: `nhap_khau` hoặc `trong_nuoc`.
   - Mỗi ô của `phan_loai`, `luu_hanh`: `{"gia_tri": "", "trang": 1, "quote": "<câu nguyên văn>"}`. Giá trị nằm ở nhiều dòng
     rời thì `quote` là danh sách câu; nhiều chủng loại, mã, nước thì ô là danh sách. Ô không có trên giấy thì để trống.
   - `luu_hanh.loai_giay`: `cong_bo` (loại A, B), `dklh` (loại C, D), `gpnk` (giấy phép nhập khẩu), `phan_loai_cd` (bản phân
     loại C, D cấp theo quy định cũ, dùng thay giấy phép), `dang_ky_ivd` (số đăng ký lưu hành sinh phẩm chẩn đoán).
   - `tra_cuu_cong`: tra ở <https://vimda.moh.gov.vn/web/guest/van-ban-cong-bo> (trang công khai, không đăng nhập): gõ số vào ô tìm, xem cột
     Trạng thái. Chưa có số thì tìm nâng cao theo tên doanh nghiệp, tên thiết bị, rồi mở phụ lục giấy xem đúng model. Đi qua
     trình duyệt, nhịp người dùng; gặp chặn hay CAPTCHA thì để người dùng tự tra. Ghi ngày, địa chỉ trang, `ket_qua` là
     `con_hieu_luc` hoặc `thu_hoi`. Chưa tra thì để trống.
3. `bid luu-hanh kiem <phiếu> [--goi HSMT-HSDT/<IB>]` ghi file Excel cạnh phiếu: `Tong_hop`, `Chi_tiet` (căn cứ từng cờ),
   `HSMT_yeu_cau` (HSMT đòi giấy gì).

Mức cờ: **chặn** khi chưa có số lưu hành, giấy của máy khác, sai loại giấy, hết giá trị trước ngày đóng thầu, đã thu hồi.
**Cần xem** khi giấy chỉ ghi tên dòng máy, lệch hãng hay nước sản xuất, chưa tra cổng Bộ Y tế, câu trích không khớp. Giá niêm
yết, kê khai giá (Điều 44, 45 NĐ 98/2021) chỉ là **tham khảo**.

## 2. Phiếu ưu đãi

Chỉ dùng cho mua sắm hàng hóa theo giá thấp nhất hoặc giá đánh giá. Mỗi phần (lô) một phiếu. Chỉ đưa vào các nhà thầu còn
được xếp hạng. Giá dự thầu là thông tin mật trước mở thầu.

```json
{"phuong_phap": "gia_thap_nhat | gia_danh_gia",
 "nha_thau": [{"ten": "", "giam_gia_pt": 0,
   "hang_hoa": [{"ten": "", "gia": 1000000000, "xuat_xu": "Việt Nam", "ke_khai_15a": true, "tai_lieu": true,
     "chi_phi": {"gia": 1000000000, "thue": 80000000, "nhap_ngoai": 500000000},
     "lao_dong_dac_thu": false, "doi_moi_sang_tao": false}],
   "delta_g": [{"ten": "", "dau": "-", "he_so": "0.02", "hang": 1, "block_id": "CV:115", "bang_chung": "<file> tr.N"}]}]}
```

- `gia`: giá sau sửa lỗi, hiệu chỉnh, chưa trừ giảm giá theo tỷ lệ. Giảm giá riêng từng món thì trừ sẵn vào `gia`.
- `chi_phi`: theo Mẫu 15B khai `nhap_ngoai`, theo Mẫu 15C khai `trong_nuoc`. Nhà thầu là nhà sản xuất thì khai `exw` thay cho
  `gia` và `thue`.
- `doi_moi_sang_tao`: `true` (khoản 4 Điều 6), hoặc `"diem_i"` cho sản phẩm tại điểm i khoản 1 Điều 10 Luật Đấu thầu.
- `delta_g`: `he_so` nhân giá của mặt hàng thứ `hang`, hoặc `don_gia` nhân `so_luong` (ví dụ số ngày giao muộn). `dau` theo công
  thức trong HSMT. Yếu tố không có số trong khối đã dẫn, hoặc chưa có `bang_chung`, thì code không tính.

`bid uu-dai tinh <phiếu> [--goi HSMT-HSDT/<IB>]` ghi Excel: `Xep_hang`, `Hang_hoa`, `Thu_gia`, `Luu_y`. Người dùng không muốn đưa giá vào
phiên: `bid uu-dai bang-gia <file.xlsx>`, tự gõ giá vào ô vàng.

Mức cộng vào giá để so sánh (Điều 6 NĐ 214/2025), theo nhóm ưu đãi cao nhất có mặt:

| Có mặt | Không ưu đãi | Dưới 50% | Từ 50% | Đổi mới sáng tạo |
|---|---|---|---|---|
| Chỉ có hàng 30% đến dưới 50% | 7,5% | 0 | | |
| Có hàng từ 50% | 10% | 2,5% | 0 | |
| Có sản phẩm đổi mới sáng tạo | 15% | 7,5% | 5% | 0 |

Cơ sở có từ 50% lao động là người khuyết tật, thương binh, dân tộc thiểu số: 7,5% thành 10%, 10% thành 12%; hàng dưới 50% của
cơ sở này không phải cộng 2,5%.
