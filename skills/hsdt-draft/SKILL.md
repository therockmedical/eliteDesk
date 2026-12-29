---
name: hsdt-draft
description: Lập E-HSDT bản nháp cho gói đã phân tích HSMT và đã có bảng đáp ứng; gồm danh sách tài liệu còn thiếu, ma trận yêu cầu và bằng chứng, dữ liệu nhập webform, thuyết minh kỹ thuật và thư mục gói nộp đã kiểm. Dùng khi người dùng muốn lập HSDT, làm hồ sơ dự thầu, hoặc hỏi còn thiếu giấy tờ gì để nộp.
---

# hsdt-draft

Gọi: `/hsdt-draft <mã IB>`. Quy tắc bắt buộc ở `CLAUDE.md`. Đầu ra là bản dự thảo. **Không upload, không nộp, không ký số**:
người dùng tự làm trên muasamcong. Giá dự thầu do người dùng quyết định, không gợi ý số.

Cần có trước: kết quả trích (`hsmt-analyze`) và `<IB>-<phần>-chao-nhap.json` của từng phần dự thầu (`tskt-dap-ung`). Hồ sơ
công ty hay tài liệu hãng chưa đủ thì **vẫn làm tiếp**: để trống, code tự đưa vào danh sách cần bổ sung.

1. **Đọc HSMT** (từ `_parsed/blocks.jsonl`): E-CDNT 10.8 và phần hướng dẫn trình bày hồ sơ ở Chương III (danh mục, cách chia
   thư mục, cách đặt tên file), các mẫu riêng của chủ đầu tư ở Chương V, webform ở Chương IV. Đọc `ket_qua.json` để lấy mã
   yêu cầu.
2. **Bóc tách và đọc từng giấy tờ đang có** trước khi khai:
   - Chạy `cap_boc_tach` / `bid boc-tach <file hoặc thư mục>...`. Trang có lớp chữ được lấy sẵn vào `tr-<N>.md`. Trang scan
     thành ảnh trong `can_doc`: mở từng ảnh, chép vào `tr-<N>.md` cùng thư mục. Chép nguyên văn cả số, dấu, bảng (bảng
     Markdown); chỗ mờ ghi `[Không đọc được]`, không đoán; chữ ký, con dấu chỉ ghi `[có chữ ký]`, `[có dấu]`. Chạy lại lệnh
     đến khi `con_phai_doc` bằng 0. Gặp `[ký hiệu?]` (≤, °, µ... mà file không cho đọc ra) thì xem lại trang gốc.
   - Kiểm: đúng tên máy, đúng phiên bản chào, còn hiệu lực, đủ trang. Thông tin quan trọng (số giấy, ngày cấp, ngày hết hạn,
     chủ sở hữu, chủng loại) khai vào `trich` của file để code kiểm lại câu.
   - **Hồ sơ nhân sự** (bằng cấp, CCCD, lý lịch) là dữ liệu cá nhân: để riêng thư mục, không bóc chung, không mở vào phiên khi
     chưa ẩn danh, không ghi tên người vào kế hoạch.
   - **Số lưu hành:** `med_luu_hanh_chuan_bi` / `bid luu-hanh chuan-bi data/phap-ly/<IB>-so-luu-hanh.json <chao-nhap.json>...`,
     điền phiếu theo `references/so-luu-hanh-uu-dai.md`, rồi `med_luu_hanh_kiem` / `bid luu-hanh kiem`. Khai phiếu vào
     `luu_hanh` của kế hoạch: điểm chặn tự vào `chua_duoc_nop`.
3. **Viết kế hoạch** `data/hsdt/<IB>/ke-hoach.json`. Mọi đường dẫn tính từ thư mục chứa file này:

   ```json
   {"ma_tbmt": "", "toi_da_mb": null, "boc_tach": "../../boc-tach",
    "luu_hanh": "<phiếu số lưu hành, bỏ nếu chưa có>",
    "nha_thau": {"<tiêu đề cột trong mẫu kê khai của HSMT>": "<giá trị người dùng cung cấp>"},
    "phan": {"<mã phần>": {"chao": "../../cau-hinh/<IB>/<IB>-<phần>-chao-nhap.json",
                            "mau_10b": {"nhan_hieu": "", "nam_san_xuat": "", "can_xem": ""}}},
    "tai_lieu": [
      {"ma": "I.3", "ten": "", "loai": "tu_cach_hop_le", "thu_muc": "Phan I - Nang luc/3. ...", "phan": "<bỏ nếu cả gói>",
       "yeu_cau": ["YC-0008"], "nguoi_cap": "", "con_thieu": "", "gia_dinh": "", "han": "Trước đóng thầu",
       "file": [{"nguon": "../../ho-so/...pdf", "ten_nop": "<bỏ nếu giữ tên>",
                 "trich": [{"truong": "Số lưu hành", "gia_tri": "", "trang": 1, "quote": "<câu nguyên văn>"}]}],
       "ban_nhap": false},
      {"ma": "W.12", "ten": "Mẫu 12.1", "loai": "don_va_gia", "thu_muc": "", "yeu_cau": [], "webform": true}],
    "webform": [{"mau": "02A", "o": "Hiệu lực E-HSDT", "gia_tri": "150 ngày", "block_id": "WF:38.5", "ghi_chu": ""}],
    "khong_ap_dung": [{"yeu_cau": ["YC-0042"], "ly_do": ""}],
    "bien_phap": [{"tieu_de": "", "phan": "<bỏ nếu chung>", "doan": [""]}]}
   ```

   - `loai`: `tu_cach_hop_le`, `hop_dong_tuong_tu`, `nang_luc_san_xuat`, `tai_chinh`, `thue`, `nhan_su`, `thiet_bi`,
     `hang_hoa`, `ky_thuat`, `bao_dam_du_thau`, `don_va_gia`. Code suy ra "khắc phục được qua làm rõ?" theo Điều 30 NĐ
     214/2025. HSMT có quy định riêng (giấy phép bán hàng, cam kết bảo hành) thì thêm `"lam_ro": {"noi_dung", "block_id"}`.
   - `file` bỏ trống khi chưa có. **Không khai file không tồn tại, không thay bằng file của máy khác.** `con_thieu`: thiếu gì,
     vì sao file đang có chưa đủ. Người dùng bảo "coi như đủ" thì ghi vào `gia_dinh` kèm ngày; trạng thái vẫn là còn thiếu.
   - `trich`: code so câu với bản bóc tách, ghi ở sheet `Thong_tin_giay_to`. Trang scan khớp vẫn là "người kiểm lại", vì
     bản chữ do chính phiên này chép.
   - `mau`: file code tự sinh. Mẫu trong file Word của HSMT: `{"tu": "<block_id đầu>", "den": "<block_id cuối>",
     "dang": "xlsx" hoặc "docx", "ten": "Mau 21A"}`. Thuyết minh của một phần: `{"dang": "thuyet_minh", "ten": ""}`.
   - Tên file catalogue phải trùng tên mà bảng đáp ứng dẫn; code báo tên nào chưa có trong gói.
   - `webform`: số lấy từ HSMT phải có `block_id`. Ô của nhà thầu (giá, thời điểm đóng thầu) để `gia_tri` trống.
   - `bien_phap`: đoạn văn về giao hàng, lắp đặt, chạy thử, đào tạo. Không tự thêm con số, tên người, tên đơn vị: ghi
     `[cần điền]`. Lời hứa vượt HSMT phải do người dùng quyết.
   - Mọi yêu cầu phải nằm trong một `tai_lieu` hoặc `khong_ap_dung` kèm lý do. Trừ yêu cầu kỹ thuật (lấy từ bảng đáp ứng)
     và điều kiện hợp đồng (code tự xếp).
4. **Chạy** `msc_hsdt_prepare` / `bid hsdt lap HSMT-HSDT/<IB> data/hsdt/<IB>/ke-hoach.json`. Có `loi` thì sửa kế hoạch, chạy
   lại; `chua_xep` phải rỗng. Ghi ra `<IB>-HSDT-tong-hop.xlsx`, `mau/`, `goi-nop/`. Có tài liệu mới thì thêm vào kế hoạch rồi
   chạy lại, không sửa tay trong `goi-nop/` (code sẽ dừng để khỏi ghi đè).
   File Word: chỗ phải điền tô vàng, `(*)` là câu của hãng còn chờ duyệt. Code soát từng file (chỗ trống, dấu nháp, Track
   Changes, chú thích, khổ giấy, phông) và ghi vào `chua_duoc_nop`. Thông số chưa đủ bằng chứng chỉ ở sheet
   `Thong_so_can_xu_ly`, không viết vào thuyết minh.
   Ưu đãi và ΔG: `rules_uu_dai` / `bid uu-dai` (cách điền ở cùng tài liệu). Giá là thông tin mật: người dùng không muốn
   đưa giá thì xuất `bid uu-dai bang-gia <file.xlsx>` để họ tự gõ.
5. **Báo người dùng** theo sheet `Can_bo_sung`: việc không sửa được sau đóng thầu nói trước, rồi tới giấy xin hãng, rồi giấy
   của công ty. Nêu riêng chỗ có nguy cơ không đạt. Dẫn `chua_duoc_nop`, không nói hồ sơ đã sẵn sàng khi danh sách còn dòng.
6. **Trước khi nộp:** người dùng thay bản nháp bằng bản đã ký, chạy lại bước 4, rồi `msc_hsdt_kiem` / `bid hsdt kiem
   data/hsdt/<IB>/goi-nop` (`word_can_sua` phải rỗng). Sạch thì người dùng tự tải lên và ký.
