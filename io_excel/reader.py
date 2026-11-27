"""Đọc file lịch trực theo bố cục mẫu của Khoa Sản.

Bố cục: dòng có ô A = "TT" là dòng tiêu đề; dòng ngay dưới là dòng ngày.
Cột ngày bắt đầu từ cột E và kéo dài tới khi dòng ngày hết dữ liệu.
Mỗi nhân sự một dòng: cột B = tên khối (ô gộp), cột C = mã nhân viên, cột D = chức danh.
Bảng nhân sự kết thúc ở dòng tổng hợp (ô A = "AD", "D", "N" hoặc "total").
Sheet "Thang_truoc" (nếu có) ghi các ngày cuối của lịch tháng trước.
Ngày lễ: cột ngày được tô tím hồng (ô thứ/ngày ở đầu cột, hoặc phần lớn các ô trong cột).
CN bị gọi vào trực: ô ghi N và tô xanh dương (người trực CN bị gọi vào làm ca N, như khoa đánh dấu).
"""
from __future__ import annotations

import colorsys
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles.colors import COLOR_INDEX

from roster_core.data_builder import RawRoster, RawRow
from roster_core.models import InputError

from .template import CF_COLORS, C_SUB_LEAD, HISTORY_SHEET, HOLIDAY_FILL

MAX_BYTES = 5 * 1024 * 1024
FIRST_DAY_COL = 5          # cột E
SUMMARY_LABELS = {"AD", "D", "N", "total", "TOTAL", "Total"}
EMPTY = {"", "•", "·"}
# Màu do mã ca quyết định (máy tự tô lại), không coi là màu tô thêm của người dùng.
# E7E6E6, A9D08E: màu cuối tuần của bản ghi file cũ (trước 19/11/2026).
DERIVED_FILLS = {c[-6:] for c in CF_COLORS.values()} | {C_SUB_LEAD[-6:], "E7E6E6", "A9D08E", "FFFFFF"}
# Ngày lễ: khoa tô tím hồng cả cột. Nhận theo sắc màu (tím → hồng), không theo một mã màu cố định,
# để file tô bằng màu tím hồng khác vẫn đọc được. Màu tím của ô P (B4A7E5) nằm ngoài khoảng này.
HOLIDAY_HUE = (265.0, 345.0)
HOLIDAY_SHARE = 0.6        # tỉ lệ ô nhân sự trong cột phải tô tím hồng khi ô đầu cột không tô
# CN bị gọi vào làm N: khoa tô ô "BLUE". Nhận theo sắc xanh dương, không theo một mã màu cố định.
CALL_IN_HUE = (185.0, 250.0)
_THEME_ORDER = ["lt1", "dk1", "lt2", "dk2", "accent1", "accent2", "accent3", "accent4", "accent5", "accent6",
                "hlink", "folHlink"]


@dataclass
class SheetLayout:
    """Phần trình bày của file (không dùng để xếp lịch): tiêu đề, màu tô thêm, chú thích."""
    dept: str = ""
    title: str = ""
    notes: list[str] = field(default_factory=list)               # dòng chú thích ca, loại hợp đồng
    fills: dict[tuple[str, int], str] = field(default_factory=dict)   # (mã NV, ngày) -> "RRGGBB"
    name_fills: dict[str, str] = field(default_factory=dict)     # mã NV -> màu ô tên (Lead)
    legend: list[tuple[str, str]] = field(default_factory=list)  # ("RRGGBB", chú thích)
    holiday_fills: dict[int, str] = field(default_factory=dict)  # ngày lễ (chỉ số ngày) -> màu tô của cột


def _as_date(v) -> date | None:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, (int, float)) and 20000 < v < 80000:          # số ngày kiểu Excel
        return date(1899, 12, 30) + timedelta(days=int(v))
    if isinstance(v, str):
        m = re.fullmatch(r"=\s*DATE\((\d{4}),\s*(\d{1,2}),\s*(\d{1,2})\)", v.strip(), re.I)
        if m:
            return date(int(m[1]), int(m[2]), int(m[3]))
    return None


def _code(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return None if s in EMPTY else s


def _check_file(p: Path) -> None:
    if p.suffix.lower() != ".xlsx":
        raise InputError([f"Chỉ nhận file .xlsx (không nhận macro). File: {p.name}"])
    if p.stat().st_size > MAX_BYTES:
        raise InputError([f"File quá lớn ({p.stat().st_size // 1024} KB), tối đa {MAX_BYTES // 1024} KB."])


def read_roster(path: str | Path) -> RawRoster:
    p = Path(path)
    _check_file(p)
    wb_v = load_workbook(p, data_only=True)     # giá trị đã tính (nếu Excel đã lưu)
    wb_f = load_workbook(p, data_only=False)    # công thức
    ws_v, ws_f = wb_v.worksheets[0], wb_f.worksheets[0]

    header = next((r for r in range(1, 30) if str(ws_v.cell(r, 1).value or "").strip() == "TT"), None)
    if header is None:
        raise InputError(["Không tìm thấy dòng tiêu đề (ô cột A ghi 'TT')."])
    date_row = header + 1

    days: list[date] = []
    cols: list[int] = []
    col = FIRST_DAY_COL
    while True:
        v = ws_v.cell(date_row, col).value
        f = ws_f.cell(date_row, col).value
        if v is None and f is None:
            break
        d = _as_date(v) or _as_date(f)
        if d is None and days and isinstance(f, str) and f.startswith("="):
            d = days[-1] + timedelta(days=1)       # công thức kiểu =E5+1 chưa có giá trị đã tính
        if d is None:
            raise InputError([f"Ô {ws_v.cell(date_row, col).coordinate}: không đọc được ngày."])
        days.append(d)
        cols.append(col)
        col += 1

    rows: list[RawRow] = []
    block = ""
    r = date_row + 1
    while r <= ws_v.max_row:
        a = str(ws_v.cell(r, 1).value or "").strip()
        if a in SUMMARY_LABELS:
            break
        b = str(ws_v.cell(r, 2).value or "").strip()
        if b:
            block = b                               # ô gộp: giá trị nằm ở dòng đầu khối
        code = str(ws_v.cell(r, 3).value or "").strip()
        if code:
            cells = [_code(ws_v.cell(r, c).value) for c in cols]
            rows.append(RawRow(row=r, code=code, title=str(ws_v.cell(r, 4).value or "").strip(),
                               cells=cells, block=block))
        r += 1

    history, history_days = _read_history(wb_v)
    theme = _theme_colors(wb_v)
    staff_rows = [r.row for r in rows]
    holidays = [days[i] for i, col in enumerate(cols) if _holiday_color(ws_v, col, date_row, staff_rows, theme)]
    called_in = [(r.code, d) for r in rows for d, col in enumerate(cols)
                 if r.cells[d] == "N" and is_call_in_color(fill_color(ws_v.cell(r.row, col), theme))]
    return RawRoster(days=days, day_columns=cols, rows=rows, date_row=date_row,
                     history=history, history_days=history_days, holidays=holidays, called_in=called_in)


def _theme_colors(wb) -> list[str]:
    """Bảng màu theme của file, theo chỉ số màu theme của Excel (0 = lt1, 1 = dk1, ...)."""
    xml = wb.loaded_theme
    if not xml:
        return []
    if isinstance(xml, bytes):
        xml = xml.decode("utf-8", "ignore")
    m = re.search(r"<a:clrScheme.*?</a:clrScheme>", xml, re.S)
    if not m:
        return []
    found = dict(re.findall(r'<a:(dk1|lt1|dk2|lt2|accent[1-6]|hlink|folHlink)>\s*'
                            r'<a:(?:srgbClr val|sysClr[^>]*?lastClr)="([0-9A-Fa-f]{6})"', m.group(0)))
    return [found.get(k, "").upper() for k in _THEME_ORDER]


def _tint(rgb: str, tint: float) -> str:
    r, g, b = (int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, lum, s = colorsys.rgb_to_hls(r, g, b)
    lum = lum * (1 + tint) if tint < 0 else lum * (1 - tint) + tint
    return "".join(f"{round(x * 255):02X}" for x in colorsys.hls_to_rgb(h, lum, s))


def fill_color(cell, theme: list[str] | None = None) -> str | None:
    """Màu nền "RRGGBB" của ô: màu RGB, màu trong bảng 56 màu cũ của Excel, hoặc màu theme (kể cả độ nhạt)."""
    f = cell.fill
    if f is None or f.fill_type != "solid" or f.fgColor is None:
        return None
    c = f.fgColor
    rgb = None
    if c.type == "rgb":
        rgb = str(c.rgb or "")[-6:].upper()
    elif c.type == "indexed" and c.indexed is not None and 0 <= c.indexed < len(COLOR_INDEX):
        rgb = COLOR_INDEX[c.indexed][-6:].upper()
    elif c.type == "theme" and theme and c.theme is not None and 0 <= c.theme < len(theme) and theme[c.theme]:
        rgb = _tint(theme[c.theme], float(c.tint or 0))
    return rgb if rgb and re.fullmatch(r"[0-9A-F]{6}", rgb) else None


def is_holiday_color(rgb: str | None) -> bool:
    """Màu tím hồng (sắc tím → hồng, không quá nhạt): màu khoa tô cột ngày lễ."""
    if not rgb:
        return False
    r, g, b = (int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return s >= 0.1 and v >= 0.45 and HOLIDAY_HUE[0] <= h * 360 <= HOLIDAY_HUE[1]


def is_call_in_color(rgb: str | None) -> bool:
    """Màu xanh dương (không quá nhạt): màu khoa tô ô CN bị gọi vào làm ca N."""
    if not rgb:
        return False
    r, g, b = (int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return s >= 0.25 and v >= 0.45 and CALL_IN_HUE[0] <= h * 360 <= CALL_IN_HUE[1]


def _holiday_color(ws, col: int, date_row: int, staff_rows: list[int], theme: list[str]) -> str | None:
    """Màu tím hồng của cột ngày nếu cột được tô như ngày lễ, không thì None."""
    for r in (date_row - 1, date_row):
        f = fill_color(ws.cell(r, col), theme)
        if is_holiday_color(f):
            return f
    if not staff_rows:
        return None
    hits = [f for r in staff_rows if is_holiday_color(f := fill_color(ws.cell(r, col), theme))]
    return hits[0] if len(hits) >= HOLIDAY_SHARE * len(staff_rows) else None


def _read_history(wb) -> tuple[dict[str, list[str | None]], list[date]]:
    if HISTORY_SHEET not in wb.sheetnames:
        return {}, []
    hs = wb[HISTORY_SHEET]
    hdays: list[date] = []
    c = 2
    while (d := _as_date(hs.cell(2, c).value)) is not None:
        hdays.append(d)
        c += 1
    history: dict[str, list[str | None]] = {}
    for r in range(3, hs.max_row + 1):
        code = str(hs.cell(r, 1).value or "").strip()
        if code:
            history[code] = [_code(hs.cell(r, 2 + j).value) for j in range(len(hdays))]
    return history, hdays


def _rgb(cell) -> str | None:
    f = cell.fill
    if f is None or f.fill_type != "solid" or f.fgColor is None or f.fgColor.type != "rgb":
        return None
    rgb = str(f.fgColor.rgb or "")[-6:].upper()
    return rgb if re.fullmatch(r"[0-9A-F]{6}", rgb) else None


def read_layout(path: str | Path, raw: RawRoster) -> SheetLayout:
    """Đọc phần trình bày: tên khoa, tên lịch, màu tô thêm ở ô lịch, màu ô tên, chú thích màu."""
    p = Path(path)
    _check_file(p)
    wb = load_workbook(p, data_only=True)
    ws = wb.worksheets[0]
    out = SheetLayout()
    head = (raw.date_row or 5) - 1
    theme = _theme_colors(wb)
    holidays = set(raw.holidays)
    for d, col in enumerate(raw.day_columns):
        if raw.days[d] in holidays:
            out.holiday_fills[d] = _holiday_color(ws, col, raw.date_row or 5, [r.row for r in raw.rows],
                                                  theme) or HOLIDAY_FILL[-6:]
    out.dept = str(ws.cell(1, 2).value or "").strip()
    for r in range(1, head):
        for c in range(1, min(ws.max_column, 60) + 1):
            v = ws.cell(r, c).value
            if isinstance(v, str) and "LỊCH TRỰC" in v.upper() and not out.title:
                out.title = v.strip()
            elif isinstance(v, str) and v.strip() and (r, c) != (1, 2) and len(out.notes) < 3:
                out.notes.append(v.strip())
    for row in raw.rows:
        nf = _rgb(ws.cell(row.row, 3))
        if nf and nf != "FFFFFF":
            out.name_fills[row.code] = nf
        for d, col in enumerate(raw.day_columns):
            f = _rgb(ws.cell(row.row, col))
            if f and f not in DERIVED_FILLS:
                out.fills[row.code, d] = f
    # Chú thích màu: các ô cột C ngay dưới ô "Hiển thị màu", có màu nền và chữ
    last = raw.rows[-1].row if raw.rows else head
    for r in range(last + 1, min(ws.max_row, last + 60) + 1):
        if str(ws.cell(r, 3).value or "").strip().lower() == "hiển thị màu":
            rr = r + 1
            while rr <= ws.max_row:
                text = str(ws.cell(rr, 3).value or "").strip()
                color = _rgb(ws.cell(rr, 3))
                if not text or not color:
                    break
                out.legend.append((color, text))
                rr += 1
            break
    return out
