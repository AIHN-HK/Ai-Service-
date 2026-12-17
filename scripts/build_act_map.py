"""Tách Bản đồ thế giới nghề nghiệp (ACT) từ PDF nghiệp vụ ra JSON.

Nguồn: knowledge-ingestion-service/realdata/QUY TRÌNH HƯỚNG NGHIỆP.docx.pdf, trang 15-23
(phần học sinh). Kết quả: data/knowledge/act_map.json

Chạy:  PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe scripts/build_act_map.py
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

import pypdf

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT.parent / "knowledge-ingestion-service" / "realdata" / "QUY TRÌNH HƯỚNG NGHIỆP.docx.pdf"
OUT = ROOT / "data" / "knowledge" / "act_map.json"
PAGES = range(14, 23)  # 0-index: trang 15..23

# Khối ngành -> nhóm Holland tương ứng (PDF tr.14)
KHOI_HOLLAND = {
    "QUẢN TRỊ": "E",
    "VẬN HÀNH": "C",
    "KỸ THUẬT": "R",
    "KHOA HỌC": "I",
    "NGHỆ THUẬT": "A",
    "DỊCH VỤ XÃ HỘI": "S",
}
KHOI_TEN = {
    "E": "Quản trị & Bán hàng",
    "C": "Vận hành kinh doanh",
    "R": "Kỹ thuật",
    "I": "Khoa học & Công nghệ",
    "A": "Nghệ thuật",
    "S": "Dịch vụ xã hội",
}

RE_KHOI = re.compile(r"^\d\.\s*KHỐI NGÀNH\b(.*)$")
RE_NHOM = re.compile(r"^([A-Z])\.\s+(.+?):?\s*$")
# Tên tiếng Anh bắt đầu ở "(" đầu tiên theo sau là một từ ASCII, vd "(Applied Arts (Visual))"
RE_EN_START = re.compile(r"\s*\((?=[A-Za-z]+[\s&),-])")
# PDF không có các nhóm này (khối Kỹ thuật của ACT gốc có K-N)
THIEU_TRONG_NGUON = ["K", "L", "M", "N"]
RE_NGHE = re.compile(r"^(.+?)\s*\(([RIASEC]{2,3})\)\s*$")
# Một dòng có thể chứa nhiều nghề: "Bác sĩ gây mê (IRS) Nha sĩ (IRS)"
RE_NGHE_ITER = re.compile(r"(.+?)\s*\(([RIASEC]{2,3})\)")


def _lines() -> list[str]:
    reader = pypdf.PdfReader(str(PDF))
    out: list[str] = []
    for i in PAGES:
        text = reader.pages[i].extract_text(extraction_mode="layout") or ""
        # dấu tổ hợp đôi khi bị tách khỏi chữ cái bằng khoảng trắng: "co ̛ sở" -> "cơ sở"
        text = re.sub(r"[ \t]+([\u0300-\u036f])", r"\1", text)
        text = unicodedata.normalize("NFC", text)
        for raw in text.splitlines():
            line = re.sub(r"\s+", " ", raw).strip()
            if line:
                out.append(line)
    return out


def _khoi_id(header: str) -> str | None:
    up = header.upper()
    for key, letter in KHOI_HOLLAND.items():
        if key in up:
            return letter
    return None


def build() -> dict:
    khoi_list: list[dict] = []
    cur_khoi: dict | None = None
    cur_nhom: dict | None = None
    pending = ""  # dòng nghề bị xuống dòng, chưa có mã
    started = False

    for line in _lines():
        m = RE_KHOI.match(line)
        if m:
            kid = _khoi_id(m.group(1))
            if kid is None:
                print(f"! Không nhận ra khối: {line}", file=sys.stderr)
                continue
            started = True
            cur_khoi = {"id": kid, "ten": KHOI_TEN[kid], "nhom": []}
            khoi_list.append(cur_khoi)
            cur_nhom, pending = None, ""
            continue
        if not started or cur_khoi is None:
            continue
        m = RE_NHOM.match(line)
        if m and not RE_NGHE.match(line):
            rest = m.group(2).rstrip(":").strip()
            cut = RE_EN_START.search(rest)
            ten = rest[: cut.start()].strip() if cut else rest
            ten_en = rest[cut.end():].rstrip(":").strip() if cut else ""
            ten_en = ten_en[:-1] if ten_en.count(")") > ten_en.count("(") else ten_en
            cur_nhom = {"chu": m.group(1), "ten": ten, "ten_en": ten_en, "nghe": []}
            cur_khoi["nhom"].append(cur_nhom)
            pending = ""
            continue
        if cur_nhom is None:
            continue
        candidate = f"{pending} {line}".strip() if pending else line
        end = 0
        for m in RE_NGHE_ITER.finditer(candidate):
            cur_nhom["nghe"].append({"ten": m.group(1).strip(" ,;"), "ma": m.group(2)})
            end = m.end()
        rest = candidate[end:].strip()
        pending = rest if len(rest) < 200 else ""  # phần chưa có mã: chờ dòng sau
    return {
        "nguon": "QUY TRÌNH HƯỚNG NGHIỆP.docx.pdf, tr.15-23 (ACT 2009, bản dịch Phoenix Ho 2018)",
        "holland_to_khoi": {k: v for k, v in KHOI_TEN.items()},
        "thieu_trong_nguon": THIEU_TRONG_NGUON,
        "khoi": khoi_list,
    }


def main() -> int:
    data = build()
    letters = [n["chu"] for k in data["khoi"] for n in k["nhom"]]
    for k in data["khoi"]:
        print(f"Khối {k['id']} {k['ten']}: " + ", ".join(f"{n['chu']}({len(n['nghe'])})" for n in k["nhom"]))
    missing = sorted(set("ABCDEFGHIJKLMNOPQRSTUVWXYZ") - set(letters) - set(THIEU_TRONG_NGUON))
    empty = [n["chu"] for k in data["khoi"] for n in k["nhom"] if not n["nghe"]]
    print(f"Tổng: {len(data['khoi'])} khối, {len(letters)} nhóm, "
          f"{sum(len(n['nghe']) for k in data['khoi'] for n in k['nhom'])} nghề")
    if missing:
        print(f"! Thiếu nhóm: {missing}")
    if empty:
        print(f"! Nhóm không có nghề: {empty}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {OUT.relative_to(ROOT)}")
    return 1 if (missing or empty or len(data["khoi"]) != 6) else 0


if __name__ == "__main__":
    sys.exit(main())
