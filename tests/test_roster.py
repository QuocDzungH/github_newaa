"""Kiểm thử lõi xếp lịch trên dữ liệu giả lập.

Chạy:  .venv/bin/python -m pytest -q
"""
from __future__ import annotations

import ast
from datetime import date
from pathlib import Path

import pytest

from io_excel.reader import read_roster
from roster_core.data_builder import build_problem
from roster_core.models import FEASIBLE, INFEASIBLE, OPTIMAL, InputError, Ruleset
from roster_core.optimizer import solve
from roster_core.validator import LOI, validate
from synthetic import generator as gen

ROOT = Path(__file__).resolve().parent.parent
RULESET = Ruleset.load(ROOT / "rulesets" / "khoa_san_dieu_duong.json")
START = date(2026, 11, 26)
DAYS = 30


def _problem(tmp: Path, name: str, leaves=None, filled=None):
    path = tmp / f"{name}.xlsx"
    gen.build(START, DAYS, leaves or {}, filled).save(path)
    return build_problem(read_roster(path), RULESET)


@pytest.fixture(scope="module")
def solved(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("solved")
    p = _problem(tmp, "binh_thuong", gen.random_leaves(DAYS, START, seed=7, count=14))
    r = solve(p, time_limit=10)
    return p, r


def _errors(p, grid, check_only=False):
    return {v.rule for v in validate(p, grid, check_only) if v.severity == LOI}


# --- Validator độc lập ---------------------------------------------------------

def test_validator_does_not_import_solver_code():
    tree = ast.parse((ROOT / "roster_core" / "validator.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
        elif isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
    forbidden = {"constraints", "objective", "optimizer", "explain", "ortools"}
    assert not any(any(f in mod for f in forbidden) for mod in imported), imported


# --- Kịch bản 1: xếp lịch bình thường -------------------------------------------

def test_normal_scenario_is_feasible_and_passes_validator(solved):
    p, r = solved
    assert r.status in (OPTIMAL, FEASIBLE)
    assert _errors(p, r.grid) == set()


# --- Kịch bản 2: thiếu người ----------------------------------------------------

def test_infeasible_when_all_leads_off(tmp_path):
    leaves = {(c, 15): "P" for c in ("LeadDD1", "LeadDD2", "LeadDD3", "LeadDD4", "NV10")}
    p = _problem(tmp_path, "thieu", leaves)
    r = solve(p, time_limit=10)
    assert r.status == INFEASIBLE
    assert any("11/12" in m and "đứng đầu tua" in m for m in r.explanations)
    assert r.grid == {}            # không xuất lịch giả khi vô nghiệm


def test_infeasible_by_headcount_is_explained(tmp_path):
    # 9 trên 16 người nội trú cùng nghỉ một ngày: chỉ còn 7 người cho 8 vị trí
    off = gen.INPATIENT[1:10]
    p = _problem(tmp_path, "thieu_nguoi", {(c, 10): "P" for c in off})
    r = solve(p, time_limit=10)
    if r.status == INFEASIBLE:
        assert any("06/12" in m for m in r.explanations)
    else:                           # được phép gọi OUT4-5 nên vẫn xếp được; phải có cảnh báo W5
        assert any(v.rule == "W5" for v in validate(p, r.grid))


# --- Kịch bản 3: kiểm tra lịch tự xếp ------------------------------------------

def test_manual_roster_errors_are_caught(tmp_path):
    p = _problem(tmp_path, "tu_xep", filled=gen.manual_roster(DAYS, START))
    errs = _errors(p, dict(p.prefilled), check_only=True)
    assert {"V1", "V2", "V3", "V7"} <= errs


# --- Cố tình làm hỏng lịch: validator phải bắt được từng lỗi ---------------------

def _first(grid, code):
    return next(k for k, v in sorted(grid.items(), key=lambda kv: (kv[0][1], kv[0][0])) if v == code)


def _inpatient_cell(p, grid, code):
    inpatient = {s.code for s in p.staff if s.kind == "noi_tru"}
    return next(k for k, v in sorted(grid.items(), key=lambda kv: (kv[0][1], kv[0][0]))
                if v == code and k[0] in inpatient and k not in p.prefilled)


@pytest.mark.parametrize("rule", ["V1", "V2", "V3", "V4", "V5", "V6", "V7", "V8", "V9", "V10"])
def test_mutation_is_detected(solved, rule):
    p, r = solved
    g = dict(r.grid)
    if rule == "V1":
        s, d = _inpatient_cell(p, g, "D")
        del g[s, d]
    elif rule == "V2":
        d = 3
        for s in [x.code for x in p.staff if x.can_lead]:
            if g.get((s, d)) == "D":
                g[s, d] = None
                spare = next(x.code for x in p.staff if x.kind == "du_phong")
                g[spare, d] = "D"
    elif rule == "V3":
        s, d = _inpatient_cell(p, g, "N")
        g[s, d + 1] = "D"
    elif rule == "V4":
        (s, d) = _first({k: v for k, v in p.prefilled.items() if v == "P"}, "P")
        g[s, d] = "D"
    elif rule == "V5":
        g["HC1", 0] = None
    elif rule == "V6":
        s, d = _inpatient_cell(p, g, "CN")
        del g[s, d]
    elif rule == "V7":
        # Chủ nhật không còn ai trong khối nội trú làm AD
        sunday = next(d for d in range(DAYS) if p.is_sunday(d))
        for s in [x.code for x in p.staff if x.kind == "noi_tru"]:
            if g.get((s, sunday)) == "AD":
                g[s, sunday] = None
    elif rule == "V8":
        g["NV1", 0] = "XYZ"
    elif rule == "V9":
        # Bỏ hết người nội trú làm AD vào ngày người hành chính HC5 nghỉ
        d = next(d for d in range(DAYS) if p.prefilled.get(("HC5", d)) == "P" and not p.is_sunday(d))
        for s in [x.code for x in p.staff if x.kind == "noi_tru"]:
            if g.get((s, d)) == "AD":
                g[s, d] = None
    elif rule == "V10":
        # Thay dây chuyền: người cọc 2 nghỉ, người cọc 4 tua khác vào thay trong khi tua vẫn có người cọc 3
        tier = {s.code: s.tier for s in p.staff}
        for d in range(DAYS):
            shift = [s for s in tier if g.get((s, d)) == "D"]
            t2 = [s for s in shift if tier[s] == 2]
            free4 = [s for s in tier if tier[s] == 4 and g.get((s, d)) is None]
            if t2 and free4 and any(tier[s] == 3 for s in shift):
                g[t2[0], d], g[free4[0], d] = None, "D"
                break
    g = {k: v for k, v in g.items() if v is not None}
    assert rule in _errors(p, g)


# --- Thay người theo cọc ---------------------------------------------------------

def test_tiers_follow_row_order_in_each_tua(solved):
    p, _ = solved
    tiers = {s.code: s.tier for s in p.staff if s.kind == "noi_tru"}
    assert [c for c, t in tiers.items() if t == 1] == ["LeadDD1", "LeadDD2", "LeadDD3", "LeadDD4"]
    assert [c for c, t in tiers.items() if t == 2] == ["NV1", "NV4", "NV7", "NV10"]
    assert [c for c, t in tiers.items() if t == 3] == ["NV2", "NV5", "NV8", "NV11"]
    assert [c for c, t in tiers.items() if t == 4] == ["NV3", "NV6", "NV9", "NV12"]


@pytest.mark.parametrize("team, ok", [
    (["LeadDD1", "NV7", "NV2", "NV3"], True),       # cọc 2 nghỉ, cọc 2 tua khác thay
    (["LeadDD1", "LeadDD2", "NV2", "NV3"], True),   # cọc 2 nghỉ, Lead tua khác thay (tua vẫn có 1 Lead đứng đầu)
    (["LeadDD1", "NV5", "NV2", "NV3"], True),       # cọc 2 nghỉ, cọc 3 thay
    (["NV10", "NV1", "NV2", "NV3"], True),          # Lead nghỉ, NV10 thay Lead
    (["LeadDD1", "NV1", "NV2", "NV6"], True),       # cọc 3 nghỉ, cọc 4 thay
    (["LeadDD1", "NV1", "NV2", "OUT4"], True),      # cọc 4 nghỉ, dự phòng thay
    (["LeadDD1", "NV9", "NV2", "NV3"], False),      # cọc 2 nghỉ, cọc 4 vào (lệch 2 cọc)
    (["NV4", "NV1", "NV2", "NV3"], False),          # Lead nghỉ, cọc 2 thường không thay được Lead
    (["LeadDD1", "OUT4", "NV2", "NV3"], False),     # dự phòng không thay cọc 2
    (["LeadDD1", "NV2", "NV3", "NV6"], False),      # cọc 2 nghỉ, dồn dây chuyền: cọc 3 lên, cọc 4 vào
])
def test_tier_substitution_rule(solved, team, ok):
    p, _ = solved
    d = 0
    grid = {(s.code, d): "D" for s in p.staff if s.code in team}
    errs = {v.rule for v in validate(p, grid, check_only=True) if v.severity == LOI and v.day == d}
    assert ("V10" not in errs) == ok


def test_cn_is_spread_evenly(solved):
    p, r = solved
    cn = [sum(1 for d in range(DAYS) if r.grid.get((s.code, d)) == "CN") for s in p.staff if s.kind == "noi_tru"]
    assert max(cn) - min(cn) <= 2


def test_sunday_has_at_least_one_inpatient_ad(solved):
    p, r = solved
    inpatient = [s.code for s in p.staff if s.kind == "noi_tru"]
    for d in range(DAYS):
        if p.is_sunday(d):
            assert sum(r.grid.get((s, d)) == "AD" for s in inpatient) >= 1


# --- Ngày lễ: cột tô tím hồng trong file -------------------------------------------

def test_holiday_column_is_read_and_needs_inpatient_ad(tmp_path):
    hol = date(2026, 12, 2)                                  # Thứ 4
    path = tmp_path / "le.xlsx"
    gen.build(START, DAYS, {}, filled=gen.manual_roster(DAYS, START), holidays=[hol]).save(path)
    p = build_problem(read_roster(path), RULESET)
    d = p.days.index(hol)
    assert p.holidays == {hol} and p.is_holiday(d) and not p.is_working_day(d)
    assert p.monthly_quota() == 25 * 8                       # ngày lễ không tính vào định mức (chờ khoa trả lời)
    errs = [v for v in validate(p, dict(p.prefilled), check_only=True) if v.rule == "V7"]
    assert any(v.day == d and "ngày lễ" in v.message for v in errs)


def test_purple_note_cells_are_not_holidays(tmp_path):
    """Vài ô tô tím nhạt/hồng để ghi chú (như file mẫu) không biến cả cột thành ngày lễ."""
    path = tmp_path / "ghi_chu.xlsx"
    wb = gen.build(START, DAYS, {})
    ws = wb.worksheets[0]
    from openpyxl.styles import PatternFill
    for r in (17, 20, 25):
        ws.cell(r, 10).fill = PatternFill("solid", fgColor="FFD9A6E6")
    ws.cell(18, 11).fill = PatternFill("solid", fgColor="FFE8559B")
    wb.save(path)
    assert read_roster(path).holidays == []


# --- Dữ liệu đầu vào sai --------------------------------------------------------

def test_conflicting_prefilled_cells_are_named(tmp_path):
    """Ô đã điền sẵn mâu thuẫn nhau (N rồi D hôm sau; một tua lệch 2 cọc) được chỉ đích danh, không báo chung chung."""
    p = _problem(tmp_path, "mau_thuan", filled={("NV3", 2): "N", ("NV3", 3): "D",
                                                 **{(c, 5): "D" for c in ("LeadDD1", "NV9", "NV2", "NV3")}})
    r = solve(p, time_limit=5)
    assert r.status == INFEASIBLE and r.grid == {}
    assert any("NV3" in m and "Sau ca N" in m for m in r.explanations)
    assert any("01/12" in m and "cọc" in m for m in r.explanations)


def test_two_nights_in_a_row_allowed_but_no_day_shift_after_night(tmp_path):
    """Khoa (21/11): sau ca N hôm sau nghỉ ban ngày (không D, AD), được trực tiếp N. Nên N-N hợp lệ."""
    p = _problem(tmp_path, "n_n", filled={("NV3", 2): "N", ("NV3", 3): "N"})
    r = solve(p, time_limit=10)
    assert r.status in (OPTIMAL, FEASIBLE)
    assert r.grid[("NV3", 2)] == "N" and r.grid[("NV3", 3)] == "N"
    assert "V3" not in _errors(p, r.grid)
    for code in ("D", "AD"):                      # ca ngày sau ca N vẫn bị báo V3
        g = dict(r.grid)
        g[("NV3", 3)] = code
        assert "V3" in _errors(p, g, check_only=True)


def test_invalid_code_is_reported_with_cell(tmp_path):
    with pytest.raises(InputError) as e:
        _problem(tmp_path, "sai", {("NV3", 2): "XX"})
    assert any("NV3" in m and "XX" in m for m in e.value.errors)
