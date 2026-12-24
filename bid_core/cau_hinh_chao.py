"""Dựng cấu hình chào từ cấu hình chuẩn hãng (hạng mục 2.5, chế độ B, spec 3.4.1.3).

Hai bước: `chuan_bi` gom yêu cầu của phần dự thầu và cấu hình chuẩn hãng của model thành một phiếu việc; phiên Claude
Code (hoặc người) điền "đề xuất" theo phiếu: dòng chuẩn hãng nào chào cho yêu cầu nào, dòng nào bỏ, món nào phải mua
ngoài. `dung` kiểm đề xuất và lập các dòng cấu hình chào. Số lượng lấy từ HSMT bằng code, không lấy từ đề xuất.

Phụ kiện không có trong catalogue không phải là không đạt (người dùng chốt 24/12/2026): ghi thành món mua ngoài và
nhắc bổ sung; món `phu_thuoc_may` (không mua rời tùy ý được) được cảnh báo riêng vì có thể là yêu cầu cài theo hãng.
Kết quả là bản nháp: người duyệt chốt rồi mới khóa bằng `bid cau-hinh-khoa`.
"""

from __future__ import annotations

import hashlib
import json
import re

from bid_core import doan_catalogue as dcat
from bid_core import phu_thuoc
from bid_core.extract.chuan_hoa import doc_so

NHOM = ("yeu_cau_chung", "cau_hinh", "ky_thuat", "dich_vu_bao_hanh")
CHUNK = ("04_chuong_v_yeu_cau_chung", "05_chuong_v_tskt")
VAI_TRO_CHUAN = ("phụ kiện tiêu chuẩn", "tài liệu")
MUA_NGOAI = "mua ngoài"


def yeu_cau_cua_phan(kq: dict, ma_phan: str) -> list[dict]:
    """Yêu cầu kỹ thuật của phần (và phần chung cả gói ở Chương V), mỗi thông số một mục có `id` riêng."""
    out = []
    for y in kq["yeu_cau"]:
        if y["nhom"] not in NHOM or y.get("chunk") not in CHUNK or y.get("phan_lo") not in (ma_phan, None, ""):
            continue
        ts = y.get("thong_so") or [{}]
        for i, t in enumerate(ts, 1):
            out.append({
                "id": y["id"] if len(ts) == 1 else f"{y['id']}.{i}", "block_id": y["block_id"],
                "chung_ca_goi": not y.get("phan_lo"), "nhom": t.get("nhom_yc") or y["nhom"],
                "bo_phan": t.get("bo_phan") or y.get("nhom_phu") or "", "noi_dung": y["noi_dung"],
                "nguyen_van": t.get("quote") or y["quote"], "nguon": y.get("nguon", ""),
                "tham_so": t.get("tham_so"), "toan_tu": t.get("toan_tu"), "gia_tri": t.get("gia_tri"),
                "don_vi": t.get("don_vi"), "dieu_kien_do": t.get("dieu_kien_do"),
                "needs_review": bool(y.get("needs_review")),
            })
    return out


def dau_van_tay(yc: list[dict]) -> str:
    """Mã băm phần yêu cầu: trích lại HSMT thì mã yêu cầu có thể đổi nghĩa, đề xuất cũ không dùng được nữa."""
    return hashlib.sha256(json.dumps(yc, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def cau_hinh_chuan(conn, ma_model: str) -> list[dict]:
    """Dòng cấu hình chuẩn hãng bản khóa mới nhất, kèm trạng thái bằng chứng từ thư viện đoạn (2.2)."""
    them = {r[0]: r[1:] for r in conn.execute(
        "SELECT id, parent_id IS NULL, vai_tro, hang, xuat_xu, so_luong, don_vi, delta FROM dong_cau_hinh"
        " WHERE giai_doan='chuan_hang' AND ma_phan=?", (ma_model,))}
    out = []
    for d in dcat.bang(conn, ma_model):
        chinh, vai_tro, hang, xx, sl, dv, ghi_chu = them[d["id"]]
        out.append({"id": d["id"], "ten": d["ten"], "model": d["model"], "ma_hang": d["ma_hang"],
                    "may_chinh": bool(chinh), "vai_tro": vai_tro or "", "hang": hang or "", "xuat_xu": xx or "",
                    "so_luong": sl, "don_vi": dv or "", "ghi_chu": ghi_chu or "", "trang_thai": d["trang_thai"],
                    "bang_chung": [b["mo_ta"] for b in d["bang_chung"]]})
    return out


def chuan_bi(conn, kq: dict, ma_phan: str, ma_model: str) -> dict:
    """Phiếu việc cho người/LLM điền đề xuất. Đề xuất chép lại `ma_phan`, `ma_model`, `dau_van_tay`."""
    yc, chuan = yeu_cau_cua_phan(kq, ma_phan), cau_hinh_chuan(conn, ma_model)
    if not any(not y["chung_ca_goi"] for y in yc):
        return {"loi": [f"không có yêu cầu kỹ thuật nào của {ma_phan}"]}
    if not chuan:
        return {"loi": [f"chưa có cấu hình chuẩn hãng đã khóa của {ma_model}"]}
    tai_lieu = [{"file": f.rsplit("/", 1)[-1], "so_trang": n, "trang_anh": json.loads(a), "loai_nguon": lo}
                for f, n, a, lo in conn.execute(
                    "SELECT file, so_trang, trang_anh, loai_nguon FROM kho_tai_lieu JOIN kho_tai_lieu_model"
                    " USING (sha256) WHERE ma_model=? ORDER BY file", (ma_model,))]
    return {"ma_tbmt": kq["ma_tbmt"], "ma_phan": ma_phan, "ma_model": ma_model, "dau_van_tay": dau_van_tay(yc),
            "yeu_cau": yc, "cau_hinh_chuan": chuan, "tai_lieu": tai_lieu}


def _la_chuan(c: dict) -> bool:
    return c["may_chinh"] or c["vai_tro"] in VAI_TRO_CHUAN or (
        c["vai_tro"] == "phần mềm" and "tùy chọn" not in c["ghi_chu"].lower())


def dung(conn, yc: list[dict], dx: dict) -> dict:
    """Đề xuất → dòng cấu hình chào. Trả {dong, bo, phu_thuoc, loi}; có `loi` thì phải sửa đề xuất rồi chạy lại."""
    theo_id = {y["id"]: y for y in yc}
    chuan = {c["id"]: c for c in cau_hinh_chuan(conn, dx["ma_model"])}
    chon = {c["id"]: c for c in dx.get("chon", [])}
    bo = {b["id"]: b for b in dx.get("bo", [])}
    ngoai = dx.get("mua_ngoai", [])
    loi = [f"không có dòng chuẩn hãng {i}" for i in [*chon, *bo] if i not in chuan]
    loi += [f"{chuan[i]['ten']}: vừa chọn vừa bỏ" for i in chon if i in bo and i in chuan]
    loi += [f"{chuan[i]['ten']}: bỏ dòng chuẩn mà không ghi ly_do" for i, b in bo.items()
            if i in chuan and not (b.get("ly_do") or "").strip()]
    loi += [f"{chuan[i]['ten']}: không bỏ được máy chính" for i in bo if i in chuan and chuan[i]["may_chinh"]]
    # dòng chuẩn chưa ai xét thì không tự thêm, không tự bỏ (nhiều model có dòng "chọn 1 trong các loại")
    loi += [f"{c['ten']} {c['model']} ({i}): dòng chuẩn hãng chưa được chọn hay bỏ".replace("  ", " ")
            for i, c in chuan.items() if _la_chuan(c) and not c["may_chinh"] and i not in chon and i not in bo]
    for x in [*chon.values(), *ngoai]:
        loi += [f"{x.get('ten') or x.get('id')}: không có yêu cầu {i}" for i in x.get("yeu_cau", []) if i not in theo_id]
    loi += [f"{m.get('ten')}: món phụ thuộc máy phải ghi ly_do" for m in ngoai
            if m.get("phu_thuoc_may") and not (m.get("ly_do") or "").strip()]
    # dòng hãng gộp nhiều mã ("YO-60IY1 / YO-60IY2"): `ma` nêu mã được chọn
    loi += [f"{chuan[i]['ten']}: không có mã {m}" for i, x in chon.items() if i in chuan for m in x.get("ma", [])
            if m not in re.split(r"\s*[/,]\s*", f"{chuan[i]['model']},{chuan[i]['ma_hang']}")]
    if loi:
        return {"dong": [], "bo": [], "phu_thuoc": {}, "loi": loi}

    dong = []
    for i, c in chuan.items():
        if i not in chon and not c["may_chinh"]:
            continue
        ma = chon.get(i, {}).get("yeu_cau", [])
        nhan = "Máy chính" if c["may_chinh"] else "Chuẩn hãng" if _la_chuan(c) else "Thêm so với chuẩn hãng"
        sl, dv, ghi = _so_luong([theo_id[x] for x in ma], c)
        ma_chon = chon.get(i, {}).get("ma")
        ma_hang = f"mã hàng {c['ma_hang']}" if c["ma_hang"] and not ma_chon else ""
        dong.append({**c, "model": " / ".join(ma_chon) if ma_chon else c["model"], "yeu_cau": ma, "so_luong": sl, "don_vi": dv, "delta": nhan, "phu_thuoc_may": False,
                     "can_xem": bool(chon.get(i, {}).get("can_xem")),
                     "ghi_chu": _noi(f"[{nhan}]", ghi, ma_hang, chon.get(i, {}).get("ghi_chu"), c["ghi_chu"])})
    for m in ngoai:
        sl, dv, ghi = _so_luong([theo_id[x] for x in m.get("yeu_cau", [])], {})
        canh_bao = f"LƯU Ý, phụ thuộc máy: {m['ly_do']}" if m.get("phu_thuoc_may") else ""
        dong.append({"id": None, "ten": m["ten"], "model": "", "ma_hang": "", "may_chinh": False,
                     "vai_tro": MUA_NGOAI, "hang": "", "xuat_xu": "", "so_luong": sl, "don_vi": dv,
                     "trang_thai": dcat.CHUA_CO, "bang_chung": [], "yeu_cau": m.get("yeu_cau", []),
                     "thong_so": m.get("thong_so", []), "delta": "Mua ngoài",
                     "phu_thuoc_may": bool(m.get("phu_thuoc_may")),
                     "ghi_chu": _noi("[Mua ngoài] chưa có bằng chứng", ghi, canh_bao, m.get("ghi_chu"))})
    pt = phu_thuoc.kiem([(d["may_chinh"], phu_thuoc._nfc(f"{d['ten']} | {d['model']} | {d['ma_hang']}"))
                         for d in dong], phu_thuoc.doc_luat())
    return {"dong": dong, "bo": [{**chuan[i], "ly_do": b["ly_do"]} for i, b in bo.items()], "phu_thuoc": pt,
            "loi": []}


def _noi(*s) -> str:
    return "; ".join(x.strip() for x in s if x and x.strip())


def _so_luong(yc: list[dict], c: dict) -> tuple[float, str, str]:
    """(số lượng, đơn vị, ghi chú): lấy theo dòng cấu hình của HSMT; không gắn yêu cầu nào thì theo tài liệu hãng."""
    for y in yc:
        if y["nhom"] == "cau_hinh" and y["toan_tu"] in (">=", "=") and (v := _dau(y["gia_tri"])) is not None:
            return max(v, c.get("so_luong") or 0), y["don_vi"] or c.get("don_vi") or "", ""
    if c.get("so_luong"):
        return c["so_luong"], c.get("don_vi") or "", ""
    return 1.0, c.get("don_vi") or "", "số lượng tạm ghi 1 theo máy: tài liệu hãng và HSMT không ghi"


def _dau(gia_tri) -> float | None:
    try:
        return doc_so(str(gia_tri).strip().lstrip("≥>= ").split()[0])
    except (IndexError, ValueError):
        return None


def _ma(model: str | None) -> set[str]:
    """Các mã có chữ và số trong ô model: 'JC-906P + BR-903P (IEC)' → {'JC-906P', 'BR-903P'}."""
    return {t for t in re.findall(r"[\w./-]+", (model or "").upper()) if re.search(r"\d", t) and len(t) > 2}


def khac_ban_khoa(conn, ma_tbmt: str, ma_phan: str, dong: list[dict]) -> dict:
    """So với bản cấu hình chào đã khóa mới nhất: trùng một mã model, hoặc cùng không có mã và trùng tên."""
    pb = conn.execute("SELECT MAX(phien_ban) FROM dong_cau_hinh WHERE ma_tbmt=? AND ma_phan=? AND giai_doan='chao'",
                      (ma_tbmt, ma_phan)).fetchone()[0]
    if not pb:
        return {"phien_ban": None}
    cu = conn.execute("SELECT ten_goc, model, so_luong FROM dong_cau_hinh WHERE ma_tbmt=? AND ma_phan=?"
                      " AND giai_doan='chao' AND phien_ban=? ORDER BY id", (ma_tbmt, ma_phan, pb)).fetchall()
    moi = [(d["ten"], d["model"], d["so_luong"]) for d in dong]
    trung = lambda x, y: bool(_ma(x[1]) & _ma(y[1])) if _ma(x[1]) or _ma(y[1]) else x[0].lower() == y[0].lower()
    ten = lambda x: " | ".join(t for t in x[:2] if t)
    return {"phien_ban": pb, "them": [ten(x) for x in moi if not any(trung(x, y) for y in cu)],
            "bot": [ten(y) for y in cu if not any(trung(x, y) for x in moi)],
            "doi_so_luong": [f"{ten(x)}: {y[2]:g} → {x[2]:g}" for x in moi for y in cu
                             if trung(x, y) and y[2] is not None and y[2] != x[2]]}
