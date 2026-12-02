# Hướng dẫn trích yêu cầu HSMT — `trich-yeu-cau/v1`

Bước LLM của hạng mục 1.2. Chạy trong phiên Claude Code (không dùng API key). Lõi Python làm phần tất định:
chia lô, kiểm `quote`, kiểm độ phủ, cờ có căn cứ, xuất bảng. Sửa file này thì tăng phiên bản (`v2`...) và chạy
lại golden set.

## Luồng

1. `bid parse HSMT/<IB>` (hoặc MCP `hsmt_parse`).
2. `hsmt_extract_prepare(pkg_dir)` → danh sách lô `_parsed/extract/lo/<lô>.md`.
3. Với từng lô: đọc **trọn** file lô, trích theo mục dưới, gọi `hsmt_extract_save(pkg_dir, lo, data)`.
   Công cụ trả quote không khớp và khối chưa xác nhận đã đọc: sửa quote cho đúng nguyên văn rồi lưu lại.
   Không có MCP thì ghi JSON ra file và chạy `bid extract-save HSMT/<IB> <lô> <file.json>`.
4. `hsmt_extract_check(pkg_dir)` (hoặc `bid extract-check`) → `ket_qua.json`, `TSKT_SO_SANH.xlsx`, bảng theo
   mẫu HSMT (nếu có). Có golden set thì `python eval/run.py HSMT/<IB> --golden <file gán nhãn>`.

## Quy tắc bắt buộc

- Đọc toàn văn lô, không tìm kiếm chọn lọc. `khoi_da_doc` liệt kê **mọi** block_id trong lô.
- Mỗi yêu cầu có `block_id` + `quote` chép **nguyên văn liên tục** từ khối đó (giữ dấu, ký hiệu ≥ ≤, lỗi chính tả
  của HSMT). Không sửa, không ghép hai đoạn rời. Quote dài tối thiểu 8 ký tự; dòng ngắn thì chép cả dòng.
  Quote kéo sang khối liền sau được (PDF ngắt dòng), `block_id` là khối bắt đầu.
- **Nguyên tử**: một yêu cầu một dòng. Một câu nêu ba tài liệu phải nộp thì ba yêu cầu (cùng block_id, quote
  khác nhau nếu tách được, không thì cùng quote).
- Không tự tính số, không kết luận đạt/không đạt, không điền `trang_thai_quote`, `needs_review`, `ket_qua`.
- Không chắc thì vẫn trích và để `do_tin_cay` < 0,8; không bỏ qua.
- Chỉ dẫn mẫu, ghi chú cách điền, tiêu đề, nội dung cố định của mẫu TT 79 không phải yêu cầu của gói: đưa block_id
  vào `khong_phai_yeu_cau` nếu khối có từ "phải / yêu cầu / ≥ ..." (bước kiểm độ phủ vẫn xem lại).

## Trường của một yêu cầu

| Trường | Cách điền |
|---|---|
| `noi_dung` | Diễn đạt ngắn yêu cầu nguyên tử, giữ số liệu như HSMT |
| `nhom` | `hop_le`, `nang_luc_kinh_nghiem`, `bao_dam_du_thau`, `pham_vi_cung_cap`, `tieu_chuan_danh_gia` (Mục 3, 4 Chương III), `yeu_cau_chung`, `cau_hinh`, `ky_thuat`, `dich_vu_bao_hanh`, `ho_so_nop` (biểu mẫu, quy cách file), `hop_dong`, `khac` |
| `loai` | `dieu_kien_loai_tru` (HSMT nói rõ không đáp ứng thì loại/không đạt), `ky_thuat_cot_loi` (thông số kỹ thuật chính của hàng hóa), `bat_buoc` (phải đáp ứng/nộp), `khong_bat_buoc` (khuyến khích, "nếu có") |
| `loai_tieu_chi` | `co_ban` / `khong_co_ban` theo Mục 3 Chương III nếu HSMT phân loại; không rõ thì `khong_ro` |
| `phan_lo` | Mã phần `PP…` khi yêu cầu chỉ thuộc một phần; yêu cầu chung cả gói để `null` |
| `hang_muc` | Tên hàng hóa/phần (ví dụ "Máy X-quang di động") |
| `nhom_phu` | Bộ phận trong Chương V: "Bóng X-quang", "Tấm nhận ảnh", "Thông số SpO2"… |
| `tai_lieu_yeu_cau` | Tài liệu chứng minh HSMT đòi (catalô, ISO 13485, CO/CQ, giấy lưu hành…) |
| `hinh_thuc_nop` | `webform`, `scan`, `doi_chieu` (bản gốc khi đối chiếu), `cam_ket`, `khong_nop` (đáp ứng bằng hàng hóa) |
| `tang_checklist` | Chỉ cho việc nhà thầu phải làm/nộp: `A_truoc_dong_thau`, `B_doi_chieu_ky_hd` (đối chiếu, ký HĐ, giao hàng), `C_loai_thang` (sai là bị loại ngay) |
| `thoi_diem_ap_dung` | "khi nộp E-HSDT", "trước ký hợp đồng", "khi giao hàng"… nếu HSMT nêu |
| `chunk` | Có thể bỏ trống: code tự điền theo parser |
| `do_tin_cay` | 0–1 |

## Thông số (`thong_so`)

Dòng Chương V có ngưỡng/giá trị: một yêu cầu `nhom` = `cau_hinh`/`ky_thuat`/`yeu_cau_chung`/`dich_vu_bao_hanh`,
`loai` = `ky_thuat_cot_loi`, kèm đúng **một** thông số (dòng có hai thông số thì hai yêu cầu).

- `tham_so`: tên thông số như HSMT ("Công suất máy phát tia tối đa").
- `toan_tu`: `>=` (≥, tối thiểu, ít nhất), `<=` (≤, tối đa, không quá), `=`, `>`, `<`,
  `bao_phu` (dải phải bao phủ: "≤ 40 đến ≥ 110 kV"), `trong_khoang` (giá trị nằm trong khoảng),
  `co` (phải có tính năng/bộ phận), `khong` (không được có), `thuoc_danh_sach` (một trong các lựa chọn).
- `gia_tri`: nguyên văn phần giá trị ("40-110", "≥ 5", "Halogen hoặc LED"); code tách min/max.
- `don_vi`: đơn vị như HSMT; không có thì `null`. `dieu_kien_do`: chỉ khi HSMT ghi, không đoán.
- `quote`: dòng nguyên văn chứa thông số. `nhom_yc`, `bo_phan` theo nhóm và bộ phận của bảng.
- Dòng cấu hình "Bóng X-quang: 01 cái" → `tham_so` "Bóng X-quang (số lượng)", `toan_tu` `>=`, `gia_tri` "01".
- Dòng tính năng không có số ("Có chức năng in báo cáo") → `toan_tu` `co`, `gia_tri` nguyên văn tính năng.

## Cờ (`co_phap_ly`)

Chỉ đề xuất, mức và căn cứ do code gán (tra `bid law`). Gắn cờ khi thấy:

- `nhan_hieu_cu_the`: tên thương mại/nhãn hiệu/model (PiCCO, Intel, Windows…) — ghi rõ có hay không "hoặc tương đương".
- `tuong_duong_thieu_noi_ham`: có "hoặc tương đương" nhưng HSMT không định nghĩa nội hàm tương đương.
- `xuat_xu_cu_the`: yêu cầu xuất xứ nước/nhóm nước (G7, EU…).
- `giay_phep_ban_hang`: đòi giấy phép bán hàng/ủy quyền của hãng, nhất là đòi nộp ngay trong E-HSDT.
- `ho_so_ngoai_webform`: đòi kê khai/scan năng lực, tài chính, hợp đồng tương tự theo mẫu riêng ngoài webform.
- `khac`: yêu cầu địa bàn, yêu cầu mơ hồ (ví dụ "12-48 giờ"), mâu thuẫn giữa các phần — ghi `giai_thich`.

`de_xuat_lam_ro`: một câu hỏi làm rõ có thể gửi chủ đầu tư.

## Ví dụ (rút gọn)

```json
{"ma_tbmt": "IB2600622367", "model": "<model đang chạy>", "khoi_da_doc": ["CV:52", "CV:53"],
 "yeu_cau": [
  {"block_id": "CV:53", "quote": "- Dải điện áp: ≤ 40 đến ≥110 kV", "noi_dung": "Dải điện áp bao phủ 40–110 kV",
   "nhom": "ky_thuat", "loai": "ky_thuat_cot_loi", "phan_lo": "PP2600507468", "hang_muc": "Máy X-quang di động",
   "nhom_phu": "Máy phát tia", "hinh_thuc_nop": "khong_nop", "do_tin_cay": 0.9,
   "thong_so": [{"tham_so": "Dải điện áp", "toan_tu": "bao_phu", "gia_tri": "≤ 40 đến ≥110", "don_vi": "kV",
                 "quote": "- Dải điện áp: ≤ 40 đến ≥110 kV", "nhom_yc": "ky_thuat", "bo_phan": "Máy phát tia"}]}],
 "co_phap_ly": [], "khong_phai_yeu_cau": []}
```
