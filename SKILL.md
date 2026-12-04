---
name: bid-assistant
description: Hỗ trợ nhà thầu thiết bị y tế đọc HSMT, lập bảng yêu cầu, bảng thông số và bảng đáp ứng nháp có trích dẫn nguồn. Dùng khi người dùng đưa HSMT (E-HSMT) gói thiết bị y tế đấu thầu qua mạng.
---

# bid-assistant

Quy tắc bắt buộc: xem `CLAUDE.md` ở gốc repo. Mọi đầu ra là bản dự thảo; không tự nộp, không tự ký HSDT.

Việc cần LLM (đọc HSMT, trích yêu cầu) chạy ngay trong phiên Claude Code; công cụ MCP `sidecar-doc` làm phần tất định.

- Tra cứu TBMT, biên bản mở thầu, kết quả, giá trên muasamcong: `references/tra-cuu-muasamcong.md` (trình duyệt, trang công khai; `msc_luu_tra_cuu` lưu kèm URL + thời điểm).
- Tải E-HSMT: `references/tai-hsmt.md` (`msc_hsmt_import` nhận file).
- Trích yêu cầu HSMT thành checklist, bảng thông số, cờ và bảng đáp ứng nháp: `references/trich-yeu-cau.md` (`hsmt_parse` → `hsmt_extract_prepare` → đọc từng lô, `hsmt_extract_save` → `hsmt_extract_check`).
- Đọc trọn một HSMT bằng một lệnh: skill `hsmt-analyze` (`.claude/skills/hsmt-analyze/SKILL.md`), kết quả có trang tóm tắt `TOM_TAT.html`.
