"""Ghi lịch vào chính file mẫu (giữ nguyên bố cục, công thức, màu sẵn có)
và thêm các sheet: Kiem_tra (kết quả validator), Thong_ke (thống kê từng người),
Ghi_no (sổ giờ thừa, nghỉ bù, khi có).

Chỉ ghi những ô có giá trị khác file gốc. Màu theo mã ca dùng định dạng có điều kiện
như file mẫu (P tím, CN xanh dương, cột Chủ nhật xanh lá, AD nội trú xanh lá nhạt),
nên khi sửa ô trong Excel màu tự đổi theo. File chưa có các quy tắc đó thì được thêm vào.
Ngày lễ khoa nhập trên màn hình (không tô trong file) được tô tím hồng cả cột như khoa làm.
"""
from __future__ import annotations

import re
import shutil
from datetime import date, timedelta
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from roster_core.fairness import spread, staff_stats
from roster_core.models import INPATIENT, RESERVE, STATUS_TEXT, Problem, Result, Violation
from roster_core.validator import CANH_BAO, LOI, RULES, active_rules, summary

from .reader import DERIVED_FILLS, EMPTY
from .template import C_SEPARATOR, C_SUB_LEAD, HOLIDAY_FILL, add_color_rules, write_history_sheet

EXTRA_SHEETS = ("Kiem_tra", "Thong_ke", "Ghi_no")

NO_FILL = PatternFill(fill_type=None)


def _safe(text) -> str:
    """Chặn chèn công thức: ô văn bản không được bắt đầu bằng = + - @."""
    s = "" if text is None else str(text)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def _norm(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    s = str(v).strip()
    return None if s in EMPTY else s


def _rgb(cell) -> str | None:
    f = cell.fill
    if f is None or f.fill_type != "solid" or f.fgColor is None or f.fgColor.type != "rgb":
        return None
    return str(f.fgColor.rgb or "")[-6:].upper() or None


def write_roster(template: str | Path, out: str | Path, problem: Problem, result: Result,
                 violations: list[Violation], fills: dict[tuple[str, int], str] | None = None,
                 ledger: dict | None = None) -> Path:
    """fills: màu tô thêm (ghi chú) theo ô, lấy từ màn hình. None = giữ màu như file gốc.
    ledger: sổ giờ thừa của kỳ ({"title", "note", "rows": [...]}) để ghi sheet Ghi_no; None = không ghi."""
    out = Path(out)
    shutil.copyfile(template, out)
    wb = load_workbook(out)
    ws = wb.worksheets[0]
    grid = result.grid

    for s in problem.staff:
        for d, col in enumerate(problem.day_columns):
            cell = ws.cell(s.row, col)
            v = grid.get((s.code, d))
            if _norm(cell.value) != v:
                cell.value = v
                cell.alignment = Alignment(horizontal="center", vertical="center")
                if _rgb(cell) in DERIVED_FILLS:
                    cell.fill = NO_FILL          # màu cũ theo mã ca: để quy tắc định dạng tô lại
            if fills is not None:
                have = _rgb(cell)
                have = None if have in DERIVED_FILLS else have
                want = fills.get((s.code, d))
                if want != have:
                    cell.fill = PatternFill("solid", fgColor="FF" + want) if want else NO_FILL

    _mark_sub_leads(ws, problem, grid)
    _paint_listed_holidays(ws, problem, fills)
    _ensure_color_rules(ws, problem)
    write_history_sheet(wb, problem.history, _history_days(problem))
    for name in EXTRA_SHEETS:
        if name in wb.sheetnames:
            del wb[name]
    _sheet_check(wb, problem, result, violations)
    _sheet_stats(wb, problem, result)
    if ledger:
        _sheet_ledger(wb, ledger)
    wb.save(out)
    return out


def _paint_listed_holidays(ws, problem: Problem, fills: dict[tuple[str, int], str] | None) -> None:
    """Tô tím hồng cả cột các ngày lễ khoa nhập trên màn hình (ngày lễ đã tô sẵn trong file thì giữ nguyên).
    Ô người dùng đã tô màu ghi chú giữ màu của họ."""
    listed = set(problem.ruleset["hours_target"].get("holidays") or [])
    if not listed or not problem.staff:
        return
    code_of = {s.row: s.code for s in problem.staff}
    top = (problem.date_row or 5) - 1
    bottom = max(code_of)
    for d, col in enumerate(problem.day_columns):
        day = problem.days[d]
        if day.isoformat() not in listed or day in problem.holidays:
            continue
        for r in range(top, bottom + 1):
            cell = ws.cell(r, col)
            if _rgb(cell) in (C_SEPARATOR[-6:], C_SUB_LEAD[-6:]) or (fills and (code_of.get(r), d) in fills):
                continue
            try:
                cell.fill = PatternFill("solid", fgColor=HOLIDAY_FILL)
            except AttributeError:          # ô gộp (chỉ ô đầu của vùng gộp nhận định dạng)
                continue


def _history_days(problem: Problem) -> list[date]:
    """Các ngày ngay trước ngày đầu kỳ, ứng với problem.history."""
    k = max((len(v) for v in problem.history.values()), default=0)
    return [problem.days[0] - timedelta(days=k - i) for i in range(k)] if problem.days else []


def _mark_sub_leads(ws, problem: Problem, grid: dict) -> None:
    """Tô cam ô của người thay Lead khi tua đó không có Lead (như file mẫu)."""
    rs = problem.ruleset
    lead_re = rs["staff_groups"]["lead_regex"]
    subs = [s for s in problem.staff if s.code in set(rs["staff_groups"]["lead_substitutes"])]
    pool = [s for s in problem.staff if s.kind in (INPATIENT, RESERVE)]
    for d, col in enumerate(problem.day_columns):
        for s in subs:
            v = grid.get((s.code, d))
            leading = v in ("D", "N") and not any(
                re.match(lead_re, o.code) and grid.get((o.code, d)) == v for o in pool)
            cell = ws.cell(s.row, col)
            have = _rgb(cell)
            if leading and have is None:
                cell.fill = PatternFill("solid", fgColor=C_SUB_LEAD)
            elif not leading and have == C_SUB_LEAD[-6:]:
                cell.fill = NO_FILL


def _ensure_color_rules(ws, problem: Problem) -> None:
    """Thêm 4 quy tắc tô màu của file mẫu nếu file chưa có quy tắc nào phủ vùng lịch."""
    if not problem.staff or not problem.day_columns:
        return
    first = ws.cell(problem.staff[0].row, problem.day_columns[0]).coordinate
    for cf in ws.conditional_formatting:
        if first in cf.sqref:
            return
    rows = [s.row for s in problem.staff]
    inpatient = [s.row for s in problem.staff if s.kind == INPATIENT]
    date_row = problem.date_row or 5
    add_color_rules(ws, first_col=problem.day_columns[0], last_col=problem.day_columns[-1],
                    head_row=date_row - 1, date_row=date_row, first_row=min(rows), last_row=max(rows),
                    inpatient_rows=(min(inpatient), max(inpatient)) if inpatient else None)


def _sheet_check(wb, problem: Problem, result: Result, violations: list[Violation]) -> None:
    ws = wb.create_sheet("Kiem_tra")
    ok, total, warns = summary(violations, problem.ruleset.data)
    on = active_rules(problem.ruleset.data)
    bold = Font(bold=True)
    ws["A1"] = "KẾT QUẢ KIỂM TRA LỊCH"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = _safe(f"Trạng thái: {result.status}. {STATUS_TEXT.get(result.status, '')}")
    ws["A3"] = _safe(f"Quy tắc bắt buộc đạt: {ok}/{total}. Cảnh báo: {warns}.")
    ws["A4"] = _safe(f"Thời gian máy chạy: {result.wall_time:.1f} giây. Bộ quy tắc: {problem.ruleset.id}.")
    ws["A5"] = "Lịch này là bản NHÁP. Cần người có thẩm quyền xem và duyệt trước khi công bố."
    ws["A5"].font = Font(bold=True, color="FFC00000")

    r = 7
    for head in ("Mã", "Quy tắc", "Kết quả"):
        ws.cell(r, ("Mã", "Quy tắc", "Kết quả").index(head) + 1, head).font = bold
    failed = {v.rule for v in violations}
    for k, text in RULES.items():
        r += 1
        ws.cell(r, 1, k)
        ws.cell(r, 2, text)
        if k.startswith("V") and k not in on:
            ws.cell(r, 3, "Không áp dụng (khoa tắt)")
        elif k in failed:
            n = sum(1 for v in violations if v.rule == k)
            ws.cell(r, 3, f"{'Vi phạm' if k.startswith('V') else 'Cảnh báo'}: {n}")
            ws.cell(r, 3).fill = PatternFill("solid", fgColor="FFFFC7CE" if k.startswith("V") else "FFFFEB9C")
        else:
            ws.cell(r, 3, "Đạt")
            ws.cell(r, 3).fill = PatternFill("solid", fgColor="FFC6EFCE")

    r += 2
    ws.cell(r, 1, "Chi tiết").font = bold
    for v in sorted(violations, key=lambda v: (v.severity != LOI, v.rule, v.day or 0)):
        r += 1
        ws.cell(r, 1, "LỖI" if v.severity == LOI else "Cảnh báo")
        ws.cell(r, 2, _safe(v.message))
    for msg in result.explanations:
        r += 1
        ws.cell(r, 1, "Giải thích")
        ws.cell(r, 2, _safe(msg))
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 110
    ws.column_dimensions["C"].width = 16


def _sheet_stats(wb, problem: Problem, result: Result) -> None:
    ws = wb.create_sheet("Thong_ke")
    stats = staff_stats(problem, result.grid)
    heads = ["Mã NV", "Nhóm", "Ca D", "Ca N", "AD", "CN", "Nghỉ", "CN đi làm", "Tổng giờ", "Định mức", "Chênh lệch",
             "CN bị gọi vào"]
    for i, h in enumerate(heads, 1):
        ws.cell(1, i, h).font = Font(bold=True)
    for r, s in enumerate(stats, 2):
        vals = [s.code, s.group, s.D, s.N, s.AD, s.CN, s.leave, s.sundays_worked, s.hours, s.quota, s.hours - s.quota,
                s.cn_called]
        for i, v in enumerate(vals, 1):
            ws.cell(r, i, v)
    r = len(stats) + 3
    ws.cell(r, 1, "Độ chênh (cao nhất - thấp nhất)").font = Font(bold=True)
    for label, vals in (("Ca N", [s.N for s in stats]), ("Ca CN (call N)", [s.CN for s in stats]),
                        ("Ngày Chủ nhật đi làm", [s.sundays_worked for s in stats]),
                        ("Tổng giờ", [s.hours for s in stats])):
        r += 1
        ws.cell(r, 1, label)
        ws.cell(r, 2, spread(vals))
    for col in "ABCDEFGHIJKL":
        ws.column_dimensions[col].width = 12


LEDGER_HEADS = [("staff", "Mã NV"), ("start", "Số dư đầu kỳ"), ("hours", "Giờ tính kỳ này"),
                ("nb", "Giờ nghỉ bù (NB) dùng"), ("quota", "Định mức"), ("delta", "Thừa (+) / thiếu (−) của kỳ"),
                ("adjust", "Điều chỉnh tay"), ("end", "Số dư cuối kỳ"), ("note", "Ghi chú")]


def _sheet_ledger(wb, ledger: dict) -> None:
    """Sheet Ghi_no: sổ giờ thừa, nghỉ bù của từng người trong kỳ (cộng dồn từ các kỳ đã chốt)."""
    ws = wb.create_sheet("Ghi_no")
    ws["A1"] = _safe(ledger.get("title") or "SỔ GHI NỢ GIỜ (GIỜ THỪA, NGHỈ BÙ)")
    ws["A1"].font = Font(bold=True, size=14)
    for k, line in enumerate(ledger.get("notes") or [], start=2):
        ws.cell(k, 1, _safe(line))
    r = 3 + len(ledger.get("notes") or [])
    for i, (_, h) in enumerate(LEDGER_HEADS, 1):
        c = ws.cell(r, i, h)
        c.font = Font(bold=True)
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for row in ledger.get("rows") or []:
        r += 1
        for i, (key, _) in enumerate(LEDGER_HEADS, 1):
            v = row.get(key)
            ws.cell(r, i, _safe(v) if isinstance(v, str) else v)
    ws.column_dimensions["A"].width = 12
    for col in "BCDEFGH":
        ws.column_dimensions[col].width = 14
    ws.column_dimensions["I"].width = 60
