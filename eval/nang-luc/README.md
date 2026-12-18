# Bảng kê năng lực mẫu (đo 1.9/1.10)

`bang-ke-mau-jvc.xlsx`: dữ liệu **công khai** của một nhà thầu TBYT niêm yết, chỉ để chạy thử rules engine năng lực;
không phải của công ty, không dùng cho hồ sơ thật. Nguồn ghi ở sheet `DU_LIEU_TAM`:

- Tài chính 2023–2025: báo cáo thường niên / tin BCTC công khai.
- Mẫu 05A: 5 hợp đồng lấy từ CSDL "Thông tin về kết quả thực hiện hợp đồng của nhà thầu" trên muasamcong
  (trang công khai, tra theo tên nhà thầu, 18/12/2026); giá trị = giá hợp đồng sau thuế.
- Mẫu 07: lựa chọn "không có hoặc có 01 HĐ không hoàn thành" là giả định để chạy thử.

Chạy trên mọi gói đã parse:

```bash
bid init-db /tmp/nlkn.sqlite3
bid nang-luc-nhap --db /tmp/nlkn.sqlite3 eval/nang-luc/bang-ke-mau-jvc.xlsx
python eval/nlkn_bang.py HSMT-HSDT --db /tmp/nlkn.sqlite3 --out HSMT-HSDT/NLKN_tu_kiem.xlsx
```
