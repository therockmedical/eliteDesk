---
name: hsmt-analyze
description: Đọc trọn một E-HSMT thiết bị y tế bằng một lệnh: parse, trích yêu cầu từng lô, kiểm quote/độ phủ/cờ có căn cứ, xuất bảng đáp ứng nháp và trang tóm tắt. Dùng khi người dùng đưa mã IB hoặc thư mục HSMT-HSDT/<IB> và muốn phân tích HSMT.
---

# hsmt-analyze

Gọi: `/bid-assistant:hsmt-analyze <mã IB hoặc HSMT-HSDT/<IB>>`. Quy tắc bắt buộc ở `CLAUDE.md`; cách trích từng lô ở
`references/trich-yeu-cau.md` (đọc trước khi trích). Mọi đầu ra là bản dự thảo.

Dùng MCP `sidecar-doc` nếu có (`hsmt_*`), không thì CLI `bid` tương ứng. Đường dẫn `references/...`, `eval/...` tính từ
gốc plugin (hai cấp trên thư mục skill này); `HSMT-HSDT/<IB>` tính từ `BID_HOME`.

0. **Kiểm môi trường:** `bid_status` / `bid status`. Có `canh_bao` (chưa đặt `BID_HOME`, không thấy law-wiki) thì báo người dùng và
   dừng, vì kết quả sẽ ghi sai chỗ hoặc cờ thiếu căn cứ.

1. **Có HSMT chưa.** Thư mục `HSMT-HSDT/<IB>/` phải có PDF E-HSMT (và Excel/zip nếu có). Chưa có thì tải theo
   `references/tai-hsmt.md` (người dùng tự đăng nhập/xử lý reCAPTCHA nếu gặp), nhận file bằng `msc_hsmt_import`.
2. **Parse:** `hsmt_parse` / `bid parse HSMT-HSDT/<IB>`. Cảnh báo "cần OCR" thì dừng, báo người dùng (MVP chưa
   làm OCR HSMT).
3. **Chia lô:** `hsmt_extract_prepare` / `bid extract-prepare`. `pham_vi_mvp = ngoai_pham_vi` (chấm điểm kỹ thuật,
   không phải một giai đoạn một túi) thì báo và hỏi có làm tiếp không.
4. **Trích từng lô** chưa có kết quả trong `_parsed/extract/llm/` (gói golden có sẵn ở `eval/trich/<IB>/llm/`:
   chép sang thay vì trích lại, trừ khi người dùng yêu cầu trích lại). Đọc **trọn** file lô, trích theo
   `references/trich-yeu-cau.md`, lưu bằng `hsmt_extract_save` / `bid extract-save`. Quote không khớp thì sửa đúng
   nguyên văn rồi lưu lại. Không xem golden hay kết quả cũ trước khi trích (giữ đo độc lập).
   Không có MCP thì ghi kết quả mỗi lô ra một file JSON (theo schema trong `references/trich-yeu-cau.md`) rồi
   `bid extract-save HSMT-HSDT/<IB> <mã lô> <file.json>`.
5. **Kiểm và xuất:** `hsmt_extract_check` / `bid extract-check`. Phải còn `lo_chua_co_ket_qua = []` và
   `quote_khong_khop_ma_khong_needs_review = 0`; không thì quay lại bước 4.
6. **HSMT sửa đổi (nếu có bản cũ ở `HSMT-HSDT/<IB>/_ban_<số>/`):** `hsmt_sua_doi` /
   `bid sua-doi HSMT-HSDT/<IB> --cu HSMT-HSDT/<IB>/_ban_<số>`; báo khối đổi và yêu cầu cần xem lại (`sua_doi.md`).
7. **Golden (nếu có):** `python eval/run.py HSMT-HSDT/<IB> --golden project-docs/golden/<IB>-gan-nhan.xlsx`.
8. **Quyết định đã ghi:** cột I sheet `Can_xem` có nội dung thì `hsmt_duyet_nhap` / `bid duyet-nhap`.
9. **Báo người dùng** ngắn: phương pháp đánh giá, số yêu cầu/thông số, quote khớp, số dòng `Can_xem`, cờ cần xem
   và cờ chưa kiểm căn cứ, checklist A/B/C. Đưa `_parsed/extract/TOM_TAT.html` (trang tóm tắt; đăng làm artifact
   nếu người dùng muốn xem trên web, vì HSMT là tài liệu công khai) và `TSKT_SO_SANH.xlsx` (bảng làm việc).

Không làm: không gửi hồ sơ năng lực/HSDT lên đâu, không kết luận đạt/không đạt, không tự nộp/ký.
