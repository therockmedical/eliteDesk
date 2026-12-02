---
name: bid-assistant
description: Hỗ trợ nhà thầu thiết bị y tế đọc HSMT, lập bảng yêu cầu, bảng thông số và bảng đáp ứng nháp có trích dẫn nguồn. Dùng khi người dùng đưa HSMT (E-HSMT) gói thiết bị y tế đấu thầu qua mạng.
---

# bid-assistant (khung, chưa có quy trình)

Quy tắc bắt buộc: xem `CLAUDE.md` ở gốc repo. Mọi đầu ra là bản dự thảo; không tự nộp, không tự ký HSDT.

Việc cần LLM (đọc HSMT, trích yêu cầu) chạy ngay trong phiên Claude Code; công cụ MCP `sidecar-doc` làm phần tất định.

- Tải E-HSMT từ muasamcong: `references/tai-hsmt.md` (người dùng tự đăng nhập; `msc_hsmt_import` nhận file).
- Quy trình `hsmt-analyze` sẽ được viết ở hạng mục 1.12 của plan.
