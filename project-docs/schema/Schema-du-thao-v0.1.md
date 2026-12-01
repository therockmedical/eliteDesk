# Schema dữ liệu — dự thảo v0.1 (hạng mục 0.9)

01/12/2026 · cần bạn duyệt trước khi viết bước trích xuất (1.2)

Phạm vi MVP: gói thiết bị y tế, đấu thầu rộng rãi qua mạng, một giai đoạn một túi, **kỹ thuật đạt/không đạt**, phương pháp giá thấp nhất hoặc giá đánh giá. Chưa có chấm điểm kỹ thuật. HSMT đầu vào là DOCX hoặc PDF có lớp chữ.

Kèm theo: `hsmt_extract.schema.json` (JSON mà LLM phải trả về), `bid.sql` (bảng SQLite).

## Cách đọc nhanh

Một HSMT đi qua 5 lớp dữ liệu:

1. **Tài liệu và khối văn bản** (`tai_lieu`, `khoi`): parser cắt HSMT thành khối có `block_id`. Mọi thứ phía sau trỏ về khối.
2. **Yêu cầu** (`yeu_cau`): mỗi tiêu chí HSMT là một dòng (yêu cầu nguyên tử), có `quote`.
3. **Thông số** (`thong_so`): phần định lượng của một yêu cầu kỹ thuật, dạng `{tham số, toán tử, giá trị, đơn vị, điều kiện đo}`.
4. **Cờ pháp lý** (`co_phap_ly`): cờ trên một yêu cầu hoặc một khối, có mức độ.
5. **Dòng bảng đáp ứng** (`dong_dap_ung`): một yêu cầu kỹ thuật ↔ một dòng; giai đoạn 1 chỉ có cột yêu cầu, giai đoạn 2 mới điền giá trị chào và bằng chứng.

Trường do **LLM điền** và trường do **code điền** được tách rõ: LLM không bao giờ điền `trang_thai_quote`, `trang_thai_bang_chung`, `ket_qua`.

## 1. Tài liệu và khối

| Trường | Kiểu | Ai điền | Ghi chú |
|---|---|---|---|
| `tai_lieu.id` | text | code | Ví dụ `IB2600622367/chuong-v-da4.docx@v1` |
| `ma_tbmt` | text | code | Mã IB |
| `ten_file`, `sha256`, `phien_ban` | text, text, int | code | Phiên bản tăng khi có HSMT sửa đổi (1.14) |
| `loai` | enum | code | `webform_pdf` (PDF in từ hệ thống), `dinh_kem` (Chương V, Mục 3...) |
| `khoi.block_id` | text | code | Ổn định giữa các lần parse cùng phiên bản: `<file>:<chương>.<mục>:<số thứ tự>` hoặc `...:T<bảng>R<hàng>` cho ô bảng |
| `khoi.loai` | enum | code | `doan`, `tieu_de`, `hang_bang`, `o_bang` |
| `khoi.trang`, `khoi.duong_dan` | int, text | code | Trang (nếu PDF), đường dẫn mục: "Chương V > 1.2 > Máy X-quang > 3" |
| `khoi.van_ban` | text | code | Đã chuẩn hóa NFC, gộp khoảng trắng |

## 2. Yêu cầu (`yeu_cau`)

| Trường | Kiểu | Ai điền | Ghi chú |
|---|---|---|---|
| `id` | text | code | `YC-0001` |
| `block_id` | text | LLM | Khối chứa câu gốc |
| `quote` | text | LLM | Nguyên văn, đủ để tìm lại |
| `noi_dung` | text | LLM | Một yêu cầu nguyên tử, viết lại ngắn |
| `nhom` | enum | LLM | `hop_le`, `nang_luc_tai_chinh`, `kinh_nghiem`, `ky_thuat`, `cau_hinh`, `bao_dam_du_thau`, `tien_do_giao_hang`, `bao_hanh_dich_vu`, `tai_lieu_chung_minh`, `hop_dong`, `khac` |
| `loai` | enum | LLM | `bat_buoc`, `dieu_kien_loai_tru`, `ky_thuat_cot_loi`, `khong_bat_buoc` (khớp cột Loại trong file gán nhãn) |
| `loai_tieu_chi` | enum | LLM | `co_ban`, `khong_co_ban`, `khong_ro` (theo HSMT; chỉ cho yêu cầu kỹ thuật) |
| `tieu_chi_tong_quat` | text | LLM | Nhóm tiêu chí tổng quát trong Mục 3 Chương III mà dòng thuộc về |
| `phan_lo` | text | LLM | Mã phần (`PP...`) hoặc tên phần; null nếu áp chung cả gói |
| `hang_muc` | text | LLM | Thiết bị/thành phần: "Máy X-quang di động > Bộ chuẩn trực" |
| `tai_lieu_yeu_cau[]` | text[] | LLM | Tài liệu phải nộp để chứng minh (catalogue, CO, CQ, số lưu hành...) |
| `thoi_diem_ap_dung` | text | LLM | Ví dụ "tại thời điểm đóng thầu" (hay bị bỏ sót, xem ví dụ trong file gán nhãn) |
| `do_tin_cay` | số 0–1 | LLM | Chỉ tham khảo, chưa dùng để lọc |
| `trang_thai_quote` | enum | code | `khop` (≥ 0,95), `khop_mo` (lưu điểm), `khong_khop` → `needs_review` |
| `quote_offset` | int[2] | code | Vị trí ký tự trong khối |
| `trang_thai_bang_chung` | enum | code | `du`, `thieu`, `mo_ho`, `can_xem` (bỏ `ocr_thap` khỏi MVP) |
| `needs_review` | bool | code | Mặc định true cho đến khi người duyệt xác nhận |
| `nguon_dong` | enum | người/code | `llm`, `llm_da_sua`, `nguoi_them`, `llm_sai` (cho golden set) |

## 3. Thông số (`thong_so`)

| Trường | Kiểu | Ai điền | Ghi chú |
|---|---|---|---|
| `id`, `yeu_cau_id` | text | code | Một yêu cầu kỹ thuật có thể có 0..n thông số |
| `tham_so` | text | LLM | Tên như HSMT viết |
| `tham_so_chuan` | text | code | Tên chuẩn hóa (bảng bí danh, giai đoạn 2) |
| `toan_tu` | enum | LLM | `=`, `>=`, `<=`, `>`, `<`, `trong_khoang`, `bao_phu`, `co`, `khong`, `thuoc_danh_sach` |
| `gia_tri`, `gia_tri_min`, `gia_tri_max` | text, số, số | LLM / code | `gia_tri` nguyên văn; min/max do code tách khi là số |
| `don_vi`, `don_vi_chuan` | text | LLM / code | Code chuẩn hóa bằng `pint` + bảng đơn vị y tế |
| `dieu_kien_do` | text | LLM | Null nếu HSMT không ghi; không tự đoán |
| `quote`, `block_id` | text | LLM | Như yêu cầu |

## 4. Cờ pháp lý (`co_phap_ly`)

| Trường | Kiểu | Ai điền | Ghi chú |
|---|---|---|---|
| `id`, `yeu_cau_id` hoặc `block_id` | text | code/LLM | |
| `loai_co` | enum | LLM/luật | `nhan_hieu_cu_the`, `xuat_xu_cu_the`, `tuong_duong_thieu_noi_ham`, `giay_phep_ban_hang`, `mua_them_thieu_so_luong`, `phuong_phap_bi_loai`, `vuot_30_chap_nhan_duoc`, `khac` |
| `muc_do` | enum | luật | `chan`, `can_xem`, `tham_khao` |
| `can_cu[]` | `{van_ban, dieu, khoan, trang_thai}` | `law_*` | Lấy từ `law_get_article`, không để LLM tự viết số Điều |
| `quote` | text | LLM | |
| `quyet_dinh` | enum | người | `giu_co`, `bo_co`, `chuyen_lam_ro` |

## 5. Dòng bảng đáp ứng (`dong_dap_ung`)

| Trường | Giai đoạn | Ghi chú |
|---|---|---|
| `stt_hsmt`, `yeu_cau_id`, `tieu_chi_tong_quat`, `loai_tieu_chi` | 1 | Lấy từ yêu cầu; câu chữ HSMT giữ nguyên |
| `gia_tri_yeu_cau` | 1 | Từ thông số |
| `gia_tri_chao`, `hang`, `model` | 2 | |
| `bang_chung[]` | 2 | `{file, trang, sha256}`; trống thì `trang_thai_bang_chung = thieu`, ghi "chưa có bằng chứng" |
| `vi_tri_hsdt` | 3 | |
| `ket_qua` | 2 (code) | `dap_ung`, `khong_dap_ung`, `chap_nhan_duoc`, `khong_ap_dung` (bắt buộc lý do), `can_lam_ro` |
| `co[]` | 2 | `vuot_yeu_cau`, `tuong_duong`, `dieu_kien_do_khac`, `bang_chung_gian_tiep`, `can_xac_nhan_ky_thuat` |
| `ghi_chu` | 1–3 | |

Tổng hợp lên tiêu chí tổng quát và kiểm giới hạn 30% "chấp nhận được" do code làm.

## 6. Thông tin gói (một dòng mỗi HSMT)

`ma_tbmt`, `chu_dau_tu`, `ten_goi`, `hinh_thuc`, `phuong_thuc`, `phuong_phap_gia` (`gia_thap_nhat` / `gia_danh_gia`), `danh_gia_ky_thuat` (`dat_khong_dat` / `cham_diem` → ngoài phạm vi MVP), `loai_hop_dong`, `thoi_gian_thuc_hien`, `thoi_diem_dong_thau`, `hieu_luc_hsdt_ngay`, `phan[]` (`{ma_phan, ten, gia_tri_bao_dam_du_thau}`).

## Cần bạn quyết

1. Danh sách `nhom` và `loai` ở mục 2 đã đủ chưa? Bạn hay chia yêu cầu theo nhóm nào khi làm tay?
2. Bảng đáp ứng xuất theo mẫu trong HSMT nếu có (ví dụ IB2600622367 có mẫu "Đáp ứng yêu cầu chung / cấu hình / kỹ thuật"). Khi HSMT không có mẫu, bạn muốn cột như mục 5 hay theo mẫu riêng của công ty?
3. Dòng cấu hình (spec 3.4.1.5) để sang giai đoạn 2, chưa đưa vào v0.1. Đồng ý không?
