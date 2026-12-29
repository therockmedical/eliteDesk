"""Ưu đãi hàng xuất xứ Việt Nam và giá đánh giá (hạng mục 2.8): Điều 5, 6 NĐ 214/2025, Mục 28 và Mẫu 15 của E-HSMT.

Chỉ dùng cho mua sắm hàng hóa theo giá thấp nhất hoặc giá đánh giá. Mọi phép tính dùng phân số chính xác, chỉ làm tròn
đến đồng khi in. Hàng không được ưu đãi bị cộng một khoản theo tỷ lệ để so sánh, xếp hạng; giá hợp đồng không đổi. Kết quả
là dự báo của nhà thầu, tổ chuyên gia mới là bên kết luận.

ΔG chỉ tính các yếu tố HSMT đã lượng hóa, mỗi yếu tố dẫn khối của HSMT; yếu tố chưa có bằng chứng thì không tính.
"""

from __future__ import annotations

import json
import re
from fractions import Fraction
from pathlib import Path

from bid_core.luu_hanh import _nuoc

NGUONG_UU_DAI, NGUONG_CAO = 30, 50
KHONG, DUOI_50, TU_50, DMST = "khong_uu_dai", "duoi_50", "tu_50", "doi_moi_sang_tao"
NHOM = {KHONG: "Không được ưu đãi", DUOI_50: "Hàng Việt Nam, chi phí trong nước từ 30% đến dưới 50%",
        TU_50: "Hàng Việt Nam, chi phí trong nước từ 50%", DMST: "Sản phẩm đổi mới sáng tạo hoặc điểm i khoản 1 Điều 10 Luật"}
# nhóm ưu đãi cao nhất có mặt → (khoản Điều 6, tỷ lệ % phải cộng cho từng nhóm hàng)
TY_LE = {DUOI_50: ("1", {KHONG: Fraction(15, 2), DUOI_50: Fraction(0)}),
         TU_50: ("2", {KHONG: Fraction(10), DUOI_50: Fraction(5, 2), TU_50: Fraction(0)}),
         DMST: ("3", {KHONG: Fraction(15), DUOI_50: Fraction(15, 2), TU_50: Fraction(5), DMST: Fraction(0)})}
# cơ sở có từ 50% lao động là người khuyết tật, thương binh, dân tộc thiểu số: hệ số của khoản 1, khoản 2 được thay
LAO_DONG = {DUOI_50: Fraction(10), TU_50: Fraction(12)}
CC = "NĐ 214/2025/NĐ-CP"
_PT_HSMT = {"7,5", "10", "2,5", "12", "15", "5"}


def _so(v) -> Fraction:
    """Hệ số, tỷ lệ: 7.5, '7,5' hoặc '7.5'."""
    if isinstance(v, bool) or v is None:
        raise ValueError("thiếu số")
    if isinstance(v, (int, float)):
        return Fraction(str(v))
    return Fraction(str(v).strip().replace(",", "."))


def _tien(v) -> Fraction:
    """Số tiền: chuỗi có dấu chấm hoặc phẩy ngăn hàng nghìn ('850.000') thì bỏ dấu."""
    if isinstance(v, str) and re.fullmatch(r"\d{1,3}(?:\.\d{3})+|\d{1,3}(?:,\d{3})+", v.strip()):
        v = re.sub(r"[.,]", "", v)
    return _so(v)


def dong(x: Fraction) -> int:
    """Làm tròn đến đồng, nửa đồng thì lên."""
    return int((2 * x + 1) // 2)


def pt(x: Fraction) -> str:
    return f"{float(x):.4g}".replace(".", ",") + "%"


def ty_le_trong_nuoc(k: dict) -> Fraction:
    """D (%) theo Mẫu 15B (`nhap_ngoai`) hoặc 15C (`trong_nuoc`). Nhà sản xuất khai `exw` thay cho giá chào trừ thuế."""
    if k.get("exw") is not None:
        g = _tien(k["exw"])
    else:
        g = _tien(k["gia"]) - _tien(k["thue"])
    if g <= 0:
        raise ValueError("giá trừ thuế phải lớn hơn 0")
    if (k.get("nhap_ngoai") is None) == (k.get("trong_nuoc") is None):
        raise ValueError("khai một trong hai: nhap_ngoai (Mẫu 15B) hoặc trong_nuoc (Mẫu 15C)")
    d = (g - _tien(k["nhap_ngoai"]) if k.get("nhap_ngoai") is not None else _tien(k["trong_nuoc"])) / g * 100
    if not 0 <= d <= 100:
        raise ValueError("chi phí lớn hơn giá trừ thuế, xem lại số khai")
    return d


def xep_nhom(h: dict) -> dict:
    """Hàng thuộc nhóm nào, kèm cờ về chứng minh, kê khai."""
    co, d = [], None
    if h.get("chi_phi"):
        d = ty_le_trong_nuoc(h["chi_phi"])
    vn = _nuoc(h.get("xuat_xu") or "") == "vn"
    if h.get("doi_moi_sang_tao"):
        nhom = DMST
        co.append(f"Nhóm đổi mới sáng tạo xét theo khoản 4 Điều 6 {CC} hoặc pháp luật ngành: code không tự xác định")
        if not vn and h["doi_moi_sang_tao"] != "diem_i":
            nhom = KHONG
            co.append("Khai đổi mới sáng tạo nhưng không phải xuất xứ Việt Nam: tính là không ưu đãi")
    elif not vn:
        nhom = KHONG
        if d is not None:
            co.append("Có khai chi phí trong nước nhưng xuất xứ không phải Việt Nam: không được ưu đãi")
        if not h.get("xuat_xu"):
            co.append("Chưa có xuất xứ: tạm tính là không ưu đãi")
    elif d is None:
        nhom = KHONG
        co.append("Hàng Việt Nam nhưng chưa có chi phí sản xuất trong nước (Mẫu 15B/15C): tạm tính là không ưu đãi")
    elif d < NGUONG_UU_DAI:
        nhom = KHONG
        co.append(f"Chi phí trong nước {pt(d)}, dưới 30%: không được ưu đãi (khoản 5 Điều 6 {CC})")
    else:
        nhom = TU_50 if d >= NGUONG_CAO else DUOI_50
    if nhom != KHONG and not h.get("ke_khai_15a"):
        co.append("Không kê khai Mẫu 15A: coi là không thuộc đối tượng ưu đãi (Mục 28.5 E-CDNT)")
        nhom = KHONG
    if nhom != KHONG and not h.get("tai_lieu"):
        co.append("Chưa có tài liệu chứng minh ưu đãi: phải đính kèm (Mục 28.7 E-CDNT)")
    return {"nhom": nhom, "ty_le_trong_nuoc": d, "co": co,
            "lao_dong": bool(h.get("lao_dong_dac_thu")) and nhom in LAO_DONG}


def bang_ty_le(cac: list[dict]) -> dict:
    """Từ các mặt hàng của mọi nhà thầu còn được xếp hạng → khoản áp dụng và tỷ lệ cộng cho từng nhóm."""
    co_mat = {x["nhom"] for x in cac}
    cao = next((n for n in (DMST, TU_50, DUOI_50) if n in co_mat), None)
    if cao is None or len(co_mat) == 1 and not any(x["lao_dong"] for x in cac):
        return {"khoan": None, "ty_le": dict.fromkeys(NHOM, Fraction(0)), "co": [],
                "ly_do": f"Mọi hàng cùng diện ưu đãi như nhau hoặc đều không có: không tính (khoản 2 Điều 5 {CC})"}
    khoan, ty_le = TY_LE[cao]
    ty_le, co = dict(ty_le), []
    ld = {x["nhom"] for x in cac if x["lao_dong"]}
    if cao in ld and cao in LAO_DONG:
        ty_le[KHONG] = LAO_DONG[cao]
        if any(x["nhom"] != KHONG and not x["lao_dong"] for x in cac):
            co.append("Có cả hàng ưu đãi thường và hàng của cơ sở sử dụng lao động đặc thù: luật không ghi khoản cộng giữa"
                      " hai loại này, code giữ mức của hàng thường; cần xem")
    if cao == DMST and ld:
        co.append("Khoản 3 không có mức riêng cho cơ sở sử dụng lao động đặc thù, tính như hàng ưu đãi thường")
    return {"khoan": khoan, "ty_le": ty_le, "co": co, "ly_do": f"Khoản {khoan} Điều 6 {CC}"}


def _cong_them(x: dict, bang: dict) -> Fraction:
    if bang["khoan"] == "2" and x["nhom"] == DUOI_50 and x["lao_dong"]:
        return Fraction(0)  # điểm a, b khoản 2: dưới 50% nhưng cơ sở lao động đặc thù thì không phải cộng
    return bang["ty_le"][x["nhom"]]


def _delta_g(nt: dict, gia: list[Fraction], khoi: dict | None) -> tuple[Fraction, list[dict], list[str]]:
    """Yếu tố quy về giá: `he_so` (K × giá mặt hàng) hoặc `tien` (đơn giá × số lượng). Trả (ΔG có dấu, chi tiết, cờ)."""
    tong, ct, co = Fraction(0), [], []
    for y in nt.get("delta_g", []):
        ten = y["ten"]
        if y.get("dau") not in ("+", "-"):
            raise ValueError(f"{ten}: `dau` phải là '+' hoặc '-' theo công thức của HSMT")
        he_so = y.get("he_so") is not None
        so_goc = _so(y["he_so"]) if he_so else _tien(y["don_gia"])
        if not y.get("block_id"):
            co.append(f"{ten}: chưa dẫn khối của HSMT, không tính")
        elif khoi is not None and y["block_id"] not in khoi:
            co.append(f"{ten}: HSMT không có khối {y['block_id']}, không tính")
        elif khoi is not None and so_goc not in _so_trong(khoi[y["block_id"]].van_ban):
            co.append(f"{ten}: số {y['he_so'] if he_so else y['don_gia']} không có trong {y['block_id']}, không tính")
        elif not y.get("bang_chung"):
            co.append(f"{ten}: chưa có bằng chứng, không tính")
        else:
            v = so_goc * gia[y["hang"] - 1] if he_so else so_goc * _so(y.get("so_luong", 1))
            v = v if y["dau"] == "+" else -v
            tong += v
            ct.append({"ten": ten, "gia_tri": dong(v), "block_id": y["block_id"], "bang_chung": y["bang_chung"]})
    return tong, ct, co


def _so_trong(vb: str) -> set[Fraction]:
    from bid_core.dap_ung import _cac_so

    return {Fraction(str(x)) for s in _cac_so(re.findall(r"\d+(?:[.,]\d+)*", vb)) for x in s}


def tinh(p: dict, khoi: dict | None = None) -> dict:
    """Phiếu {phuong_phap, nha_thau: [{ten, giam_gia_pt, hang_hoa, delta_g}]} → giá so sánh, xếp hạng."""
    if p.get("phuong_phap") not in ("gia_thap_nhat", "gia_danh_gia"):
        raise ValueError("phuong_phap phải là gia_thap_nhat hoặc gia_danh_gia")
    nts, co_chung = [], []
    for nt in p["nha_thau"]:
        giam = 1 - _so(nt.get("giam_gia_pt") or 0) / 100
        if not 0 < giam <= 1:
            raise ValueError(f"{nt['ten']}: tỷ lệ giảm giá không hợp lệ")
        if not nt.get("hang_hoa"):
            raise ValueError(f"{nt['ten']}: chưa có hàng hóa")
        gia = [_tien(h["gia"]) * giam for h in nt["hang_hoa"]]
        if min(gia) <= 0:
            raise ValueError(f"{nt['ten']}: giá phải lớn hơn 0")
        try:
            xs = [xep_nhom(h) for h in nt["hang_hoa"]]
        except (ValueError, KeyError) as e:
            raise ValueError(f"{nt['ten']}: {e}") from e
        nts.append((nt, gia, xs))
    bang = bang_ty_le([x for _, _, xs in nts for x in xs])
    out = []
    for nt, gia, xs in nts:
        g = sum(gia)
        cong = [gi * _cong_them(x, bang) / 100 for gi, x in zip(gia, xs, strict=True)]
        dg, ct, co = _delta_g(nt, gia, khoi) if p["phuong_phap"] == "gia_danh_gia" else (Fraction(0), [], [])
        if p["phuong_phap"] == "gia_thap_nhat" and nt.get("delta_g"):
            co = ["Có khai ΔG nhưng HSMT dùng giá thấp nhất: không tính"]
        out.append({"ten": nt["ten"], "g": dong(g), "delta_g": dong(dg), "chi_tiet_delta_g": ct,
                    "delta_uu_dai": dong(sum(cong)), "gia_so_sanh": dong(g + dg + sum(cong)), "_x": g + dg + sum(cong),
                    "hang_hoa": [{"ten": h["ten"], "gia": dong(gi), "nhom": NHOM[x["nhom"]],
                                  "ty_le_trong_nuoc": None if x["ty_le_trong_nuoc"] is None else pt(x["ty_le_trong_nuoc"]),
                                  "cong_them": pt(_cong_them(x, bang)), "tien_cong": dong(c)}
                                 for h, gi, x, c in zip(nt["hang_hoa"], gia, xs, cong, strict=True)],
                    "co": co + [f"{h['ten']}: {c}" for h, x in zip(nt["hang_hoa"], xs, strict=True) for c in x["co"]]})
    for r in out:
        r["hang"] = 1 + sum(o["_x"] < r["_x"] for o in out)
    if len({r["_x"] for r in out}) < len(out):
        co_chung.append("Có nhà thầu bằng giá so sánh: thứ hạng phải xét theo quy định của HSMT")
    for r in out:
        del r["_x"]
    return {"phuong_phap": p["phuong_phap"], "can_cu_uu_dai": bang["ly_do"], "co": bang["co"] + co_chung,
            "nha_thau": sorted(out, key=lambda r: r["hang"])}


def kich_ban(gia_khong_uu_dai=None) -> list[dict]:
    """Hàng mình không được ưu đãi: giá so sánh tăng bao nhiêu khi có đối thủ chào hàng thuộc từng nhóm."""
    ds = [("Có đối thủ chào hàng Việt Nam từ 30% đến dưới 50%", TY_LE[DUOI_50][1][KHONG], "1"),
          ("Như trên, cơ sở có từ 50% lao động đặc thù", LAO_DONG[DUOI_50], "1 điểm d"),
          ("Có đối thủ chào hàng Việt Nam từ 50%", TY_LE[TU_50][1][KHONG], "2"),
          ("Như trên, cơ sở có từ 50% lao động đặc thù", LAO_DONG[TU_50], "2 điểm d"),
          ("Có đối thủ chào sản phẩm đổi mới sáng tạo hoặc điểm i", TY_LE[DMST][1][KHONG], "3")]
    return [{"tinh_huong": t, "cong_them": r, "can_cu": f"Khoản {k} Điều 6 {CC}",
             **({"gia_so_sanh": dong(_tien(gia_khong_uu_dai) * (1 + r / 100))} if gia_khong_uu_dai else {})} for t, r, k in ds]


def doc_hsmt(goi_dir: str | Path) -> dict:
    """Phương pháp giá và cách tính ưu đãi ghi trong HSMT; HSMT ghi khác luật hoặc có ưu đãi khác thì gắn cờ."""
    from bid_core.extract.goi import load_goi
    from bid_core.extract.phuong_phap import nhan_dien

    goi = load_goi(goi_dir)
    pp = nhan_dien(goi)["tai_chinh"]["gia_tri"]
    ks = list(goi.khoi.values())
    co = []
    dau = next((i for i, k in enumerate(ks) if re.match(r"\s*Cách tính ưu đãi", k.van_ban)), None)
    cuoi = next((i for i, k in enumerate(ks) if dau is not None and i > dau and "ưu đãi khác" in k.van_ban), None)
    if dau is None or cuoi is None:
        co.append("Không thấy đoạn 'Cách tính ưu đãi' trong E-BDL: đọc lại HSMT")
    else:
        vb = " ".join(k.van_ban for k in ks[dau:cuoi])
        # trong đoạn này 30% và 50% là ngưỡng, không phải mức cộng
        muc = set(re.findall(r"(\d+(?:,\d+)?)\s*%", vb)) - {"30", "50"}
        if lech := sorted(muc ^ _PT_HSMT):
            co.append(f"Mức ưu đãi trong E-BDL khác Điều 6 {CC}: {', '.join(x + '%' for x in lech)}. Phải tính theo HSMT")
        khac = ks[cuoi].van_ban.split(":", 1)[-1].strip(" .")
        if not re.fullmatch(r"không(?: có| áp dụng)?", khac, re.IGNORECASE):
            co.append(f"HSMT có ưu đãi khác: '{khac}' [{ks[cuoi].block_id}]")
    return {"phuong_phap": pp, "khoi_uu_dai": [ks[dau].block_id, ks[cuoi].block_id] if dau is not None and cuoi else [],
            "delta_g": [{"block_id": k.block_id, "van_ban": k.van_ban} for k in ks if re.search(r"[Δ∆]\s*G", k.van_ban)],
            "co": co, "khoi": goi.khoi}


def chay(phieu: str | Path, goi_dir: str | Path | None = None) -> dict:
    """Đọc phiếu JSON, tính, ghi `<phiếu>.xlsx`. Có `goi_dir` thì đối chiếu phương pháp, mức cộng và ΔG với HSMT."""
    phieu = Path(phieu)
    p = json.loads(phieu.read_text(encoding="utf-8"))
    hs = doc_hsmt(goi_dir) if goi_dir else None
    if hs and hs["phuong_phap"] and hs["phuong_phap"] != p.get("phuong_phap"):
        return {"loi": [f"phiếu ghi {p.get('phuong_phap')}, HSMT dùng {hs['phuong_phap']}"]}
    try:
        r = tinh(p, hs and hs["khoi"])
    except (ValueError, KeyError, IndexError, ZeroDivisionError) as e:
        return {"loi": [f"phiếu chưa đúng: {e}"]}
    r["co"] += hs["co"] if hs else ["Chưa đối chiếu với HSMT (không có thư mục gói)"]
    f = phieu.with_suffix(".xlsx")
    _xuat(r, f)
    return {"loi": [], "file": str(f), **r}


def _xuat(r: dict, f: Path) -> None:
    from openpyxl import Workbook

    from bid_core.dap_ung import _ve_bang

    wb = Workbook()
    ws = wb.active
    ws.title = "Xep_hang"
    _ve_bang(ws, (("Hạng", 8), ("Nhà thầu", 34), ("G: giá sau giảm giá (đồng)", 24), ("ΔG (đồng)", 20),
                  ("Cộng ưu đãi (đồng)", 20), ("Giá so sánh (đồng)", 24), ("Cần xem", 90)),
             [([n["hang"], n["ten"], n["g"], n["delta_g"], n["delta_uu_dai"], n["gia_so_sanh"], "\n".join(n["co"])],
               "FFE699" if n["co"] else None) for n in r["nha_thau"]])
    ws2 = wb.create_sheet("Hang_hoa")
    _ve_bang(ws2, (("Nhà thầu", 34), ("Hàng hóa / yếu tố", 50), ("Giá sau giảm (đồng)", 24), ("Nhóm", 54),
                   ("Chi phí trong nước", 18), ("Tỷ lệ cộng", 14), ("Tiền cộng, trừ (đồng)", 22), ("Nguồn", 50)),
             [([n["ten"], h["ten"], h["gia"], h["nhom"], h["ty_le_trong_nuoc"] or "", h["cong_them"], h["tien_cong"],
                r["can_cu_uu_dai"]], None) for n in r["nha_thau"] for h in n["hang_hoa"]]
             + [([n["ten"], y["ten"], "", "ΔG", "", "", y["gia_tri"], f"E-HSMT [{y['block_id']}]; {y['bang_chung']}"], None)
                for n in r["nha_thau"] for y in n["chi_tiet_delta_g"]])
    thu_gia(wb)
    _ve_bang(wb.create_sheet("Luu_y"), (("Lưu ý", 120),), [([x], None) for x in (
        r["can_cu_uu_dai"], *r["co"], "Khoản cộng ưu đãi chỉ để so sánh, xếp hạng; không đổi giá dự thầu, giá hợp đồng.",
        "Chỉ đưa vào phiếu các nhà thầu còn được xếp hạng (đạt hợp lệ, năng lực, kỹ thuật).",
        "Gói nhiều mặt hàng: xét nhóm ưu đãi cao nhất trên toàn bộ hàng trong phiếu; mỗi phần (lô) lập một phiếu.")])
    for s in (ws, ws2):
        for hang in s.iter_rows(min_row=2):
            for c in hang:
                if isinstance(c.value, int) and c.column > 1:
                    c.number_format = "#,##0"
    wb.save(f)


def thu_gia(wb) -> None:
    """Sheet thử giá có công thức: người dùng gõ giá ngay trong Excel, không phải đưa giá vào phiên làm việc."""
    from openpyxl.styles import PatternFill

    from bid_core.dap_ung import _ve_bang

    ws = wb.create_sheet("Thu_gia")
    kb = kich_ban()
    _ve_bang(ws, (("Tình huống", 60), ("Tỷ lệ cộng vào giá của mình (%)", 20), ("Giá so sánh của mình (đồng)", 26),
                  ("Đối thủ được ưu đãi cao nhất thắng khi giá thấp hơn (đồng)", 30), ("Căn cứ", 34)),
             [(["Gõ giá của mình (sau giảm giá, hàng không được ưu đãi) vào ô C2", None, None, None, None], None)]
             + [([k["tinh_huong"], float(k["cong_them"]), f"=ROUND($C$2*(1+B{i}/100),0)", f"=C{i}", k["can_cu"]], None)
                for i, k in enumerate(kb, 3)])
    ws.auto_filter.ref = None
    ws["C2"].fill = PatternFill("solid", fgColor="FFF2CC")
    for i in range(2, len(kb) + 3):
        ws[f"C{i}"].number_format = ws[f"D{i}"].number_format = "#,##0"


def mau_thu_gia(f: str | Path) -> str:
    """Chỉ xuất sheet thử giá, dùng khi chưa biết gì về đối thủ."""
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)
    thu_gia(wb)
    wb.save(f)
    return str(f)
