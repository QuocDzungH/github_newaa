"""Nối giao diện với lõi: mở file, tạo lịch tháng sau, nhận chỉnh sửa trên màn hình,
xếp lịch, kiểm tra, xuất file Excel.

Không chứa logic xếp lịch; chỉ gọi roster_core và io_excel.
"""
from __future__ import annotations

import copy
import io
import json
import re
import tempfile
import uuid
from dataclasses import dataclass, field, replace
from datetime import date
from functools import lru_cache
from pathlib import Path

from io_excel.reader import SheetLayout, read_layout, read_roster
from io_excel.template import HOLIDAY_FILL, SheetRow, build_workbook, paint_holidays
from io_excel.writer import write_roster
from roster_core.data_builder import RawRoster, build_problem
from roster_core.models import FEASIBLE, FIXED, OPTIMAL, Problem, Result, Ruleset, Violation
from roster_core.optimizer import solve
from roster_core.period import (HISTORY_DAYS, month_label, month_title, next_period, period_containing, tail,
                                weekly_pattern)
from roster_core.validator import LOI, validate

ROOT = Path(__file__).resolve().parent.parent
RULESET_DIR = ROOT / "rulesets"
DEFAULT_RULESET_ID = "khoa_san_dieu_duong"
DEFAULT_RULESET = RULESET_DIR / f"{DEFAULT_RULESET_ID}.json"
Cell = tuple[str, int]
_FILL_RE = re.compile(r"^[0-9A-F]{6}$")
_RS_ID_RE = re.compile(r"^[a-z0-9_]{1,60}$")


def merge_rules(base: dict, over: dict) -> dict:
    """Gộp điều kiện khoa tự chỉnh (over) vào bộ quy tắc gốc (base), theo từng mục con."""
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = merge_rules(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


@lru_cache(maxsize=64)
def ruleset(path: str = str(DEFAULT_RULESET), overrides: str = "") -> Ruleset:
    """Bộ quy tắc từ file, cộng điều kiện khoa tự chỉnh (chuỗi JSON, rỗng = không chỉnh)."""
    rs = Ruleset.load(path)
    return Ruleset(merge_rules(rs.data, json.loads(overrides))) if overrides else rs


def ruleset_path(rid: str | None) -> str:
    """Đường dẫn file quy tắc theo mã (tên file trong rulesets/, không có .json).

    Nhận cả cách ghi cũ "khoa_san_dieu_duong v2". Mã sai hoặc không có file thì dùng bộ mặc định.
    """
    rid = (rid or "").strip().split(" ")[0]
    p = RULESET_DIR / f"{rid}.json"
    return str(p) if _RS_ID_RE.match(rid) and p.is_file() else str(DEFAULT_RULESET)


def ruleset_id(path: str) -> str:
    return Path(path).stem


def rulesets() -> list[dict]:
    """Các bộ quy tắc có trong rulesets/: mã, tên hiển thị, phiên bản, đã được khoa xác nhận chưa.

    template: bộ mẫu ("la_mau"); simulated: bộ giả lập do nhóm tự đặt ("gia_lap"); unconfirmed: một trong hai.
    diff: các điểm khác bộ Khoa Sản ("khac_khoa_san"), để hiện trên màn hình.
    """
    out = []
    for p in sorted(RULESET_DIR.glob("*.json")):
        if not _RS_ID_RE.match(p.stem):
            continue
        try:
            rs = ruleset(str(p))
        except Exception:        # file hỏng không làm sập màn hình quản trị
            continue
        tpl, sim = bool(rs.data.get("la_mau")), bool(rs.data.get("gia_lap"))
        out.append({"id": p.stem, "name": rs.data.get("ten") or p.stem, "version": rs.data.get("version", "?"),
                    "template": tpl, "simulated": sim, "unconfirmed": tpl or sim,
                    "status": rs.data.get("trang_thai", ""), "diff": rs.data.get("khac_khoa_san") or []})
    return out


def ruleset_info(rid: str | None) -> dict:
    rid = ruleset_id(ruleset_path(rid))
    return next((r for r in rulesets() if r["id"] == rid),
                {"id": rid, "name": rid, "version": "?", "template": False, "simulated": False,
                 "unconfirmed": False, "status": "", "diff": []})


# ---------- Chạy một lần từ file (CLI, kiểm thử) --------------------------------------------

@dataclass
class RunOutput:
    problem: Problem
    result: Result
    violations: list[Violation]
    out_path: Path | None


def load_problem(path: Path, ruleset_path: Path = DEFAULT_RULESET) -> Problem:
    """Ném InputError (kèm lỗi theo dòng/cột) nếu file sai."""
    return build_problem(read_roster(path), Ruleset.load(ruleset_path))


def run(path: Path, out_path: Path, check_only: bool = False, time_limit: float | None = None,
        ruleset_path: Path = DEFAULT_RULESET) -> RunOutput:
    problem = load_problem(path, ruleset_path)
    if check_only:
        result = Result(status=FEASIBLE, grid=dict(problem.prefilled))
        violations = validate(problem, result.grid, check_only=True)
        result.status = "KIEM_TRA_LOI" if any(v.severity == LOI for v in violations) else "KIEM_TRA_DAT"
    else:
        result = solve(problem, time_limit)
        violations = validate(problem, result.grid) if result.grid else []
    written = None
    if result.grid or result.explanations:
        written = write_roster(path, out_path, problem, result, violations)
    return RunOutput(problem, result, violations, written)


# ---------- Lịch đang mở trên màn hình -------------------------------------------------------

@dataclass
class RosterDoc:
    """Một lịch đang mở. Mỗi lần mở file, tạo tháng mới hay xếp lịch là một bản mới (version mới);
    phần người dùng sửa trên bảng được cộng thêm bằng with_edits() và giữ nguyên version."""
    name: str                       # tên file khi tải về
    source: bytes                   # file Excel làm nền khi xuất (file tải lên hoặc file tạo cho tháng mới)
    raw: RawRoster
    layout: SheetLayout
    grid: dict[Cell, str]           # lịch hiện tại
    pinned: set[Cell]               # ô giữ nguyên khi xếp lại: có sẵn trong file hoặc người dùng nhập
    blocked: set[Cell] = field(default_factory=set)       # ô người dùng xóa: giữ trống khi xếp lại
    fills: dict[Cell, str] = field(default_factory=dict)  # màu tô thêm (ghi chú), "RRGGBB"
    version: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    origin: str = "file"            # file / mau / thang_moi / xep_lich
    note: str = ""                  # mô tả ngắn nguồn gốc lịch, hiện trên màn hình
    ruleset_path: str = str(DEFAULT_RULESET)   # bộ quy tắc của khoa sở hữu lịch này
    rule_overrides: str = ""                    # điều kiện khoa tự chỉnh (JSON), đè lên bộ quy tắc
    called_in: set[Cell] = field(default_factory=set)   # ô người trực CN bị gọi vào làm N (ô ghi N, tô xanh)

    @property
    def days(self) -> list[date]:
        return self.raw.days


def rs(doc: RosterDoc) -> Ruleset:
    """Bộ quy tắc của lịch đang mở (theo khoa, gồm cả điều kiện khoa tự chỉnh)."""
    return ruleset(doc.ruleset_path, doc.rule_overrides)


def open_roster(name: str, data: bytes, origin: str = "file", note: str = "",
                ruleset_path: str | None = None, overrides: str = "") -> RosterDoc:
    """Đọc file Excel theo mẫu của khoa. Ném InputError nếu file sai."""
    rp = ruleset_path or str(DEFAULT_RULESET)
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "lich.xlsx"
        p.write_bytes(data)
        raw = read_roster(p)
        layout = read_layout(p, raw)
    problem = build_problem(raw, ruleset(rp, overrides))   # kiểm tra mã ca, ngày, mã nhân viên trùng
    grid = dict(problem.prefilled)
    return RosterDoc(name=name, source=data, raw=raw, layout=layout, grid=grid, pinned=set(grid),
                     fills=dict(layout.fills), origin=origin, note=note, ruleset_path=rp, rule_overrides=overrides,
                     called_in=set(problem.called_in))


def holidays_in(rules: Ruleset, days: list[date]) -> list[date]:
    """Ngày lễ khoa nhập (hours_target.holidays) nằm trong kỳ `days`."""
    listed = set(rules["hours_target"].get("holidays") or [])
    return [d for d in days if d.isoformat() in listed]


def _wb_bytes(wb) -> bytes:
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def sample_doc(scenario: str, start: date = date(2026, 11, 26), n_days: int = 30) -> RosterDoc:
    """Mở một kịch bản dữ liệu giả lập."""
    return open_roster(f"vao_{scenario}.xlsx", sample_bytes(scenario, start, n_days), origin="mau",
                       note=f"Dữ liệu giả lập, kịch bản {scenario}.")


def sample_bytes(scenario: str, start: date = date(2026, 11, 26), n_days: int = 30) -> bytes:
    from synthetic import generator as gen

    if scenario == "binh_thuong":
        wb = gen.build(start, n_days, gen.normal_leaves(n_days, start))
    elif scenario == "thieu_nguoi":
        leaves = gen.random_leaves(n_days, start, seed=7, count=10)
        leaves.update({(c, 15): "P" for c in ("LeadDD1", "LeadDD2", "LeadDD3", "LeadDD4", "NV10")})
        wb = gen.build(start, n_days, leaves)
    else:
        wb = gen.build(start, n_days, {}, filled=gen.manual_roster(n_days, start))
    return _wb_bytes(wb)


def next_month_days(doc: RosterDoc | None, today: date) -> list[date]:
    """Kỳ lịch sẽ tạo khi bấm "Tạo lịch tháng mới"."""
    return next_period(doc.days if doc else period_containing(today))


def new_month(doc: RosterDoc | None, today: date, ruleset_path: str | None = None,
              dept_name: str = "", overrides: str | None = None, staff_names: tuple[str, str] | None = None) -> RosterDoc:
    """Tạo lịch tháng sau.

    Có lịch đang mở: giữ danh sách nhân sự, khối, chức danh; dòng hành chính lặp lại nhịp tuần
    (AD, 1/2…) của tháng này, bỏ ngày nghỉ; dòng nội trú để trống chờ xếp; mang 2 ngày cuối
    tháng này sang sheet Thang_truoc để giữ quy tắc nghỉ sau ca N.
    Chưa mở lịch nào: tạo tháng kế tiếp của tháng hiện tại với danh sách nhân sự giả lập.
    ruleset_path: bộ quy tắc của khoa (mặc định giữ bộ của lịch cũ); dept_name: tên khoa ghi đầu file.
    """
    rp = ruleset_path or (doc.ruleset_path if doc else str(DEFAULT_RULESET))
    ov = overrides if overrides is not None else (doc.rule_overrides if doc else "")
    days = next_month_days(doc, today)
    label = month_label(days)
    fname = f"Lich_truc_thang_{days[-1].month}_{days[-1].year}.xlsx"
    rs = ruleset(rp, ov)
    if doc is None:
        from synthetic import generator as gen

        data = _wb_bytes(gen.build(days[0], len(days), {}, dept=gen.dept_title(dept_name),
                                   names=staff_names or gen.NURSE_NAMES, holidays=holidays_in(rs, days)))
        return open_roster(fname, data, origin="thang_moi", ruleset_path=rp, overrides=ov,
                           note=f"Lịch {label} mới tạo (danh sách nhân sự giả lập). Nhập ngày nghỉ rồi bấm Xếp lịch.")

    holidays = set(rs["hours_target"]["holidays"])
    prev_label = month_label(doc.days)
    rows: list[SheetRow] = []
    history: dict[str, list[str | None]] = {}
    n_prev = len(doc.days)
    for r in doc.raw.rows:
        kind = rs.classify(r.code)
        if kind == FIXED:
            cur = [doc.grid.get((r.code, d)) for d in range(n_prev)]
            pat = weekly_pattern(cur, doc.days, rs.leave_codes)
            cells = [None if d.isoformat() in holidays else pat[d.weekday()] for d in days]
        else:
            cells = [None] * len(days)
            history[r.code] = tail(doc.grid, r.code, n_prev, HISTORY_DAYS)
        rows.append(SheetRow(r.code, r.title, r.block, cells, kind=kind, lead=rs.is_lead(r.code)))
    notes = [f"Lịch tạo từ lịch {prev_label}: giữ danh sách nhân sự và nhịp tuần của các dòng hành chính; "
             f"dòng nội trú để trống chờ xếp.",
             "Sheet Thang_truoc: 2 ngày cuối của lịch tháng trước, dùng để giữ quy tắc nghỉ sau ca N."]
    wb = build_workbook(days, rows, title=month_title(days), dept=doc.layout.dept or dept_name.upper() or "KHOA",
                        legend=doc.layout.legend or None, notes=notes, history=history,
                        history_days=doc.days[-HISTORY_DAYS:])
    paint_holidays(wb.worksheets[0], days, holidays_in(rs, days))
    return open_roster(fname, _wb_bytes(wb), origin="thang_moi", ruleset_path=rp, overrides=ov,
                       note=f"Lịch {label} mới tạo từ lịch {prev_label}. Dòng hành chính đã điền theo nhịp tuần cũ. "
                            f"Nhập ngày nghỉ (P…) rồi bấm Xếp lịch.")


def with_edits(doc: RosterDoc, edits: dict | None) -> RosterDoc:
    """Cộng phần người dùng sửa trên bảng vào lịch đang mở (giữ version).

    edits = {"cells": {"<dòng>|<ngày>": [mã, ghim]}, "fills": {"<dòng>|<ngày>": "RRGGBB" hoặc ""}}.
    Dữ liệu đến từ trình duyệt nên được kiểm tra lại: mã ca phải hợp lệ, màu đúng dạng.
    """
    if not edits:
        return doc
    valid = rs(doc).valid_codes
    rows, n = doc.raw.rows, len(doc.days)
    grid, pinned, blocked, fills = dict(doc.grid), set(doc.pinned), set(doc.blocked), dict(doc.fills)

    def cell_of(key) -> Cell | None:
        try:
            i, d = (int(x) for x in str(key).split("|"))
        except ValueError:
            return None
        return (rows[i].code, d) if 0 <= i < len(rows) and 0 <= d < n else None

    for key, val in (edits.get("cells") or {}).items():
        cell = cell_of(key)
        if cell is None or not isinstance(val, (list, tuple)) or len(val) != 2:
            continue
        v = str(val[0] or "").strip() or None
        if v is not None and v not in valid:
            continue
        grid.pop(cell, None)
        pinned.discard(cell)
        blocked.discard(cell)
        if v:
            grid[cell] = v
        if val[1]:
            (pinned if v else blocked).add(cell)
    for key, f in (edits.get("fills") or {}).items():
        cell = cell_of(key)
        f = str(f or "").upper()
        if cell is None or (f and not _FILL_RE.match(f)):
            continue
        if f:
            fills[cell] = f
        else:
            fills.pop(cell, None)
    called = {c for c in doc.called_in if grid.get(c) == "N"}       # ô CN bị gọi mà người dùng đổi mã thì bỏ đánh dấu
    return replace(doc, grid=grid, pinned=pinned, blocked=blocked, fills=fills, called_in=called)


def problem_of(doc: RosterDoc, for_solver: bool = False,
               prefs: dict[Cell, str] | None = None, targets: dict[str, int] | None = None) -> Problem:
    """Dựng bài toán từ lịch đang mở.

    for_solver=False: mọi ô hiện có (để kiểm tra lịch đang hiện).
    for_solver=True: chỉ ô giữ nguyên (dòng hành chính và ô đã ghim); ô máy xếp trước đó được xếp lại;
    ô người dùng đã xóa phải để trống.
    targets: mục tiêu giờ riêng của từng người cho máy xếp (ưu tiên nghỉ bù), không đổi phần kiểm tra.
    """
    rules = rs(doc)
    n = len(doc.days)
    rows = []
    for r in doc.raw.rows:
        fixed = rules.classify(r.code) == FIXED
        cells = [doc.grid.get((r.code, d)) if (not for_solver or fixed or (r.code, d) in doc.pinned) else None
                 for d in range(n)]
        rows.append(replace(r, cells=cells))
    problem = build_problem(replace(doc.raw, rows=rows, called_in=[]), rules,
                            blocked=doc.blocked if for_solver else None, called_in=doc.called_in)
    problem.preferences = dict(prefs or {})
    problem.staff_targets = dict(targets or {})
    return problem


def check(doc: RosterDoc) -> tuple[Problem, list[Violation]]:
    """Kiểm tra lịch đang hiện (kể cả phần vừa sửa) bằng validator độc lập."""
    problem = problem_of(doc)
    return problem, validate(problem, doc.grid, check_only=True)


@dataclass
class SolveOutcome:
    doc: RosterDoc | None           # lịch mới (None nếu không xếp được)
    result: Result
    violations: list[Violation]     # validator độc lập so với đầu vào của lần xếp này


def solve_doc(doc: RosterDoc, time_limit: float | None = None,
              prefs: dict[Cell, str] | None = None, targets: dict[str, int] | None = None) -> SolveOutcome:
    """Xếp lịch: giữ ô đã ghim, xếp lại các ô còn lại. Không xếp được thì không đổi lịch.
    prefs: nguyện vọng ca của nhân viên (mã NV, chỉ số ngày) -> loại; máy cố đáp ứng, không bảo đảm.
    targets: mục tiêu giờ riêng của từng người (người còn giờ thừa được xếp ít giờ hơn để nghỉ bù)."""
    problem = problem_of(doc, for_solver=True, prefs=prefs, targets=targets)
    result = solve(problem, time_limit)
    if result.status not in (OPTIMAL, FEASIBLE) or not result.grid:
        return SolveOutcome(None, result, [])
    violations = validate(problem, result.grid)
    new = replace(doc, grid=dict(result.grid), version=uuid.uuid4().hex[:12], origin="xep_lich")
    return SolveOutcome(new, result, violations)


def export_doc(doc: RosterDoc, violations: list[Violation], wall_time: float = 0.0,
               ledger: dict | None = None) -> bytes:
    """File Excel đúng mẫu của khoa, chứa lịch đang hiện (kể cả phần vừa sửa), sheet Kiem_tra, Thong_ke
    và sheet Ghi_no (sổ giờ thừa) khi có `ledger`."""
    problem = problem_of(doc)
    status = "KIEM_TRA_LOI" if any(v.severity == LOI for v in violations) else "KIEM_TRA_DAT"
    result = Result(status=status, grid=dict(doc.grid), wall_time=wall_time)
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "nen.xlsx", Path(tmp) / "ket_qua.xlsx"
        src.write_bytes(doc.source)
        write_roster(src, dst, problem, result, violations, fills=doc.fills, ledger=ledger)
        return dst.read_bytes()


WEEKDAY_VI = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]


def _csv_safe(v) -> str:
    """Chặn chèn công thức khi mở CSV bằng Excel: ô không được bắt đầu bằng = + - @."""
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else s


def export_csv(doc: RosterDoc, unit: str = "", adjusted: set[Cell] | None = None) -> bytes:
    """Lịch dạng bảng dài, mỗi dòng một người một ngày (đọc được bằng Excel hoặc phần mềm khác).
    Chưa phải định dạng nhập SAP: KHTH chưa gửi định dạng."""
    import csv

    rules = rs(doc)
    problem = problem_of(doc)
    kind = {s.code: s.kind for s in problem.staff}
    labels = {"noi_tru": "noi_tru", "co_dinh": "co_dinh", "du_phong": "du_phong"}
    adjusted = adjusted or set()
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["don_vi", "ky", "ma_nv", "chuc_danh", "khoi", "loai_nhan_su", "ngay", "thu", "ma_ca", "gio",
                "nghi", "ngay_le", "ghi_chu"])
    period = month_label(doc.days)
    for r in doc.raw.rows:
        for d, day in enumerate(doc.days):
            code = doc.grid.get((r.code, d))
            notes = []
            if (r.code, d) in doc.called_in:
                notes.append("CN bị gọi vào làm N")
            if (r.code, d) in adjusted:
                notes.append("đổi sau chốt")
            w.writerow([_csv_safe(x) for x in (
                unit, period, r.code, r.title, r.block, labels.get(kind.get(r.code, ""), ""), day.isoformat(),
                WEEKDAY_VI[day.weekday()], code or "", rules.hours_of(code),
                "x" if code in rules.leave_codes else "", "x" if problem.is_holiday(d) else "", "; ".join(notes))])
    return ("﻿" + buf.getvalue()).encode("utf-8")       # BOM: Excel mở đúng tiếng Việt


def with_staff(doc: RosterDoc, staff: list[tuple[str, str, str]], note: str = "") -> RosterDoc:
    """Lịch đang mở với danh sách nhân sự mới: [(mã NV, chức danh, khối), ...] theo thứ tự dòng.

    Dựng lại file nền theo mẫu của khoa (như khi tạo lịch tháng sau); giữ ô lịch, ô ghim, ô đã xóa,
    màu tô, ngày lễ và lịch tháng trước của những người còn trong danh sách. Định dạng riêng của file
    tải lên (độ rộng cột, ghi chú cuối sheet, sheet khác) không giữ được.
    Ném InputError nếu danh sách mới không dùng được (mã trùng, không còn ai đứng đầu tua...).
    """
    rules = rs(doc)
    old = {r.code: r for r in doc.raw.rows}
    n = len(doc.days)
    rows = [SheetRow(code, title, block, list(old[code].cells) if code in old else [None] * n,
                     kind=rules.classify(code), lead=rules.is_lead(code)) for code, title, block in staff]
    codes = {c for c, _, _ in staff}
    history = {c: v for c, v in doc.raw.history.items() if c in codes}
    wb = build_workbook(doc.days, rows, title=doc.layout.title or month_title(doc.days),
                        dept=doc.layout.dept or "KHOA", legend=doc.layout.legend or None,
                        notes=[note] if note else None, history=history,
                        history_days=doc.raw.history_days if history else None)
    holidays = set(doc.raw.holidays)
    for d, day in enumerate(doc.days):
        if day in holidays:
            paint_holidays(wb.worksheets[0], doc.days, [day],
                           color="FF" + (doc.layout.holiday_fills.get(d) or HOLIDAY_FILL[-6:]))
    new = open_roster(doc.name, _wb_bytes(wb), origin=doc.origin, note=doc.note, ruleset_path=doc.ruleset_path,
                      overrides=doc.rule_overrides)
    keep = codes.__contains__
    return replace(new, grid={k: v for k, v in doc.grid.items() if keep(k[0])},
                   pinned={c for c in doc.pinned if keep(c[0])}, blocked={c for c in doc.blocked if keep(c[0])},
                   fills={k: v for k, v in doc.fills.items() if keep(k[0])},
                   called_in={c for c in doc.called_in if keep(c[0])}, version=doc.version)


def download_name(doc: RosterDoc) -> str:
    stem = Path(doc.name).stem
    return f"{stem}.xlsx" if doc.origin == "thang_moi" and not stem.endswith("_ket_qua") else f"{stem}_ket_qua.xlsx"
