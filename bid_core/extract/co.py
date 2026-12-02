"""Cờ bất thường khi đọc HSMT (phần đầu của hạng mục 1.7): luật tất định + cờ LLM đề xuất.

Cờ là cờ, không phải kết luận. Mức (chan / can_xem / tham_khao) do code gán. Mỗi căn cứ được tra nguyên
văn và trạng thái hiệu lực qua `bid_core.law` lúc chạy; tra không được thì ghi rõ "chưa kiểm được căn cứ".
"""

from __future__ import annotations

import re

from .goi import GoiDaParse
from .quote import KHONG_KHOP, verify_quote

CHAN, CAN_XEM, THAM_KHAO = "chan", "can_xem", "tham_khao"
MUC_MO_TA = {CHAN: "Chặn", CAN_XEM: "Cần xem", THAM_KHAO: "Tham khảo"}

# (văn bản, Điều, khoản, điểm) — điểm chỉ để ghi nhãn; nguyên văn lấy theo khoản cho đủ ngữ cảnh
CAN_CU = {
    "nhan_hieu": [("NĐ 214/2025", "26", "9", "c"), ("NĐ 214/2025", "26", "9", "a")],
    "xuat_xu": [("NĐ 214/2025", "26", "9", "a"), ("NĐ 214/2025", "26", "9", "b")],
    "giay_phep_ban_hang": [("NĐ 214/2025", "26", "12", None)],
    "han_che_canh_tranh": [("NĐ 214/2025", "26", "2", None), ("TT 79/2025", "26", "5", None)],
    "ngoai_webform": [("TT 79/2025", "26", "3", None)],
}
CAN_CU_THEO_LOAI_CO = {
    "nhan_hieu_cu_the": "nhan_hieu", "tuong_duong_thieu_noi_ham": "nhan_hieu", "xuat_xu_cu_the": "xuat_xu",
    "giay_phep_ban_hang": "giay_phep_ban_hang", "ho_so_ngoai_webform": "ngoai_webform",
}

# Nhãn hiệu hay gặp trong HSMT thiết bị y tế và CNTT kèm theo. Danh sách mồi: LLM bổ sung cờ ngoài danh sách.
NHAN_HIEU = [
    "Philips", "Siemens", "GE Healthcare", "General Electric", "Fujifilm", "Canon", "Toshiba", "Shimadzu",
    "Hitachi", "Samsung", "Mindray", "Nihon Kohden", "Dräger", "Drager", "Draeger", "Edan", "Comen", "Masimo",
    "Nellcor", "Covidien", "Medtronic", "Olympus", "Pentax", "Karl Storz", "Storz", "Stryker", "Agfa",
    "Carestream", "Konica", "Hologic", "Esaote", "Biolight", "B. Braun", "Terumo", "Fresenius", "Baxter",
    "Roche", "Abbott", "Beckman", "Sysmex", "Horiba", "Getinge", "Maquet", "Hamilton", "Datex", "Ohmeda",
    "Spacelabs", "Welch Allyn", "Omron", "PiCCO", "Picco", "Pulsion", "Intel", "AMD", "Windows", "Win dow",
    "Microsoft", "Dell", "Lenovo", "HP", "Apple", "NVIDIA", "Varex", "Trixell", "Vieworks", "DRTECH", "Rayence",
    "Sedecal", "Carestream", "Bard", "Vygon", "Arrow", "Teleflex", "Smiths", "Zoll", "Schiller", "Cardinal",
]
# Tên viết hoa toàn bộ (HP, AMD, GE...) so đúng hoa thường; tên khác không phân biệt hoa thường ("intel").
_NHAN_HIEU_RE = re.compile(
    r"(?<![\w])(" + "|".join(
        re.escape(x) if x.isupper() else "(?i:" + re.escape(x) + ")"
        for x in sorted(set(NHAN_HIEU), key=len, reverse=True)) + r")(?![\w])")
_TM_RE = re.compile(r"[™®]")
_TUONG_DUONG = re.compile(r"hoặc\s+tương\s+đương", re.IGNORECASE)
_XUAT_XU = re.compile(r"xuất\s+xứ", re.IGNORECASE)
_NHOM_NUOC = re.compile(r"\b(G7|G20|EU|OECD|châu Âu|Châu Âu|Bắc Mỹ|Tây Âu|Nhật Bản|Hoa Kỳ|Mỹ|Đức|Anh|Pháp|Ý)\b")
_HUONG_DAN_KE_KHAI = re.compile(r"không ghi chung chung|kê khai|ghi rõ", re.IGNORECASE)
_GPBH = re.compile(r"giấy phép bán hàng|ủy quyền bán hàng|uỷ quyền bán hàng|giấy ủy quyền của (nhà|hãng) sản xuất|"
                   r"chứng nhận quan hệ đối tác|cam kết hỗ trợ kỹ thuật[^.]{0,60}(nhà|hãng) sản xuất", re.IGNORECASE)
_DIA_BAN = re.compile(r"(trên|tại) địa bàn|có (văn phòng|chi nhánh|trụ sở|kho)[^.]{0,40}tại|trụ sở (đặt )?tại",
                      re.IGNORECASE)
_MAU_RIENG_NANG_LUC = re.compile(r"(mẫu|biểu mẫu)\s*(số\s*)?21[AB]\b|báo cáo tài chính|đăng ký kinh doanh",
                                 re.IGNORECASE)

CHUNK_KY_THUAT = {"03_pham_vi_va_tieu_chuan", "04_chuong_v_yeu_cau_chung", "05_chuong_v_tskt"}


def tra_can_cu(nhom: str) -> list[dict]:
    """Tra nguyên văn + trạng thái từng căn cứ. Không bao giờ ném lỗi: lỗi ghi vào `da_doi_chieu=False`."""
    out = []
    for vb, dieu, khoan, diem in CAN_CU.get(nhom, []):
        ref = f"{'điểm ' + diem + ' ' if diem else ''}khoản {khoan} Điều {dieu} {vb}"
        try:
            from bid_core.law.tra_cuu import get_article

            art = get_article(vb, dieu, khoan, diem)
            nv = art.get("nguyen_van") or ""
            ok = bool(nv) and art.get("trang_thai") in ("active", "amended")
            out.append({
                "trich_dan": art.get("trich_dan") or ref, "trang_thai": art.get("trang_thai"),
                "nguyen_van": nv, "sua_doi": [x["trich_dan"] for x in art.get("nguyen_van_sua_doi", [])],
                "da_doi_chieu": ok, "canh_bao": art.get("canh_bao", []),
            })
        except Exception as e:  # noqa: BLE001 — thiếu law-wiki, sai số Điều...
            out.append({"trich_dan": ref, "trang_thai": None, "nguyen_van": "", "da_doi_chieu": False,
                        "canh_bao": [f"chưa kiểm được căn cứ: {type(e).__name__}: {e}"]})
    return out


def _co(loai_co: str, muc: str, goi: GoiDaParse, bid: str, quote: str, giai_thich: str, de_xuat: str,
        nhom_can_cu: str | None, nguon: str = "luat_tat_dinh") -> dict:
    k = goi.khoi.get(bid)
    return {
        "loai_co": loai_co, "muc": muc, "block_id": bid, "quote": quote, "giai_thich": giai_thich,
        "de_xuat_lam_ro": de_xuat, "nhom_can_cu": nhom_can_cu, "nguon_co": nguon,
        "nguon": k.nguon if k else "", "chunk": goi.chunk_of(bid),
    }


def _co_tat_dinh(goi: GoiDaParse) -> list[dict]:
    out: list[dict] = []
    ky_thuat = [b for c in CHUNK_KY_THUAT for b in goi.chunks.get(c, [])]
    for bid in ky_thuat:
        t = goi.khoi[bid].van_ban
        hits = sorted({m.group(1) for m in _NHAN_HIEU_RE.finditer(t)})
        if hits or _TM_RE.search(t):
            ten = ", ".join(hits) or "ký hiệu ™/®"
            if _TUONG_DUONG.search(t):
                out.append(_co("nhan_hieu_cu_the", THAM_KHAO, goi, bid, t,
                               f"Nêu nhãn hiệu ({ten}) có kèm \"hoặc tương đương\". Kiểm HSMT đã quy định nội hàm "
                               "tương đương chưa.", "", "nhan_hieu"))
            else:
                out.append(_co("nhan_hieu_cu_the", CAN_XEM, goi, bid, t,
                               f"Nêu nhãn hiệu/tên thương mại ({ten}) mà không có \"hoặc tương đương\" ngay tại dòng.",
                               f"Đề nghị chủ đầu tư làm rõ yêu cầu \"{ten}\" có chấp nhận sản phẩm tương đương "
                               "không và nội hàm tương đương là gì.", "nhan_hieu"))
        if _XUAT_XU.search(t) and _NHOM_NUOC.search(t) and not _HUONG_DAN_KE_KHAI.search(t):
            nhom = _NHOM_NUOC.search(t).group(1)
            out.append(_co("xuat_xu_cu_the", CAN_XEM, goi, bid, t,
                           f"Yêu cầu xuất xứ theo nhóm nước/quốc gia ({nhom}). Được nêu theo nhóm nước, nhưng nếu "
                           "không gồm Việt Nam thì hàng xuất xứ Việt Nam vẫn được xem xét, đánh giá.",
                           "Đề nghị làm rõ yêu cầu xuất xứ áp dụng cho máy chính hay cả phụ kiện, và xác nhận hàng "
                           "hóa xuất xứ Việt Nam vẫn được đánh giá.", "xuat_xu"))
    for c in ("01_e_bdl", "02_nang_luc_kinh_nghiem", *sorted(CHUNK_KY_THUAT)):
        for bid in goi.chunks.get(c, []):
            t = goi.khoi[bid].van_ban
            if _GPBH.search(t):
                out.append(_co("giay_phep_ban_hang", CAN_XEM, goi, bid, t,
                               "Có yêu cầu giấy phép bán hàng/ủy quyền của nhà sản xuất. Chỉ được yêu cầu với hàng "
                               "hóa đặc thù, phức tạp; kiểm có bị đòi nộp ngay trong E-HSDT hoặc dọa loại không.",
                               "Đề nghị làm rõ giấy phép bán hàng nộp trước khi ký hợp đồng, không phải căn cứ loại "
                               "E-HSDT.", "giay_phep_ban_hang"))
            if c in ("02_nang_luc_kinh_nghiem", "03_pham_vi_va_tieu_chuan") and _DIA_BAN.search(t):
                out.append(_co("khac", CAN_XEM, goi, bid, t,
                               "Yêu cầu gắn với địa bàn/văn phòng tại địa phương: dấu hiệu hạn chế cạnh tranh.",
                               "Đề nghị làm rõ hoặc bỏ yêu cầu về địa bàn.", "han_che_canh_tranh"))
    for bid in goi.chunks.get("01_e_bdl", []) + goi.chunks.get("04_chuong_v_yeu_cau_chung", []):
        t = goi.khoi[bid].van_ban
        if _MAU_RIENG_NANG_LUC.search(t) and re.search(r"theo mẫu|kê khai|scan|file", t, re.IGNORECASE):
            out.append(_co("ho_so_ngoai_webform", CAN_XEM, goi, bid, t,
                           "Yêu cầu kê khai/scan thông tin nhà thầu, hợp đồng tương tự hoặc tài chính theo mẫu riêng "
                           "ngoài webform. Phần năng lực, kinh nghiệm không số hóa webform không phải đáp ứng, nhưng "
                           "nên nộp kèm để tránh bị đánh giá nhầm.",
                           "Đề nghị làm rõ: nếu file đính kèm lệch webform thì lấy webform làm căn cứ.",
                           "ngoai_webform"))
    return out


def _gop_lien_ke(goi: GoiDaParse, ds: list[dict], khoang: int = 3) -> list[dict]:
    """Một đoạn văn dài (ví dụ chỉ dẫn E-BDL 16.2) trúng cùng luật ở nhiều khối liền nhau: giữ cờ khối đầu."""
    out: list[dict] = []
    cuoi: dict[tuple[str, str], int] = {}  # (loại cờ, tài liệu) → vị trí khối trúng gần nhất
    for c in sorted(ds, key=lambda c: (goi.khoi[c["block_id"]].tai_lieu, goi.vi_tri[c["block_id"]])):
        k = goi.khoi[c["block_id"]]
        key = (c["loai_co"], k.tai_lieu)
        i = goi.vi_tri[c["block_id"]]
        if k.bang is not None:  # dòng bảng TSKT: mỗi dòng một yêu cầu riêng, không gộp
            out.append(c)
            continue
        if key in cuoi and i - cuoi[key] <= khoang:
            cuoi[key] = i
            continue
        cuoi[key] = i
        out.append(c)
    return out


def lap_co(goi: GoiDaParse, co_llm: list[dict]) -> list[dict]:
    """Gộp cờ tất định và cờ LLM (khử trùng theo block_id + loại cờ), kiểm quote, tra căn cứ."""
    ds = _gop_lien_ke(goi, _co_tat_dinh(goi))
    seen = {(c["block_id"], c["loai_co"]) for c in ds}
    for c in co_llm:
        key = (c["block_id"], c["loai_co"])
        if key in seen:
            for x in ds:  # bổ sung giải thích của LLM vào cờ đã có
                if (x["block_id"], x["loai_co"]) == key and c.get("de_xuat_lam_ro") and not x["de_xuat_lam_ro"]:
                    x["de_xuat_lam_ro"] = c["de_xuat_lam_ro"]
            continue
        seen.add(key)
        nhom = CAN_CU_THEO_LOAI_CO.get(c["loai_co"])
        muc = CAN_XEM
        if c["loai_co"] == "nhan_hieu_cu_the" and _TUONG_DUONG.search(c.get("quote", "")):
            muc = THAM_KHAO
        ds.append(_co(c["loai_co"], muc, goi, c["block_id"], c.get("quote", ""), c.get("giai_thich", ""),
                      c.get("de_xuat_lam_ro", ""), nhom, nguon="llm"))
    cache: dict[str, list[dict]] = {}
    order = {b: i for i, b in enumerate(goi.khoi)}
    ds.sort(key=lambda c: ({CHAN: 0, CAN_XEM: 1, THAM_KHAO: 2}[c["muc"]], order.get(c["block_id"], 10**9)))
    for i, c in enumerate(ds, 1):
        c["id"] = f"CO-{i:03d}"
        k = goi.khoi.get(c["block_id"])
        if k is None:
            c["trang_thai_quote"] = KHONG_KHOP
        else:
            r = verify_quote(c["quote"], c["block_id"], goi.theo_tai_lieu[k.tai_lieu], goi.vi_tri)
            c["trang_thai_quote"] = r.trang_thai
        nhom = c.pop("nhom_can_cu")
        if nhom:
            cache.setdefault(nhom, tra_can_cu(nhom))
        c["can_cu"] = cache.get(nhom, []) if nhom else []
        c["can_cu_da_kiem"] = bool(c["can_cu"]) and all(x["da_doi_chieu"] for x in c["can_cu"])
        c["needs_review"] = c["trang_thai_quote"] == KHONG_KHOP or not c["can_cu_da_kiem"]
    return ds
