"""Bảng lịch sửa trực tiếp như Excel (Streamlit components v2, không cần cài thêm gói).

Python gửi lịch đang mở cho trình duyệt; trình duyệt tô màu ngay khi sửa và gửi lại phần
đã sửa qua trạng thái "edits". Dữ liệu chỉ đi giữa trình duyệt và Streamlit trên máy này.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from io_excel.reader import DERIVED_FILLS
from io_excel.template import CF_COLORS, C_SUB_LEAD, HOLIDAY_FILL
from roster_core.models import Problem, Violation
from roster_core.period import month_title
from roster_core.validator import LOI

_DIR = Path(__file__).resolve().parent
_component = st.components.v2.component(
    "sc04_roster_grid",
    js=(_DIR / "roster_grid.js").read_text(encoding="utf-8"),
    css=(_DIR / "roster_grid.css").read_text(encoding="utf-8"),
)

WEEKDAY = ["T.2", "T.3", "T.4", "T.5", "T.6", "T.7", "CN"]
# Chú thích màu theo mã ca (quy tắc của file mẫu). Nếu file có chú thích riêng thì dùng chữ của file.
CODE_LEGEND = [
    (CF_COLORS["SUNDAY"], "Ngày chủ nhật"),
    (CF_COLORS["AD_INPATIENT"], "Lịch AD (khối nội trú)"),
    (CF_COLORS["CN"], "Lịch call N"),
    (CF_COLORS["P"], "Nghỉ phép (P)"),
    (C_SUB_LEAD, "NV thay Lead đứng đầu tua"),
    (HOLIDAY_FILL, "Ngày lễ (cột tô tím hồng trong file)"),
]
# Màu tô ghi chú mặc định khi file không có chú thích riêng
DEFAULT_PAINT = [("FFFF00", "Ghi chú vàng"), ("E8559B", "Ghi chú hồng"), ("D9A6E6", "Ghi chú tím nhạt")]


def roster_grid(payload: dict, key: str) -> dict:
    """Vẽ bảng; trả về phần người dùng đã sửa so với lịch đang mở: {"cells": {...}, "fills": {...}}."""
    res = _component(key=key, data=payload, default={"edits": {}}, on_edits_change=lambda: None,
                     height="content")
    edits = getattr(res, "edits", None)
    return edits if isinstance(edits, dict) else {}


def marks_of(violations: list[Violation], row_index: dict[str, int]) -> dict:
    """Lỗi quy tắc bắt buộc -> đánh dấu ô (theo người và ngày) hoặc cả ngày."""
    cells: dict[str, list[str]] = {}
    days: dict[str, list[str]] = {}
    for v in violations:
        if v.severity != LOI or v.day is None:
            continue
        if v.staff is not None and v.staff in row_index:
            cells.setdefault(f"{row_index[v.staff]}|{v.day}", []).append(v.message)
        else:
            days.setdefault(str(v.day), []).append(v.message)
    return {"cells": {k: "\n".join(m) for k, m in cells.items()},
            "days": {k: "\n".join(m) for k, m in days.items()}}


def payload_of(doc, problem: Problem, violations: list[Violation]) -> dict:
    """Dữ liệu cho bảng: lịch đang mở (doc) + bài toán đã dựng (để biết loại nhân sự) + lỗi."""
    rs = problem.ruleset
    days = doc.raw.days
    kind = {s.code: s.kind for s in problem.staff}
    rows = doc.raw.rows
    row_index = {r.code: i for i, r in enumerate(rows)}
    subs = set(rs["staff_groups"]["lead_substitutes"])
    hdays = doc.raw.history_days
    t = rs["ad_target"]
    tier = {s.code: s.tier for s in problem.staff}
    hol_fill = doc.layout.holiday_fills

    def ad_range(i: int) -> list[int] | None:
        if not problem.is_working_day(i):
            return None
        if problem.is_saturday(i):
            return [int(t["saturday_min"]), int(t["saturday_max"])]
        return [int(t["weekday_min"]), int(t["weekday_max"])]

    def hol(i: int) -> str | None:
        return (hol_fill.get(i) or HOLIDAY_FILL[-6:]) if problem.is_holiday(i) else None

    file_legend = {c: text for c, text in doc.layout.legend}
    legend = [{"color": c[-6:], "text": file_legend.get(c[-6:], text)} for c, text in CODE_LEGEND]
    paint = [(c, text) for c, text in doc.layout.legend if c not in DERIVED_FILLS] or DEFAULT_PAINT
    legend += [{"color": c, "text": text} for c, text in paint]

    hours = {c: rs.hours_of(c) for c in sorted(rs.valid_codes)}
    cn_need = int(rs["coverage"]["CN_per_day"])

    def ev(i: int) -> str | None:
        return f"cần {problem.need('D', i)}D, {problem.need('N', i)}N" if problem.event(i) else None

    return {
        "doc_id": doc.version,
        "dept": doc.layout.dept or "KHOA SẢN",
        "title": doc.layout.title or month_title(days),
        "notes": doc.layout.notes[:2],
        "days": [{"n": f"{d:%d}", "wd": WEEKDAY[d.weekday()], "date": f"{d:%d/%m}", "sun": d.weekday() == 6,
                  "hol": hol(i), "ev": ev(i)} for i, d in enumerate(days)],
        # số người cần mỗi ngày (ngày sự kiện cần nhiều hơn); ô CN bị gọi vào làm N (không tính vào tua N)
        "coverage_days": [{"D": problem.need("D", i), "N": problem.need("N", i), "CN": cn_need}
                          for i in range(len(days))],
        "called": [f"{row_index[s]}|{d}" for s, d in sorted(getattr(doc, "called_in", set())) if s in row_index],
        "hist_days": [{"n": f"{d:%d}", "wd": WEEKDAY[d.weekday()], "date": f"{d:%d/%m}"} for d in hdays],
        "rows": [{
            "code": r.code, "title": r.title, "block": r.block or "",
            "kind": kind.get(r.code, "co_dinh"), "lead": rs.is_lead(r.code), "sub": r.code in subs,
            "name_fill": doc.layout.name_fills.get(r.code),
            "tier": tier.get(r.code),
            "hist": [v or "" for v in doc.raw.history.get(r.code, [])] if hdays else [],
        } for r in rows],
        "cells": [[doc.grid.get((r.code, d)) or "" for d in range(len(days))] for r in rows],
        "pins": [[1 if (r.code, d) in doc.pinned or (r.code, d) in doc.blocked else 0 for d in range(len(days))]
                 for r in rows],
        "fills": [[doc.fills.get((r.code, d)) for d in range(len(days))] for r in rows],
        "codes": [c for c in ["AD", "1/2", "D", "N", "16", "P", "NB", "CN", "M", "L", "B", "KH", "TL", "O"]
                  if c in rs.valid_codes] + sorted(rs.valid_codes - {"AD", "1/2", "D", "N", "16", "P", "NB", "CN",
                                                                     "M", "L", "B", "KH", "TL", "O"}),
        "leave": list(rs["leave_codes"]),
        "count_codes": list(t["count_codes"]),
        "hours": hours,
        "coverage": {"D": int(rs["coverage"]["D_per_day"]), "N": int(rs["coverage"]["N_per_day"]),
                     "CN": int(rs["coverage"]["CN_per_day"])},
        "quota": problem.monthly_quota(),
        "hours_range": list(problem.hours_range()),
        "ad_range": [ad_range(i) for i in range(len(days))],
        "legend": legend,
        "paint": [{"color": c, "text": text} for c, text in paint],
        "marks": marks_of(violations, row_index),
    }
