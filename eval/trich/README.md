# Kết quả LLM trích yêu cầu (HSMT công khai)

Mỗi mã IB một thư mục, `llm/<lô>.json` là đầu ra đã qua `bid extract-save` (schema v0.3, prompt `trich-yeu-cau/v8` cho 12 gói golden + IB2600622118, trích lại 22/12/2026; IB2600613384 còn bản v2).
Chỉ chứa dữ liệu rút từ E-HSMT công khai, không có HSDT hay dữ liệu nội bộ.

Dùng lại trên máy: chép `llm/` vào `HSMT-HSDT/<IB>/_parsed/extract/llm/` (sau `bid parse` và `bid extract-prepare`),
rồi chạy `bid extract-check HSMT-HSDT/<IB>`.
