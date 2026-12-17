"""HSMT sửa đổi (hạng mục 1.14): so hai bản E-HSMT đã parse, đánh dấu yêu cầu bị ảnh hưởng.

So theo **nội dung**, không theo số thứ tự: khối của từng tài liệu được dóng bằng `SequenceMatcher`, nên bản sửa
chèn hay bớt dòng (CV:n, WF:trang.n lệch số) vẫn ghép đúng cặp khối. Khác nhau chỉ ở khoảng trắng thì coi là
không đổi. Yêu cầu đã trích (`_parsed/extract/ket_qua.json` của bản nào có) chạm vào khối đổi/thêm/bớt thì được
đánh dấu "cần xem lại" kèm nội dung cũ → mới; code không tự sửa yêu cầu.
"""

from __future__ import annotations

import json
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from bid_core.extract.goi import GoiDaParse, load_goi, parsed_dir_of


def _chuan(s: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s))


def so_sanh(cu: GoiDaParse, moi: GoiDaParse) -> dict:
    """Dóng khối hai bản theo từng tài liệu. Trả các khối đổi / thêm / bớt và ánh xạ id cũ → id mới."""
    doi: list[dict] = []
    them: list[dict] = []
    bot: list[dict] = []
    anh_xa: dict[str, str] = {}
    for tl in list(dict.fromkeys([*cu.theo_tai_lieu, *moi.theo_tai_lieu])):
        a = cu.theo_tai_lieu.get(tl, [])
        b = moi.theo_tai_lieu.get(tl, [])
        sm = SequenceMatcher(None, [_chuan(k.van_ban) for k in a], [_chuan(k.van_ban) for k in b], autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                anh_xa.update({a[i].block_id: b[j].block_id for i, j in zip(range(i1, i2), range(j1, j2))})
                continue
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                x, y = a[i1 + k], b[j1 + k]
                anh_xa[x.block_id] = y.block_id
                doi.append({"tai_lieu": tl, "block_id_cu": x.block_id, "block_id_moi": y.block_id,
                            "cu": x.van_ban, "moi": y.van_ban, "nguon": y.nguon})
            bot += [{"tai_lieu": tl, "block_id_cu": x.block_id, "cu": x.van_ban, "nguon": x.nguon}
                    for x in a[i1 + n:i2]]
            them += [{"tai_lieu": tl, "block_id_moi": y.block_id, "moi": y.van_ban, "nguon": y.nguon}
                     for y in b[j1 + n:j2]]
    lech = sum(k != v for k, v in anh_xa.items())
    return {"doi": doi, "them": them, "bot": bot, "anh_xa": anh_xa, "so_khoi_lech_so": lech}


def _khoi_cua_yc(goi: GoiDaParse, yc: dict) -> list[str]:
    """Khối mà yêu cầu chạm tới: block_id → block_id_cuoi của quote, cộng khối của từng thông số."""
    ids: list[str] = []

    def _dai(dau: str, cuoi: str | None) -> None:
        k = goi.khoi.get(dau)
        if not k:
            ids.append(dau)
            return
        ds = goi.theo_tai_lieu[k.tai_lieu]
        i = goi.vi_tri[dau]
        j = goi.vi_tri.get(cuoi, i) if cuoi else i
        ids.extend(x.block_id for x in ds[i:max(i, j) + 1])

    _dai(yc["block_id"], yc.get("block_id_cuoi"))
    for ts in yc.get("thong_so", []) or []:
        _dai(ts.get("block_id") or yc["block_id"], ts.get("block_id_cuoi"))
    return list(dict.fromkeys(ids))


def danh_dau(goi: GoiDaParse, ket_qua: dict, ss: dict, ben: str) -> list[dict]:
    """Yêu cầu (trích trên bản `ben` = "cu" | "moi") chạm khối đã đổi/bớt (bản cũ) hoặc đổi/thêm (bản mới)."""
    if ben == "cu":
        dd = {d["block_id_cu"]: ("doi", d) for d in ss["doi"]} | {d["block_id_cu"]: ("bi_bo", d) for d in ss["bot"]}
    else:
        dd = {d["block_id_moi"]: ("doi", d) for d in ss["doi"]} | {d["block_id_moi"]: ("them", d) for d in ss["them"]}
    out = []
    for yc in ket_qua.get("yeu_cau", []):
        cham = [(b, *dd[b]) for b in _khoi_cua_yc(goi, yc) if b in dd]
        if not cham:
            continue
        out.append({
            "id": yc.get("id"), "block_id": yc["block_id"], "noi_dung": yc.get("noi_dung", ""),
            "quote": yc.get("quote", ""), "trich_tren_ban": ben,
            "thay_doi": [{"block_id": b, "loai": loai, "cu": d.get("cu"), "moi": d.get("moi"),
                          "block_id_moi": d.get("block_id_moi") if ben == "cu" else b} for b, loai, d in cham],
            "trang_thai": "can_xem_lai_sua_doi",
        })
    return out


def _doc_ket_qua(goi_dir: Path) -> dict | None:
    p = parsed_dir_of(goi_dir) / "extract" / "ket_qua.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def chay(goi_moi: str | Path, goi_cu: str | Path) -> dict:
    """So bản mới với bản cũ, ghi `<bản mới>/_parsed/sua_doi.json` và `sua_doi.md`. Trả tóm tắt."""
    moi, cu = load_goi(goi_moi), load_goi(goi_cu)
    ss = so_sanh(cu, moi)
    yc: list[dict] = []
    khoi_them_chua_trich: list[str] = []
    for ben, goi, d in (("moi", moi, goi_moi), ("cu", cu, goi_cu)):
        kq = _doc_ket_qua(Path(d))
        if kq is None:
            continue
        yc += danh_dau(goi, kq, ss, ben)
        if ben == "moi":
            phu = {b for y in kq.get("yeu_cau", []) for b in _khoi_cua_yc(goi, y)}
            khoi_them_chua_trich = [d["block_id_moi"] for d in ss["them"] if d["block_id_moi"] not in phu]
    out = {
        "goi_moi": str(goi_moi), "goi_cu": str(goi_cu), "ma_tbmt": moi.ma_tbmt,
        "thong_ke": {"doi": len(ss["doi"]), "them": len(ss["them"]), "bot": len(ss["bot"]),
                     "so_khoi_lech_so": ss["so_khoi_lech_so"], "yeu_cau_can_xem_lai": len(yc)},
        "doi": ss["doi"], "them": ss["them"], "bot": ss["bot"],
        "yeu_cau_anh_huong": yc, "khoi_them_chua_trich": khoi_them_chua_trich,
    }
    pd = parsed_dir_of(goi_moi)
    (pd / "sua_doi.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (pd / "sua_doi.md").write_text(_md(out), encoding="utf-8")
    return {"thong_ke": out["thong_ke"], "file": [str(pd / "sua_doi.json"), str(pd / "sua_doi.md")]}


def _md(out: dict) -> str:
    t = out["thong_ke"]
    dong = [f"# HSMT sửa đổi {out['ma_tbmt']}", "",
            f"Khối đổi {t['doi']}, thêm {t['them']}, bớt {t['bot']}; yêu cầu cần xem lại {t['yeu_cau_can_xem_lai']}.",
            "Bản nháp do máy so, người duyệt quyết định.", "", "## Khối thay đổi", ""]
    for d in out["doi"]:
        dong += [f"- **{d['block_id_cu']} → {d['block_id_moi']}** ({d['nguon']})", f"  - Cũ: {d['cu']}",
                 f"  - Mới: {d['moi']}"]
    dong += [f"- **Thêm {d['block_id_moi']}**: {d['moi']}" for d in out["them"]]
    dong += [f"- **Bỏ {d['block_id_cu']}**: {d['cu']}" for d in out["bot"]]
    if out["yeu_cau_anh_huong"]:
        dong += ["", "## Yêu cầu cần xem lại", ""]
        dong += [f"- {y['id']} ({y['block_id']}, trích trên bản {y['trich_tren_ban']}): {y['noi_dung']}"
                 for y in out["yeu_cau_anh_huong"]]
    if out["khoi_them_chua_trich"]:
        dong += ["", "Khối mới chưa có yêu cầu nào trích: " + ", ".join(out["khoi_them_chua_trich"])]
    return "\n".join(dong) + "\n"
