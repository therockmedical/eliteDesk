---
name: bid-assistant
description: Hỗ trợ nhà thầu thiết bị y tế đọc HSMT, lập bảng yêu cầu, bảng thông số và bảng đáp ứng nháp có trích dẫn nguồn. Dùng khi người dùng đưa HSMT (E-HSMT) gói thiết bị y tế đấu thầu qua mạng.
---

# bid-assistant

Quy tắc bắt buộc: xem `CLAUDE.md` ở gốc plugin. Mọi đầu ra là bản dự thảo; không tự nộp, không tự ký HSDT.

Đường dẫn `references/...`, `CLAUDE.md` tính từ **gốc plugin** (hai cấp trên thư mục skill này), không phải thư mục
đang mở. Dữ liệu (`HSMT-HSDT/`, `data/`) nằm ở thư mục `BID_HOME`; gọi `bid_status` trước: còn `canh_bao` về
`BID_HOME` hay law-wiki thì báo người dùng rồi mới làm tiếp.

Việc cần LLM (đọc HSMT, trích yêu cầu) chạy ngay trong phiên Claude Code; công cụ MCP `sidecar-doc` làm phần tất định.

- Tra cứu TBMT, biên bản mở thầu, kết quả, giá trên muasamcong: `references/tra-cuu-muasamcong.md` (trình duyệt, trang công khai; `msc_luu_tra_cuu` lưu kèm URL + thời điểm).
- Tải E-HSMT: `references/tai-hsmt.md` (`msc_hsmt_import` nhận file).
- Trích yêu cầu HSMT thành checklist, bảng thông số, cờ và bảng đáp ứng nháp: `references/trich-yeu-cau.md` (`hsmt_parse` → `hsmt_extract_prepare` → đọc từng lô, `hsmt_extract_save` → `hsmt_extract_check`).
- Đọc trọn một HSMT bằng một lệnh: skill `hsmt-analyze` (`skills/hsmt-analyze/SKILL.md`), kết quả có trang tóm tắt `TOM_TAT.html`.
- Dựng cấu hình chào và bảng đáp ứng cho một phần: skill `tskt-dap-ung` (`skills/tskt-dap-ung/SKILL.md`).
- Lập HSDT bản nháp, danh sách tài liệu còn thiếu và gói nộp: skill `hsdt-draft` (`skills/hsdt-draft/SKILL.md`).
