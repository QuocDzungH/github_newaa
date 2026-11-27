"""Tạo file lịch trực theo đúng bố cục, công thức và màu của file mẫu Khoa Sản.

Dùng để tạo lịch tháng mới và sinh dữ liệu giả lập. Không chứa dữ liệu thật.

Màu mã ca dùng định dạng có điều kiện như file mẫu, nên khi sửa ô trong Excel màu tự
đổi theo: P tím, CN xanh dương, cột Chủ nhật xanh lá, AD của khối nội trú xanh lá nhạt.
Ngày lễ: khoa tô tím hồng cả cột (tô tay, không phải định dạng có điều kiện); xem paint_holidays.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

# Màu lấy từ file mẫu của khoa
C_TITLE = "FFBDE5EA"       # 3 dòng tiêu đề
C_SEPARATOR = "FF1F4E9E"   # dòng ngăn cách các khối
C_LEAD = "FFF8CBAD"        # ô tên của Lead
C_TOTAL = "FFFFE699"       # cột Tổng số giờ
C_LABEL = "FFBFBFBF"       # nhãn các dòng tổng hợp
C_SUB_LEAD = "FFF4B183"    # NV thay Lead đứng đầu tua
HOLIDAY_FILL = "FFE59EDD"  # tím hồng: màu tô cột ngày lễ khi máy tạo file (file của khoa có thể dùng sắc khác)
# Xanh dương: ô CN bị gọi vào làm ca N. Khoa nói "tô BLUE", chưa chốt mã màu (giả định: Light Blue của Excel,
# để chữ đen vẫn đọc được). Máy đọc file nhận mọi sắc xanh dương (reader.is_call_in_color).
CN_CALL_FILL = "FF00B0F0"
CF_COLORS = {              # 4 quy tắc định dạng có điều kiện của file mẫu, theo thứ tự ưu tiên
    "P": "FFB4A7E5",
    "CN": "FF5BC0DE",
    "SUNDAY": "FF70AD47",
    "AD_INPATIENT": "FFC6E0B4",
}
CODES = ["AD", "1/2", "D", "N", "16", "P", "NB", "CN", "M", "L", "B", "KH", "TL", "O"]
LEAVE_CODES = ["M", "L", "P", "NB", "B", "KH", "TL", "O"]
DEFAULT_LEGEND = [
    (CF_COLORS["SUNDAY"], "Ngày chủ nhật"),
    (CF_COLORS["AD_INPATIENT"], "Lịch AD (khối nội trú)"),
    (CF_COLORS["CN"], "Lịch call N"),
    (CF_COLORS["P"], "Nghỉ phép bù"),
    (C_SUB_LEAD, "NV thay Lead đứng đầu tua"),
]
SHIFT_NOTE = ("D: day time (from 7.30 am to 7.30 pm)     N: night time (from 7.30 pm to 7.30 am)     "
              "AD: administration (from 8am to 5pm)")
CONTRACT_NOTE = "48h (26 ngày = 208h)   44h (24 ngày = 192h)"
WEEKDAY = ["T.2", "T.3", "T.4", "T.5", "T.6", "T.7", "CN"]
HISTORY_SHEET = "Thang_truoc"
HEADER_ROW = 4
DATE_ROW = 5
FIRST_STAFF_ROW = 7
FIRST_DAY_COL = 5          # cột E

FONT = "Times New Roman"
THIN = Side(style="thin", color="FF808080")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center")
CENTER_WRAP = Alignment(horizontal="center", vertical="center", wrap_text=True)


@dataclass
class SheetRow:
    code: str
    title: str
    block: str                                   # tên khối (cột B, gộp ô theo khối)
    cells: list[str | None]                      # mã ca từng ngày
    kind: str = "co_dinh"                        # noi_tru / co_dinh / du_phong
    lead: bool = False                           # tô ô tên như Lead trong file mẫu
    fills: list[str | None] = field(default_factory=list)   # màu tô thêm từng ngày ("RRGGBB")


def _fill(rgb: str) -> PatternFill:
    rgb = rgb if len(rgb) == 8 else "FF" + rgb
    return PatternFill("solid", fgColor=rgb)


def _cf_fill(rgb: str) -> PatternFill:
    return PatternFill(fill_type="solid", start_color=rgb, end_color=rgb)


def add_color_rules(ws, *, first_col: int, last_col: int, head_row: int, date_row: int,
                    first_row: int, last_row: int, inpatient_rows: tuple[int, int] | None,
                    sunday_formula: str | None = None) -> None:
    """Thêm 4 quy tắc tô màu của file mẫu (cùng thứ tự ưu tiên)."""
    L = get_column_letter
    a, b = L(first_col), L(last_col)
    body = f"{a}{first_row}:{b}{last_row}"
    ws.conditional_formatting.add(body, FormulaRule(formula=[f'{a}{first_row}="P"'], fill=_cf_fill(CF_COLORS["P"])))
    ws.conditional_formatting.add(body, FormulaRule(formula=[f'{a}{first_row}="CN"'], fill=_cf_fill(CF_COLORS["CN"])))
    ws.conditional_formatting.add(
        f"{a}{head_row}:{b}{last_row}",
        FormulaRule(formula=[sunday_formula or f"WEEKDAY({a}${date_row})=1"], fill=_cf_fill(CF_COLORS["SUNDAY"])))
    if inpatient_rows:
        r0, r1 = inpatient_rows
        ws.conditional_formatting.add(
            f"{a}{r0}:{b}{r1}",
            FormulaRule(formula=[f'AND({a}{r0}="AD",{a}{r0}<>"")'], fill=_cf_fill(CF_COLORS["AD_INPATIENT"])))


def paint_holidays(ws, days: list[date], holidays: list[date], color: str = HOLIDAY_FILL) -> None:
    """Tô tím hồng cả cột các ngày lễ (ô thứ, ô ngày, các ô lịch và dòng tổng hợp), như khoa tô bằng tay.
    Dùng cho file máy tạo (dữ liệu giả lập, kiểm thử); dòng ngăn cách xanh đậm giữ nguyên."""
    last = next((r for r in range(FIRST_STAFF_ROW, ws.max_row + 1)
                 if str(ws.cell(r, 1).value or "").strip() == "total"), ws.max_row)
    for d in holidays:
        if d not in days:
            continue
        col = FIRST_DAY_COL + days.index(d)
        for r in range(HEADER_ROW, last + 1):
            cell = ws.cell(r, col)
            f = cell.fill
            if f is not None and f.fill_type == "solid" and str(f.fgColor.rgb)[-6:] == C_SEPARATOR[-6:]:
                continue
            cell.fill = _fill(color)


def write_history_sheet(wb, history: dict[str, list[str | None]], history_days: list[date]) -> None:
    """Sheet Thang_truoc: 2 ngày cuối của lịch tháng trước, để giữ quy tắc nghỉ sau ca N."""
    if HISTORY_SHEET in wb.sheetnames:
        del wb[HISTORY_SHEET]
    if not history:
        return
    hs = wb.create_sheet(HISTORY_SHEET)
    hs["A1"] = ("Các ngày cuối của lịch tháng trước. Máy xếp lịch đọc sheet này để giữ quy tắc "
                "nghỉ sau ca N qua ranh giới tháng. Không cần sửa.")
    hs["A1"].font = Font(italic=True)
    hs.cell(2, 1, "Mã NV").font = Font(bold=True)
    for j, d in enumerate(history_days):
        c = hs.cell(2, 2 + j, d)
        c.number_format = "dd/mm/yyyy"
        c.font = Font(bold=True)
    for i, (code, vals) in enumerate(history.items()):
        hs.cell(3 + i, 1, code)
        for j, v in enumerate(vals):
            hs.cell(3 + i, 2 + j, v)
    hs.column_dimensions["A"].width = 12
    for j in range(len(history_days)):
        hs.column_dimensions[get_column_letter(2 + j)].width = 12


def build_workbook(days: list[date], rows: list[SheetRow], *, title: str, dept: str = "KHOA SẢN",
                   sheet_name: str | None = None, legend: list[tuple[str, str]] | None = None,
                   notes: list[str] | None = None, history: dict[str, list[str | None]] | None = None,
                   history_days: list[date] | None = None) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name or f"Tháng {days[-1].month}"
    L = get_column_letter
    n = len(days)
    first, last = FIRST_DAY_COL, FIRST_DAY_COL + n - 1
    sum_col = last + 2                      # bỏ trống 1 cột như file mẫu
    total_col = sum_col + 5

    def font(bold=False, size=10, color=None):
        return Font(name=FONT, size=size, bold=bold, color=color)

    def separator(r: int) -> None:
        for c in range(1, total_col + 1):
            ws.cell(r, c).fill = _fill(C_SEPARATOR)
        ws.row_dimensions[r].height = 6

    # Dòng 1-3: tiêu đề
    ws.cell(1, 2, dept).font = font(True, 14)
    ws.merge_cells(start_row=1, start_column=2, end_row=1, end_column=total_col)
    ws.cell(2, 2, SHIFT_NOTE).font = font()
    ws.merge_cells(start_row=2, start_column=2, end_row=2, end_column=total_col)
    ws.cell(3, 3, CONTRACT_NOTE).font = font(True)
    ws.cell(3, first, title).font = font(True, 12)
    ws.cell(3, first).alignment = CENTER
    ws.merge_cells(start_row=3, start_column=first, end_row=3, end_column=total_col)
    for r, upto in ((1, 2), (2, 2), (3, first)):
        for c in range(1, upto + 1):
            ws.cell(r, c).fill = _fill(C_TITLE)
    ws.row_dimensions[3].height = 18.75

    # Dòng 4-5: tiêu đề cột, thứ, ngày
    for c, h in ((1, "TT"), (2, "Mã NV"), (3, "Họ và tên"), (4, "Chức danh")):
        cell = ws.cell(HEADER_ROW, c, h)
        cell.font, cell.alignment, cell.border = font(True), CENTER_WRAP, BOX
        ws.cell(DATE_ROW, c).border = BOX
        ws.merge_cells(start_row=HEADER_ROW, start_column=c, end_row=DATE_ROW, end_column=c)
    for i, d in enumerate(days):
        col = first + i
        h = ws.cell(HEADER_ROW, col, WEEKDAY[d.weekday()])
        dc = ws.cell(DATE_ROW, col, d)
        dc.number_format = "dd"
        for cell in (h, dc):
            cell.font, cell.alignment, cell.border = font(True), CENTER_WRAP, BOX
        ws.column_dimensions[L(col)].width = 4.6
    ws.column_dimensions[L(last + 1)].width = 2
    for j, h in enumerate(["8h\nAD", "4h\n1/2AD", "12h\nD", "12h\nN", "16h", "Tổng\nsố giờ"]):
        cell = ws.cell(HEADER_ROW, sum_col + j, h)
        cell.font, cell.alignment, cell.border = font(True), CENTER_WRAP, BOX
        ws.cell(DATE_ROW, sum_col + j).border = BOX
        ws.merge_cells(start_row=HEADER_ROW, start_column=sum_col + j, end_row=DATE_ROW, end_column=sum_col + j)
        ws.column_dimensions[L(sum_col + j)].width = 6.4
    ws.cell(HEADER_ROW, total_col).fill = _fill(C_TOTAL)
    ws.column_dimensions[L(total_col)].width = 8
    ws.row_dimensions[HEADER_ROW].height = 30

    # Các khối nhân sự, ngăn bằng dòng xanh đậm
    r = FIRST_STAFF_ROW - 1
    separator(r)
    r += 1
    groups: list[tuple[str, list[SheetRow]]] = []
    for row in rows:
        if groups and groups[-1][0] == row.block:
            groups[-1][1].append(row)
        else:
            groups.append((row.block, [row]))
    tt = 1
    inpatient: list[int] = []
    for gi, (label, members) in enumerate(groups):
        if gi:
            separator(r)
            r += 1
        start = r
        for row in members:
            ws.cell(r, 1, tt)
            ws.cell(r, 3, row.code).font = font(True)
            ws.cell(r, 3).alignment = Alignment(horizontal="left", vertical="center")
            ws.cell(r, 4, row.title)
            for c in (1, 4):
                ws.cell(r, c).font, ws.cell(r, c).alignment = font(), CENTER
            for c in (1, 2, 3, 4):
                ws.cell(r, c).border = BOX
            if row.lead:
                ws.cell(r, 3).fill = _fill(C_LEAD)
                ws.cell(r, 4).fill = _fill(C_LEAD)
            for i in range(n):
                v = row.cells[i] if i < len(row.cells) else None
                cell = ws.cell(r, first + i, v)
                cell.font, cell.alignment, cell.border = font(), CENTER, BOX
                f = row.fills[i] if i < len(row.fills) else None
                if f:
                    cell.fill = _fill(f)
            rng = f"${L(first)}{r}:${L(last)}{r}"
            formulas = [f'=COUNTIF({rng},"AD")+COUNTIF({rng},"P")', f'=COUNTIF({rng},"1/2")',
                        f'=COUNTIF({rng},"D")', f'=COUNTIF({rng},"N")', f'=COUNTIF({rng},"16")']
            for j, fx in enumerate(formulas):
                cell = ws.cell(r, sum_col + j, fx)
                cell.font, cell.alignment, cell.border = font(), CENTER, BOX
            a, b, c, dd, e = (f"{L(sum_col + k)}{r}" for k in range(5))
            tot = ws.cell(r, total_col, f"={a}*8+{b}*4+({c}+{dd})*12+{e}*16")
            tot.font, tot.alignment, tot.border, tot.fill = font(True), CENTER, BOX, _fill(C_TOTAL)
            if row.kind == "noi_tru":
                inpatient.append(r)
            r += 1
            tt += 1
        label_cell = ws.cell(start, 2, label)
        label_cell.font, label_cell.alignment = font(), CENTER_WRAP
        if r - 1 > start:
            ws.merge_cells(start_row=start, start_column=2, end_row=r - 1, end_column=2)
    last_staff = r - 1
    separator(r)
    r += 1

    # Dòng tổng hợp (như dòng 40-43 của file mẫu)
    fr = FIRST_STAFF_ROW
    leave_list = ",".join(f'"{c}"' for c in LEAVE_CODES)
    labels = [("AD", ",".join(LEAVE_CODES), None), ("D", None, "D"), ("N", None, "N"), ("total", None, None)]
    for k, (a_label, c_text, d_text) in enumerate(labels):
        rr = r + k
        ws.cell(rr, 1, a_label).font = font(True)
        if c_text:
            ws.cell(rr, 3, c_text).font = font()
        if d_text:
            ws.cell(rr, 4, d_text).font = font(True)
        for c in range(1, 5):
            ws.cell(rr, c).fill = _fill(C_LABEL)
            ws.cell(rr, c).border = BOX
        for i in range(n):
            cl = L(first + i)
            fx = {0: f'=COUNTIF({cl}${fr}:{cl}${last_staff},"AD")'
                     f'+SUMPRODUCT(COUNTIF({cl}${fr}:{cl}${last_staff},{{{leave_list}}}))',
                  1: f'=COUNTIF({cl}${fr}:{cl}${last_staff},"D")',
                  2: f'=COUNTIF({cl}${fr}:{cl}${last_staff},"N")',
                  3: f"=SUM({cl}{r}:{cl}{r + 2})"}[k]
            cell = ws.cell(rr, first + i, fx)
            cell.font, cell.alignment, cell.border = font(), CENTER, BOX
    for j in range(6):
        cl = L(sum_col + j)
        cell = ws.cell(r + 3, sum_col + j, f"=SUM({cl}${fr}:{cl}${last_staff})")
        cell.font, cell.alignment, cell.border = font(True), CENTER, BOX
    r += 5

    # Chú thích màu và ghi chú
    ws.cell(r, 3, "Hiển thị màu").font = font(True, 11, "FFC00000")
    for rgb, text in legend or DEFAULT_LEGEND:
        r += 1
        cell = ws.cell(r, 3, text)
        cell.font, cell.fill = font(), _fill(rgb)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    r += 2
    ws.cell(r, 3, "Ghi chú:").font = font(True)
    for line in notes or []:
        r += 1
        ws.cell(r, 3, line).font = font()

    add_color_rules(ws, first_col=first, last_col=last, head_row=HEADER_ROW, date_row=DATE_ROW,
                    first_row=fr, last_row=last_staff,
                    inpatient_rows=(min(inpatient), max(inpatient)) if inpatient else None,
                    sunday_formula=f'{L(first)}${HEADER_ROW}="CN"')
    dv = DataValidation(type="list", formula1='"' + ",".join(CODES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(f"{L(first)}{fr}:{L(last)}{last_staff}")

    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 7
    ws.column_dimensions["C"].width = 10.7
    ws.column_dimensions["D"].width = 7
    ws.freeze_panes = f"{L(first)}{fr}"
    write_history_sheet(wb, history or {}, history_days or [])
    return wb
