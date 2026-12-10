"""Chấm kết quả trích yêu cầu của một HSMT với golden set, ghi điểm theo commit.

    python eval/run.py HSMT-HSDT/IB2600622367 --golden project-docs/golden/IB2600622367-gan-nhan.xlsx

Cần chạy trước: bid parse → bid extract-prepare → (LLM trích từng lô) → bid extract-check.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bid_core.extract.cham import cham, doc_golden
from bid_core.extract.goi import load_goi, parsed_dir_of


def _commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "khong-ro"


def run(pkg_dir: str, golden: str, out_dir: Path | None = None) -> dict:
    kq_path = parsed_dir_of(pkg_dir) / "extract" / "ket_qua.json"
    if not kq_path.exists():
        raise FileNotFoundError(f"Chưa có {kq_path}. Chạy bid extract-check {pkg_dir} trước.")
    kq = json.loads(kq_path.read_text(encoding="utf-8"))
    try:  # thứ tự khối để nhận lệch khối; thiếu kết quả parse thì chấm đúng block_id
        goi = load_goi(pkg_dir)
        vi_tri = {b: (k.tai_lieu, goi.vi_tri[b]) for b, k in goi.khoi.items()}
    except FileNotFoundError:
        vi_tri = None
    diem = cham(kq, doc_golden(golden, kq["ma_tbmt"]), vi_tri)
    rec = {
        "ma_tbmt": kq["ma_tbmt"], "ngay": datetime.now().astimezone().date().isoformat(),
        "thoi_diem": datetime.now().astimezone().isoformat(timespec="seconds"), "commit": _commit(),
        "phien_ban_prompt": kq.get("phien_ban_prompt"), "model": kq.get("model"),
        "parser_version": kq.get("parser_version"), "golden": Path(golden).name, **diem,
    }
    out_dir = out_dir or ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"{kq['ma_tbmt']}__{rec['ngay']}__{rec['commit']}.json"
    p.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    rec["file"] = str(p)
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pkg_dir")
    ap.add_argument("--golden", required=True)
    a = ap.parse_args(argv)
    rec = run(a.pkg_dir, a.golden)
    print(json.dumps({k: v for k, v in rec.items() if k != "chi_tiet"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
