# Schema dữ liệu — v0.2 (hạng mục 0.9)

01/12/2026 · đã chốt 3 câu hỏi của v0.1

Kèm theo: `hsmt_extract.schema.json` (JSON mà LLM phải trả về; 02/12/2026 lên v0.3: thêm `lo`, `phien_ban_prompt`, `model` ở gốc, `yeu_cau.hinh_thuc_nop`, `thong_so.block_id` cho bước trích theo lô 1.2), `bid.sql` (bảng SQLite, cũng là `bid_core/schema.sql`).

## Đã chốt (01/12/2026)

1. **Nhóm yêu cầu khớp quy chuẩn bóc tách** `project-docs/boc-tach-hsmt/HUONG-DAN-CHIA-NHO-CHUAN-HOA-EHSMT.md`:
   - Mỗi yêu cầu ghi **chunk nguồn** (6 chunk của `split_ehsmt.py`): `01_e_bdl`, `02_nang_luc_kinh_nghiem`, `03_pham_vi_va_tieu_chuan`, `04_chuong_v_yeu_cau_chung`, `05_chuong_v_tskt`, `06_e_dkct`.
   - Mỗi yêu cầu ghi **tầng checklist**: A nộp trước đóng thầu, B đối chiếu tài liệu và ký hợp đồng, C lỗi loại thẳng.
   - **Nhóm**: hợp lệ, năng lực kinh nghiệm, bảo đảm dự thầu, phạm vi cung cấp, tiêu chuẩn đánh giá (Mục 3, 4 Chương III), yêu cầu chung, cấu hình, kỹ thuật, dịch vụ và bảo hành, hồ sơ nộp (biểu mẫu, quy cách file), hợp đồng, khác. Thêm **nhóm phụ / bộ phận** (Nguồn phát tia, Tấm nhận ảnh...).
   - Thông số ghi **nhóm yêu cầu Chương V** (chung / cấu hình / kỹ thuật / dịch vụ và bảo hành), **bộ phận** và **mã phần**.
   - Cờ có thêm **nhóm kiểm toán** (8 bộ lọc của quy chuẩn), **ưu tiên** (high / medium / info) và **nội dung dự kiến hỏi làm rõ**.
   - Bảng mới `checklist_nop_thau` (tầng, webform / scan / đối chiếu / cam kết, người phụ trách, trạng thái, hạn).
2. **Mẫu bảng đáp ứng**: HSMT có mẫu (ví dụ Mẫu 21C) thì xuất đúng mẫu đó. Không có mẫu thì xuất `TSKT_SO_SANH.xlsx` theo quy chuẩn bóc tách: 3 sheet `Checklist_NopThau`, `Audit_LamRo_HSMT`, `TSKT_SoSanh` (12 cột: mã phần, tên phần, nhóm yêu cầu, nhóm phụ, tên thông số, toán tử, giá trị, đơn vị, nguyên văn, nguồn, đề xuất chào, đánh giá). Cột "đánh giá" dùng thang Đạt / Chấp nhận được / Không đạt, cộng thêm "Cần làm rõ" và "Không áp dụng (ghi lý do)".
3. **Bảng cấu hình làm luôn**: thêm bảng `dong_cau_hinh` (spec 3.4.1.5): cây cấu hình theo giai đoạn chuẩn hãng / yêu cầu / chào / hợp đồng, hãng, model, xuất xứ, số lưu hành, phân loại A–D, thông số, bằng chứng, liên kết tới dòng yêu cầu HSMT; **khóa bằng mã băm**, đã khóa thì không sửa được (phải tạo phiên bản mới).

## Bất biến được kiểm bằng code (có test)

- `quote` không khớp thì bắt buộc `needs_review`.
- Dòng đáp ứng "Không áp dụng" phải có lý do.
- Nhật ký chỉ ghi thêm.
- Cấu hình đã khóa không sửa được.

## Nguồn bằng chứng (bổ sung 01/12/2026)

Mỗi phần tử `bang_chung` có `loai_nguon`: `phap_ly` (giấy lưu hành, CO/CQ, chứng chỉ) > `hang` (catalogue, datasheet, HDSD) > `ncc_tu_soan` (báo giá, bảng tự soạn). Dòng chỉ có `ncc_tu_soan` thì trạng thái bằng chứng là chưa đủ. Nguồn tải từ mạng ghi `url` và `ngay_tai`. Hai nguồn lệch nhau thì gắn cờ cần xem (spec 3.4.1.2).

## Lớp dữ liệu (giữ như v0.1)

Tài liệu và khối (`block_id`) → yêu cầu (có `quote`) → thông số → cờ pháp lý → dòng bảng đáp ứng; thêm checklist và cấu hình. LLM không điền trạng thái `quote`, trạng thái bằng chứng, kết quả đáp ứng.

## Lưu ý về căn cứ pháp lý trong quy chuẩn bóc tách

Quy chuẩn và script ghi nhiều căn cứ (Điều 44 Luật Đấu thầu, Điều 26–28 TT 79/2025, Điều 6 TT 134/2026...). Khi đưa thành luật cờ (hạng mục 1.7), mỗi căn cứ phải được `law_get_article` đối chiếu nguyên văn và trạng thái hiệu lực trước khi hiện cho người dùng.
