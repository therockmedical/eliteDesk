"""Rules engine năng lực, kinh nghiệm (hạng mục 1.10, phần lọc sơ bộ Luồng 0 / spec 16.4).

So số liệu kho năng lực (1.9) với ngưỡng Bảng số 01 đọc từ HSMT. Mọi phép so do code; kết quả mỗi tiêu chí:
`dat` / `khong_dat` / `thieu_du_lieu` / `can_xem` (cam kết, việc code không kiểm được). Đây là tự kiểm của nhà thầu,
không phải kết luận của tổ chuyên gia; không kết luận bỏ thầu. Viết thẳng bằng Python thay vì JSONLogic/CEL như plan
gợi ý: 5 tiêu chí cố định của mẫu, chưa cần ngôn ngữ luật riêng.
"""

from __future__ import annotations

import re
from pathlib import Path

CAN_CU = [{"van_ban": "TT 79/2025/TT-BTC", "mau": "4A", "muc": "Chương III Mục 2.1 Bảng số 01"}]


def _kq(tieu_chi, ten, ket_qua, chi_tiet, nguong=None, so_lieu=None, luu_y=None) -> dict:
    return {"tieu_chi": tieu_chi, "ten": ten, "ket_qua": ket_qua, "chi_tiet": chi_tiet,
            "nguong": nguong, "so_lieu": so_lieu, "luu_y": luu_y}


def _vnd(x) -> str:
    return f"{x:,.0f}".replace(",", ".") + " VND"


def _khong_ht(ng, kho) -> dict:
    n = ng.get("khong_hoan_thanh")
    if not n:
        return _kq("1", "Lịch sử không hoàn thành hợp đồng", "thieu_du_lieu", "Không đọc được ngưỡng trong HSMT")
    khai = (kho.get("hd_khong_ht_khai") or "").strip()
    dem = [h for h in kho["hd_khong_ht"] if h.get("nam") and h["nam"] >= n["tu_nam"]]
    if not khai and not kho["hd_khong_ht"]:
        return _kq("1", "Lịch sử không hoàn thành hợp đồng", "thieu_du_lieu",
                   "Mẫu 07 chưa chọn kê khai, chưa có dòng nào", n)
    m = re.match(r"có từ\s+(\d+)", khai, re.IGNORECASE)
    khai_tu = int(m[1]) if m else 0  # "Có từ 02 HĐ trở lên không hoàn thành..."
    thieu_nam = [h for h in kho["hd_khong_ht"] if not h.get("nam")]
    ct = f"{len(dem)} hợp đồng không hoàn thành từ {n['tu_nam']} (ngưỡng: dưới {n['toi_da_duoi']})"
    if thieu_nam:
        ct += f"; {len(thieu_nam)} dòng Mẫu 07 không đọc được năm"
    if khai_tu >= n["toi_da_duoi"] or len(dem) >= n["toi_da_duoi"]:
        kq = "khong_dat"
    elif len(dem) + len(thieu_nam) >= n["toi_da_duoi"] or len(dem) < khai_tu:  # chưa đủ để kết luận
        kq = "thieu_du_lieu"
    else:
        kq = "dat"
    return _kq("1", "Lịch sử không hoàn thành hợp đồng", kq, ct, n, dem + thieu_nam)


def _tai_san_rong(kho) -> dict:
    tc = sorted((t for t in kho["tai_chinh"] if t.get("tong_tai_san") is not None and t.get("tong_no") is not None),
                key=lambda t: t["nam"])
    if not tc:
        return _kq("3.1", "Giá trị tài sản ròng năm gần nhất dương", "thieu_du_lieu", "Mẫu 08 chưa có tổng tài sản/tổng nợ")
    t = tc[-1]
    rong = t["tong_tai_san"] - t["tong_no"]
    return _kq("3.1", "Giá trị tài sản ròng năm gần nhất dương", "dat" if rong > 0 else "khong_dat",
               f"Năm {t['nam']}: {_vnd(rong)}", None, t,
               "Năm gần nhất lấy theo bảng kê; cần xem đúng năm tài chính gần nhất so với thời điểm đóng thầu")


def _doanh_thu(ng, kho, phan) -> dict:
    ten = "Doanh thu bình quân hằng năm (không gồm VAT)"
    so_nam = (ng.get("so_nam_doanh_thu") or {}).get("gia_tri")
    if ng.get("dung_bang_x"):
        if not phan:
            return _kq("3.2", ten, "thieu_du_lieu", "Gói nhiều phần: chưa chọn phần dự thầu")
        thieu = [p for p in phan if p not in ng["theo_phan"]]
        if thieu:
            return _kq("3.2", ten, "thieu_du_lieu", f"Không đọc được Bảng X cho phần {', '.join(thieu)}")
        nguong = sum(ng["theo_phan"][p]["doanh_thu"]["gia_tri"] for p in phan)  # dự nhiều phần: cộng dồn
        nguon = [ng["theo_phan"][p]["doanh_thu"] for p in phan]
    else:
        d = ng.get("doanh_thu")
        if not d:
            return _kq("3.2", ten, "thieu_du_lieu", "Không đọc được mức doanh thu tối thiểu trong HSMT")
        nguong, nguon = d["gia_tri"], [d]
    if not so_nam:
        return _kq("3.2", ten, "thieu_du_lieu", "Không đọc được số năm tài chính trong HSMT", nguon)
    dt = sorted((t for t in kho["tai_chinh"] if t.get("doanh_thu") is not None), key=lambda t: t["nam"])[-so_nam:]
    if not dt:
        return _kq("3.2", ten, "thieu_du_lieu", "Mẫu 08 chưa có doanh thu", nguon)
    bq = sum(t["doanh_thu"] for t in dt) / len(dt)
    ct = f"Bình quân {len(dt)} năm ({', '.join(str(t['nam']) for t in dt)}): {_vnd(bq)}; tối thiểu {_vnd(nguong)}"
    if len(dt) < so_nam:  # chỉ nhà thầu mới thành lập mới được bình quân trên số năm có số liệu (ghi chú Mẫu 08)
        return _kq("3.2", ten, "thieu_du_lieu", f"Bảng kê có {len(dt)}/{so_nam} năm doanh thu. {ct}", nguon, dt,
                   "Nhà thầu thành lập chưa đủ số năm thì người duyệt xác nhận để tính trên số năm có số liệu")
    return _kq("3.2", ten, "dat" if bq >= nguong else "khong_dat", ct, nguon, dt)


def _hop_dong(ng, kho, phan_ma, quy_mo_ng, ngay_moc: str | None = None) -> dict:
    tc = "4" if phan_ma is None else f"4:{phan_ma}"
    ten = "Hợp đồng tương tự" + ("" if phan_ma is None else f" ({phan_ma})")
    tu = (ng.get("hop_dong_tu_nam") or {}).get("gia_tri")
    so = (ng.get("so_hop_dong") or {}).get("gia_tri")
    if not (tu and so and quy_mo_ng):
        return _kq(tc, ten, "thieu_du_lieu", "Không đọc được thời gian, số lượng hoặc quy mô HĐ tương tự trong HSMT")
    quy_mo = quy_mo_ng["gia_tri"]
    nguon = [ng["hop_dong_tu_nam"], ng["so_hop_dong"], quy_mo_ng]
    if not kho["hop_dong"]:
        return _kq(tc, ten, "thieu_du_lieu", "Mẫu 05A chưa kê hợp đồng nào", nguon)
    dat, thieu, sau_moc = [], [], []
    for h in kho["hop_dong"]:
        if str(h.get("tu_danh_gia") or "").strip().lower().startswith("không"):
            continue
        if not h.get("ngay_hoan_thanh") or h.get("gia_tri_xet") is None:
            thieu.append(h.get("ten"))
        elif h["ngay_hoan_thanh"] >= f"{tu}-01-01" and h["gia_tri_xet"] >= quy_mo:
            # Bảng số 01: hoàn thành "đến thời điểm đóng thầu". HSMT không ghi thời điểm đóng thầu (nằm ở E-TBMT),
            # nên HĐ hoàn thành sau ngày phát hành E-HSMT không được tính tự động mà để người kiểm.
            (sau_moc if ngay_moc and h["ngay_hoan_thanh"] > ngay_moc else dat).append(h)
    tinh_chat = (ng.get("tinh_chat") or {}).get("gia_tri") or "theo Bảng X / HSMT"
    luu_y = f"Tính chất tương tự ({tinh_chat}) do người lập tự khai, cần người xác nhận"
    ct = (f"{len(dat)} HĐ hoàn thành từ 01/01/{tu}, giá trị ≥ {_vnd(quy_mo)} (cần {so})"
          + (f"; {len(thieu)} HĐ thiếu ngày hoàn thành/giá trị" if thieu else "")
          + (f"; {len(sau_moc)} HĐ hoàn thành sau ngày phát hành E-HSMT ({ngay_moc}), kiểm lại so với thời điểm "
             "đóng thầu" if sau_moc else ""))
    if len(dat) >= so:
        return _kq(tc, ten, "dat", ct, nguon, [h.get("ten") for h in dat], luu_y)
    if len(dat) + len(sau_moc) >= so:
        return _kq(tc, ten, "can_xem", ct, nguon, [h.get("ten") for h in dat + sau_moc], luu_y)
    return _kq(tc, ten, "thieu_du_lieu" if thieu else "khong_dat", ct, nguon, [h.get("ten") for h in dat], luu_y)


def danh_gia(ng: dict, kho: dict, phan: list[str] | None = None, ngay_moc: str | None = None) -> list[dict]:
    """Đánh giá 5 tiêu chí Bảng số 01. `phan` = mã phần dự thầu (gói nhiều phần dùng Bảng X). `ngay_moc`
    (YYYY-MM-DD, thường là ngày phát hành E-HSMT): HĐ hoàn thành sau mốc này không tự tính là đạt."""
    phan = list(dict.fromkeys(phan or []))  # ghi trùng mã phần thì không cộng ngưỡng hai lần
    out = [_khong_ht(ng, kho),
           _kq("2", "Thực hiện nghĩa vụ kê khai, nộp thuế", "can_xem", "Cam kết trong đơn dự thầu; code không kiểm"),
           _tai_san_rong(kho), _doanh_thu(ng, kho, phan)]
    if ng.get("dung_bang_x"):
        if not phan:
            out.append(_kq("4", "Hợp đồng tương tự", "thieu_du_lieu", "Gói nhiều phần: chưa chọn phần dự thầu"))
        for p in phan:  # đánh giá riêng từng phần, không cộng dồn
            if p not in ng["theo_phan"]:
                out.append(_kq(f"4:{p}", f"Hợp đồng tương tự ({p})", "thieu_du_lieu",
                               f"Không đọc được Bảng X cho phần {p}: ghi ngưỡng vào file ghi đè"))
            else:
                out.append(_hop_dong(ng, kho, p, ng["theo_phan"][p]["quy_mo"], ngay_moc))
    else:
        out.append(_hop_dong(ng, kho, None, ng.get("quy_mo"), ngay_moc))
    out.append(_kq("5", "Khả năng bảo hành, bảo trì, dịch vụ sau bán hàng", "can_xem",
                   "Cam kết hoặc hợp đồng nguyên tắc; code không kiểm"))
    return out


def chay(pkg_dir: str | Path, conn, phan: list[str] | None = None, ghi_nhat_ky: bool = False,
         ghi_de: str | None = None) -> dict:
    """Đọc ngưỡng từ gói đã parse + bảng kê hiện hành trong SQLite → đánh giá; tuỳ chọn ghi nhật ký đối chiếu."""
    from bid_core import doi_chieu, nang_luc
    from bid_core.muasamcong import _data_root

    from .extract.goi import load_goi
    from .extract.nguong_nlkn import nguong

    goi = load_goi(pkg_dir)
    ng = nguong(goi, ghi_de)
    kho = nang_luc.hien_hanh(conn)
    if kho is None:
        return {"ma_tbmt": goi.ma_tbmt, "loi": "Chưa nhập bảng kê năng lực (bid nang-luc-nhap <file.xlsx>)",
                "nguong": ng}
    ngay_moc = nang_luc._ngay((goi.summary.get("meta") or {}).get("ngay_phat_hanh"))
    kq = danh_gia(ng, kho, phan, ngay_moc)
    if ghi_nhat_ky:
        f = Path(kho["file"]).resolve()
        goc = _data_root().resolve()  # `bid doi-chieu --goc data` kiểm lại theo đường dẫn này
        if not f.is_relative_to(goc):
            goc = f.parent
        bc = [{"file": f.relative_to(goc).as_posix(), "loai_nguon": "ncc_tu_soan"}] if f.is_file() else []
        for k in kq:
            nguon = k["nguong"] if isinstance(k["nguong"], list) else [k["nguong"]] if k["nguong"] else []
            doi_chieu.ghi(conn, goi.ma_tbmt, f"nlkn:{k['tieu_chi']}", k["ket_qua"], bc,
                          yeu_cau={"ten": k["ten"], "nguon": [{"block_id": n["block_id"], "quote": n["quote"]}
                                                              for n in nguon]},
                          can_cu=CAN_CU, giai_thich=k["chi_tiet"] + (f". {k['luu_y']}" if k["luu_y"] else ""),
                          goc=goc)
    dem: dict[str, int] = {}
    for k in kq:
        dem[k["ket_qua"]] = dem.get(k["ket_qua"], 0) + 1
    return {"ma_tbmt": goi.ma_tbmt, "phan": phan or [], "ban_ke": kho["file"], "tong_hop": dem, "tieu_chi": kq,
            "da_ghi_nhat_ky": ghi_nhat_ky}
