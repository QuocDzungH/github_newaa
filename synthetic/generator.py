"""Sinh file lịch trực GIẢ LẬP theo đúng bố cục file mẫu Khoa Sản.

Chỉ dùng cấu trúc (dòng, cột, mã ca, công thức); không chứa dữ liệu thật.

    python -m synthetic.generator --scenario binh_thuong   -o data/vao_binh_thuong.xlsx
    python -m synthetic.generator --scenario thieu_nguoi   -o data/vao_thieu_nguoi.xlsx
    python -m synthetic.generator --scenario lich_tu_xep   -o data/lich_tu_xep.xlsx
"""
from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import PatternFill

from io_excel.template import (CF_COLORS, C_LEAD as _C_LEAD, C_TOTAL as _C_TOTAL, SheetRow, build_workbook,
                               paint_holidays)
from roster_core.period import month_title

FIXED_HC = [("HCT1", "HsT", "44"), ("HCT2", "Hs", "44"), ("HC1", "TGCS", "48"), ("HC2", "Hs", "48"),
            ("HC3", "TGCS", "48"), ("HC4", "Hs", "48"), ("HC5", "Hs", "48"), ("HC6", "HC", "48"), ("HC7", "HC", "48")]
NURSE_NAMES = ("LeadDD", "NV")                # (tiền tố người đứng đầu tua, tiền tố thành viên)


def inpatient_codes(names: tuple[str, str] = NURSE_NAMES) -> list[str]:
    """16 người nội trú, 4 tua x 4: Lead{g} rồi 3 thành viên. Bác sĩ: ("LeadBS", "BS") -> LeadBS1, BS1, BS2…"""
    lead, member = names
    return [f"{lead}{g}" if i == 0 else f"{member}{(g - 1) * 3 + i}" for g in range(1, 5) for i in range(4)]


INPATIENT = inpatient_codes()
OUTSIDE = [("OUT1", "Hs", True), ("OUT2", "HTCS", True), ("OUT3", "Hs", False), ("OUT4", "Hs", False), ("OUT5", "DD", False)]
RESERVE = {"OUT4", "OUT5"}
CODES = ["AD", "1/2", "D", "N", "16", "P", "CN", "M", "L", "B", "KH", "TL", "O"]
BLOCKS = ("Phòng khám/hành chính", "Nội trú", "Bên ngoài")
DEPT = "KHOA SẢN (DỮ LIỆU GIẢ LẬP)"


def dept_title(name: str = "") -> str:
    """Dòng tên khoa ở đầu file: "KHOA NHI (DỮ LIỆU GIẢ LẬP)". Không có tên thì dùng tên mặc định."""
    name = " ".join(name.replace("(giả lập)", "").split()).upper()
    return f"{name} (DỮ LIỆU GIẢ LẬP)" if name else DEPT
NOTES = [
    "Mã ca: AD = hành chính (8h); 1/2 = nửa buổi AD (4h); D = trực ngày 12h; N = trực đêm 12h; "
    "16 = ca 16h; P = nghỉ phép bù (tính 8h); CN = call N (không tính giờ).",
    "Tổng số giờ = 8×(AD+P) + 4×(1/2) + 12×(D+N) + 16×(ca 16h).",
    "Toàn bộ mã nhân viên và lịch trong file này là dữ liệu giả lập.",
]

# Màu của file mẫu (giữ tên cũ cho code và test đang dùng)
C_SUN = PatternFill("solid", fgColor=CF_COLORS["SUNDAY"])
C_LEAD = PatternFill("solid", fgColor=_C_LEAD)
C_LEAVE = PatternFill("solid", fgColor=CF_COLORS["P"])
C_TOTAL = PatternFill("solid", fgColor=_C_TOTAL)


def fixed_pattern(code: str, days: list[date]) -> list[str | None]:
    """Lịch hành chính mặc định: AD từ Thứ 2 đến Thứ 7 (hợp đồng 44h: Thứ 7 làm 1/2), nghỉ Chủ nhật."""
    contract = {c: k for c, _, k in FIXED_HC}.get(code)
    if contract is None:
        ad = dict((c, a) for c, _, a in OUTSIDE).get(code, False)
        return [("AD" if ad and d.weekday() != 6 else None) for d in days]
    return [None if d.weekday() == 6 else ("1/2" if contract == "44" and d.weekday() == 5 else "AD") for d in days]


def build(start: date, n_days: int, leaves: dict[tuple[str, int], str],
          filled: dict[tuple[str, int], str] | None = None,
          history: dict[str, list[str | None]] | None = None,
          holidays: list[date] | None = None, dept: str = DEPT,
          names: tuple[str, str] = NURSE_NAMES) -> Workbook:
    """holidays: ngày lễ, tô tím hồng cả cột như khoa làm (dòng hành chính ngày đó để trống)."""
    days = [start + timedelta(days=i) for i in range(n_days)]
    hol = {days.index(h) for h in holidays or [] if h in days}
    over = {**leaves, **(filled or {})}

    def cells(code: str, base: list[str | None]) -> list[str | None]:
        return [over.get((code, i), None if i in hol else base[i]) for i in range(n_days)]

    empty = [None] * n_days
    rows = [SheetRow(code, title, BLOCKS[0], cells(code, fixed_pattern(code, days))) for code, title, _ in FIXED_HC]
    rows += [SheetRow(code, "Hs", BLOCKS[1], cells(code, empty), kind="noi_tru", lead=code.startswith(names[0]))
             for code in inpatient_codes(names)]
    rows += [SheetRow(code, title, BLOCKS[2], cells(code, fixed_pattern(code, days)),
                      kind="du_phong" if code in RESERVE else "co_dinh") for code, title, _ in OUTSIDE]
    hdays = [start - timedelta(days=k) for k in range(max((len(v) for v in (history or {}).values()), default=0), 0, -1)]
    wb = build_workbook(days, rows, title=month_title(days), dept=dept, notes=NOTES,
                        history=history, history_days=hdays)
    if hol:
        paint_holidays(wb.worksheets[0], days, [days[i] for i in sorted(hol)])
    return wb


def random_leaves(n_days: int, start: date, seed: int, count: int) -> dict[tuple[str, int], str]:
    rnd = random.Random(seed)
    leaves: dict[tuple[str, int], str] = {}
    pool = INPATIENT[:]
    while len(leaves) < count:
        who = rnd.choice(pool)
        d = rnd.randrange(n_days)
        if (start + timedelta(days=d)).weekday() == 6:
            continue
        span = rnd.choice([1, 1, 2, 3])
        for k in range(span):
            if d + k < n_days and (start + timedelta(days=d + k)).weekday() != 6:
                leaves[who, d + k] = "P"
    # 1 người hành chính nghỉ 3 ngày
    for k in range(3):
        d = 16 + k
        if (start + timedelta(days=d)).weekday() != 6:
            leaves["HC5", d] = "P"
    return leaves


# Kịch bản bình thường: 23 ngày P cho 9 người, cùng số ngày P với file lịch tháng 12 của khoa (chỉ lấy con số).
NORMAL_SEED, NORMAL_COUNT = 27, 19


def normal_leaves(n_days: int, start: date) -> dict[tuple[str, int], str]:
    return random_leaves(n_days, start, NORMAL_SEED, NORMAL_COUNT)


def manual_roster(n_days: int, start: date) -> dict[tuple[str, int], str]:
    """Lịch 'xếp tay' theo nhịp D-N-nghỉ-nghỉ, có cài sẵn vài lỗi để demo validator."""
    grid: dict[tuple[str, int], str] = {}
    for g in range(4):
        members = INPATIENT[g * 4:(g + 1) * 4]
        for d in range(n_days):
            phase = (d - g) % 4
            code = {0: "D", 1: "N"}.get(phase)
            if code:
                for m in members:
                    grid[m, d] = code
        for d in range(n_days):
            if (d - g) % 4 == 2:            # mỗi ngày đúng 1 nhóm vừa trực N xong: Lead nhóm đó làm CN
                grid[members[0], d] = "CN"
    # Cài lỗi
    grid["NV2", 9] = "D"            # trực N ngày 9 (chỉ số 8) rồi D ngay hôm sau
    grid["NV2", 8] = "N"
    grid["LeadDD2", 5] = "P"        # Lead đang trực D xin nghỉ, không ai vào thay: tua thiếu người và thiếu Lead
    # Chủ nhật: 1 người nội trú làm AD, lấy từ nhóm đang ở ngày nghỉ thứ 2 sau ca N.
    # Lỗi cài sẵn: Chủ nhật đầu tiên không có ai làm AD.
    sundays = [d for d in range(n_days) if (start + timedelta(days=d)).weekday() == 6]
    for d in sundays[1:]:
        g = next(g for g in range(4) if (d - g) % 4 == 3)
        grid[INPATIENT[g * 4 + 1], d] = "AD"
    return grid


def main() -> None:
    ap = argparse.ArgumentParser(description="Sinh file lịch trực giả lập")
    ap.add_argument("--scenario", choices=["binh_thuong", "thieu_nguoi", "lich_tu_xep"], default="binh_thuong")
    ap.add_argument("--start", default="2026-11-26")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--seed", type=int, default=None, help="Mặc định: 27 cho binh_thuong, 7 cho thieu_nguoi")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    start = date.fromisoformat(a.start)

    if a.scenario == "binh_thuong":
        leaves = normal_leaves(a.days, start) if a.seed is None else random_leaves(a.days, start, a.seed, NORMAL_COUNT)
        wb = build(start, a.days, leaves)
    elif a.scenario == "thieu_nguoi":
        leaves = random_leaves(a.days, start, 7 if a.seed is None else a.seed, count=10)
        day = 15                                         # cả 4 Lead và NV10 cùng nghỉ một ngày
        for code in ("LeadDD1", "LeadDD2", "LeadDD3", "LeadDD4", "NV10"):
            leaves[code, day] = "P"
        wb = build(start, a.days, leaves)
    else:
        wb = build(start, a.days, {}, filled=manual_roster(a.days, start))

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    print(f"Đã tạo {out} (kịch bản: {a.scenario}, dữ liệu giả lập)")


if __name__ == "__main__":
    main()
