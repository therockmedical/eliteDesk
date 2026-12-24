# Kết quả LLM trích yêu cầu (HSMT công khai)

Mỗi mã IB một thư mục, `llm/<lô>.json` là đầu ra đã qua `bid extract-save` (schema v0.3; phiên bản prompt ghi trong từng file ở `phien_ban_prompt`).
Chỉ chứa dữ liệu rút từ E-HSMT công khai, không có HSDT hay dữ liệu nội bộ.

Dùng lại trên máy: chép `llm/` vào `HSMT-HSDT/<IB>/_parsed/extract/llm/` (sau `bid parse` và `bid extract-prepare`),
rồi chạy `bid extract-check HSMT-HSDT/<IB>`.
