"""Kiểm thử lớp nối màn hình với lõi: tạo tháng mới, sửa trên bảng, xếp lại, xuất Excel."""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from openpyxl import load_workbook
from openpyxl.formatting.formatting import ConditionalFormattingList

from app import service as svc
from io_excel.reader import read_layout, read_roster
from io_excel.template import SheetRow, build_workbook
from io_excel.writer import write_roster
from roster_core.models import Result
from roster_core.period import next_period, period_containing
from roster_core.validator import LOI, validate


def _errors(violations):
    return {v.rule for v in violations if v.severity == LOI}


@pytest.fixture(scope="module")
def solved():
    out = svc.solve_doc(svc.sample_doc("binh_thuong"), 10)
    assert out.doc is not None and not _errors(out.violations)
    return out.doc


def _idx(doc):
    return {r.code: i for i, r in enumerate(doc.raw.rows)}


# --- Kỳ lịch ----------------------------------------------------------------------

def test_periods_run_from_26th_to_25th():
    cur = period_containing(date(2026, 11, 19))                 # đang tháng 11
    assert (cur[0], cur[-1]) == (date(2026, 10, 26), date(2026, 11, 25))
    dec = next_period(cur)                                      # bấm tạo mới -> tháng 12
    assert (dec[0], dec[-1], len(dec)) == (date(2026, 11, 26), date(2026, 12, 25), 30)
    jan = next_period(dec)
    assert (jan[0], jan[-1], len(jan)) == (date(2026, 12, 26), date(2027, 1, 25), 31)
    mar = next_period(next_period(jan))
    assert (mar[0], mar[-1], len(mar)) == (date(2027, 2, 26), date(2027, 3, 25), 28)
    assert period_containing(date(2026, 11, 27))[0] == date(2026, 11, 26)


def test_new_month_without_roster_is_the_next_month():
    doc = svc.new_month(None, date(2026, 11, 19))
    assert doc.layout.title == "LỊCH TRỰC THÁNG 12. 2026"
    assert (doc.days[0], doc.days[-1]) == (date(2026, 11, 26), date(2026, 12, 25))
    assert {r.block for r in doc.raw.rows} == {"Phòng khám/hành chính", "Nội trú", "Bên ngoài"}


# --- Tạo lịch tháng sau từ lịch đang mở ----------------------------------------------

def test_new_month_keeps_staff_and_weekly_pattern(solved):
    nm = svc.new_month(solved, date(2026, 11, 19))
    assert nm.layout.title == "LỊCH TRỰC THÁNG 1. 2027" and len(nm.days) == 31
    assert [(r.code, r.block, r.title) for r in nm.raw.rows] == [(r.code, r.block, r.title) for r in solved.raw.rows]
    for d, day in enumerate(nm.days):
        assert nm.grid.get(("HCT1", d)) == {5: "1/2", 6: None}.get(day.weekday(), "AD")
        assert nm.grid.get(("HC5", d)) == (None if day.weekday() == 6 else "AD")     # ngày nghỉ không lặp lại
        assert nm.grid.get(("LeadDD1", d)) is None                                     # nội trú chờ xếp
    assert nm.raw.history["NV1"] == [solved.grid.get(("NV1", 28)), solved.grid.get(("NV1", 29))]
    assert nm.raw.history_days == [date(2026, 12, 24), date(2026, 12, 25)]


def test_new_month_respects_rest_after_last_night(solved):
    nm = svc.new_month(solved, date(2026, 11, 19))
    night = [c for c, h in nm.raw.history.items() if h and h[-1] == "N"]
    assert night
    out = svc.solve_doc(nm, 10)
    assert out.doc is not None and not _errors(out.violations)
    assert all(out.doc.grid.get((c, 0)) not in ("D", "AD") for c in night)   # được N hoặc CN, không ca ngày

    # Người dùng điền D ngay sau ca N cuối tháng trước: validator báo V3, máy xếp báo không xếp được
    who = night[0]
    bad = svc.with_edits(nm, {"cells": {f"{_idx(nm)[who]}|0": ["D", 1]}})
    _, viol = svc.check(bad)
    assert "V3" in _errors(viol)
    res = svc.solve_doc(bad, 5)
    assert res.doc is None and any(who in m for m in res.result.explanations)


# --- Hành chính nghỉ thì nội trú bù AD ----------------------------------------------------

def test_hc_leave_is_covered_by_inpatient_ad(solved):
    rs = svc.ruleset()
    inpatient = [r.code for r in solved.raw.rows if rs.classify(r.code) == "noi_tru"]
    days = [d for d in range(len(solved.days)) if solved.grid.get(("HC5", d)) == "P" and solved.days[d].weekday() != 6]
    assert days
    for d in days:
        assert sum(solved.grid.get((c, d)) == "AD" for c in inpatient) >= 1
    problem, _ = svc.check(solved)
    d = days[0]
    grid = {k: v for k, v in solved.grid.items() if not (k[1] == d and k[0] in inpatient and v == "AD")}
    assert "V9" in _errors(validate(problem, grid, check_only=True))


# --- Sửa trên bảng rồi xếp lại -----------------------------------------------------------

def test_edits_are_validated_and_deleted_cells_stay_empty(solved):
    i = _idx(solved)
    d = next(d for d in range(len(solved.days)) if solved.grid.get(("NV2", d)) == "D")
    cur = svc.with_edits(solved, {
        "cells": {f"{i['NV2']}|{d}": ["", 1], f"{i['NV1']}|0": ["XX", 1], "999|0": ["D", 1]},
        "fills": {f"{i['NV3']}|1": "ffff00", f"{i['NV3']}|2": "red"},
    })
    assert cur.version == solved.version
    assert ("NV2", d) in cur.blocked and ("NV2", d) not in cur.grid
    assert cur.grid.get(("NV1", 0)) == solved.grid.get(("NV1", 0))       # mã sai bị bỏ qua
    assert cur.fills.get(("NV3", 1)) == "FFFF00" and ("NV3", 2) not in cur.fills
    _, viol = svc.check(cur)
    assert "V1" in _errors(viol)                                          # thiếu 1 người tua D

    out = svc.solve_doc(cur, 10)
    assert out.doc is not None and not _errors(out.violations)
    assert out.doc.grid.get(("NV2", d)) is None                           # ô đã xóa vẫn trống
    assert out.doc.version != solved.version


# --- Xuất Excel ------------------------------------------------------------------------

def test_export_roundtrip_keeps_edits_and_template_color_rules(solved, tmp_path):
    i = _idx(solved)
    cur = svc.with_edits(solved, {"cells": {f"{i['NV1']}|1": ["P", 1]}, "fills": {f"{i['NV3']}|1": "FFFF00"}})
    _, viol = svc.check(cur)
    data = svc.export_doc(cur, viol)
    back = svc.open_roster("ra.xlsx", data)
    assert back.grid == cur.grid
    assert back.fills.get(("NV3", 1)) == "FFFF00"

    p = tmp_path / "ra.xlsx"
    p.write_bytes(data)
    wb = load_workbook(p)
    assert {"Kiem_tra", "Thong_ke"} <= set(wb.sheetnames)
    ws = wb.worksheets[0]
    formulas = " ".join(r.formula[0] for cf in ws.conditional_formatting for r in cf.rules)
    for needle in ('="P"', '="CN"', '="AD"', '$4="CN"'):
        assert needle in formulas
    row = next(r.row for r in back.raw.rows if r.code == "NV1")
    fill = ws.cell(row, back.raw.day_columns[1]).fill
    assert fill.fill_type is None                                         # màu P do quy tắc tô, không tô cứng


def test_holiday_column_is_kept_after_export(tmp_path):
    from synthetic import generator as gen

    hol = date(2026, 12, 2)
    src = tmp_path / "le.xlsx"
    gen.build(date(2026, 11, 26), 30, {}, holidays=[hol]).save(src)
    doc = svc.open_roster("le.xlsx", src.read_bytes())
    d = doc.days.index(hol)
    assert doc.raw.holidays == [hol] and d in doc.layout.holiday_fills
    problem, viol = svc.check(doc)
    assert problem.is_holiday(d)
    back = svc.open_roster("ra.xlsx", svc.export_doc(doc, viol))
    assert back.raw.holidays == [hol]                                     # cột tím hồng giữ nguyên khi xuất


def test_writer_adds_color_rules_when_file_has_none(tmp_path):
    src, dst = tmp_path / "vao.xlsx", tmp_path / "ra.xlsx"
    src.write_bytes(svc.sample_bytes("binh_thuong"))
    wb = load_workbook(src)
    wb.worksheets[0].conditional_formatting = ConditionalFormattingList()
    wb.save(src)
    problem = svc.load_problem(src)
    write_roster(src, dst, problem, Result(status="KIEM_TRA_DAT", grid=dict(problem.prefilled)), [])
    ws = load_workbook(dst).worksheets[0]
    formulas = " ".join(r.formula[0] for cf in ws.conditional_formatting for r in cf.rules)
    assert '="P"' in formulas and '="CN"' in formulas and "WEEKDAY" in formulas and '="AD"' in formulas


def test_layout_reads_blocks_annotation_fills_and_legend(tmp_path):
    days = [date(2026, 11, 26) + timedelta(days=k) for k in range(5)]
    rows = [
        SheetRow("HC1", "Hs", "Phòng khám/hành chính", ["AD"] * 5),
        SheetRow("LeadDD1", "Hs", "Nội trú", ["D", "N", None, None, "P"], kind="noi_tru", lead=True,
                 fills=[None, "FFFF00", None, None, "B4A7E5"]),
        SheetRow("NV1", "Hs", "Nội trú", ["D", "N", None, None, None], kind="noi_tru"),
    ]
    wb = build_workbook(days, rows, title="LỊCH TRỰC THÁNG 12. 2026",
                        legend=[("70AD47", "Ngày chủ nhật"), ("FFFF00", "Ghi chú vàng")])
    p = tmp_path / "x.xlsx"
    wb.save(p)
    raw = read_roster(p)
    lay = read_layout(p, raw)
    assert [r.block for r in raw.rows] == ["Phòng khám/hành chính", "Nội trú", "Nội trú"]
    assert lay.title == "LỊCH TRỰC THÁNG 12. 2026"
    assert lay.fills == {("LeadDD1", 1): "FFFF00"}                       # màu theo mã ca (tím) không tính
    assert lay.name_fills.get("LeadDD1") == "F8CBAD"
    assert lay.legend == [("70AD47", "Ngày chủ nhật"), ("FFFF00", "Ghi chú vàng")]
