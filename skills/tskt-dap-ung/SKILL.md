---
name: tskt-dap-ung
description: Dựng cấu hình chào và bảng thông số kỹ thuật đáp ứng bản nháp cho một phần/lô, mỗi dòng kèm giá trị chào, câu trích từ tài liệu hãng và trạng thái bằng chứng. Dùng khi người dùng muốn chào một model cho gói đã phân tích HSMT.
---

# tskt-dap-ung

Gọi: `/tskt-dap-ung <mã IB> <mã phần> <mã model>`. Quy tắc bắt buộc ở `CLAUDE.md`. Đầu ra là bản dự thảo; **không tự
khóa cấu hình**, người dùng duyệt rồi mới chạy `bid cau-hinh-khoa`.

Cần có trước: kết quả trích của gói (`hsmt-analyze`), cấu hình chuẩn hãng đã khóa và tài liệu hãng đã nạp (`bid doan nap`).
Thiếu thì báo người dùng và dừng. Kho có nhiều model hợp thì hỏi người dùng chọn model nào.

1. **Lập phiếu:** `med_chao_chuan_bi` / `bid chao chuan-bi HSMT-HSDT/<IB> <phần> "<model>"`. Đọc trọn file `phieu`:
   `yeu_cau` (mỗi thông số một `id`), `cau_hinh_chuan`, `tai_lieu`.
2. **Tìm câu trích** cho từng yêu cầu `ky_thuat`, `yeu_cau_chung` bằng `med_tim_doan` / `bid doan tim` (từ khóa tiếng
   Anh nếu tài liệu tiếng Anh). Chỉ dùng câu có thật trong kết quả tìm.
3. **Viết đề xuất** `data/cau-hinh/<IB>/<phần>-de-xuat.json`, chép `ma_phan`, `ma_model`, `dau_van_tay` từ phiếu:

   ```json
   {"ma_phan": "", "ma_model": "", "dau_van_tay": "",
    "chon": [{"id": "", "yeu_cau": ["YC-0001"], "ma": ["mã chọn nếu dòng gộp nhiều mã"], "ghi_chu": "", "can_xem": false}],
    "bo": [{"id": "", "ly_do": ""}],
    "mua_ngoai": [{"ten": "", "yeu_cau": [], "thong_so": [], "phu_thuoc_may": false, "ly_do": "", "ghi_chu": ""}],
    "thong_so": [{"yeu_cau": "YC-0002", "gia_tri": "", "don_vi": "", "dieu_kien_do": "",
                  "bang_chung": [{"file": "", "trang": 1, "quote": ""}], "ncc": "", "ghi_chu": "", "can_xem": false}],
    "cam_ket": ["YC-0003"]}
   ```

   - `chon`/`bo`: mọi dòng chuẩn hãng phải được xét; bỏ thì ghi `ly_do`. Gắn `yeu_cau` với dòng danh mục của HSMT. Tùy
     chọn cần để đạt một thông số thì chọn thêm. Không ghi số lượng: code lấy từ HSMT.
   - `mua_ngoai`: món HSMT đòi mà hãng không có. Thường tự mua bù được, không phải không đạt. Món chỉ chạy với máy của
     một hãng (pin rời của tấm nhận ảnh, phần mềm riêng) thì đặt `phu_thuoc_may` và ghi `ly_do`, vì có thể HSMT cài
     theo hãng khác. `thong_so` là các yêu cầu kỹ thuật của chính món đó (RAM của laptop).
   - `thong_so.gia_tri`: số chép từ câu trích, chữ thì dịch sang từ HSMT dùng. Yêu cầu "tối đa"/"tối thiểu" thì ghi đầu
     dải tương ứng. Hãng ghi điều kiện đo thì chép vào `dieu_kien_do`. Tài liệu không có thì để `gia_tri` và
     `bang_chung` trống, `ghi_chu` nói đã tìm gì. Chỉ có báo giá thì điền `ncc`.
   - Còn điểm ngờ (dải hiển thị khác dải đo, đúng ngưỡng khi không gắn tùy chọn...) thì `can_xem: true` kèm `ghi_chu`.
   - `cam_ket`: yêu cầu chung đáp ứng bằng cam kết (năm sản xuất, mới 100%). Dịch vụ, bảo hành tự vào nhóm này.
4. **Dựng bảng:** `med_chao_dung` / `bid chao dung HSMT-HSDT/<IB> <đề xuất.json>`. Có `loi` thì sửa đề xuất, chạy lại.
   Dòng "câu trích không có trên trang đã dẫn" thì tìm lại câu, không sửa câu cho khớp ý.
5. **Báo người dùng** từ sheet `Can_xem`: dòng không đạt, món phụ thuộc máy, dòng cần làm rõ, dòng thiếu bằng chứng,
   cảnh báo ở cột Cờ, khác biệt với bản khóa cũ. Nói rõ luật phụ thuộc và bộ ca so thông số còn là bản nháp nếu chưa duyệt.
