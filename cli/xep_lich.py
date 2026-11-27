"""Xếp lịch trực từ file Excel mẫu, hoặc kiểm tra một lịch đã xếp tay.

    python -m cli.xep_lich data/vao_binh_thuong.xlsx -o data/ket_qua.xlsx
    python -m cli.xep_lich data/lich_tu_xep.xlsx --kiem-tra -o data/ket_qua_kiem_tra.xlsx
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from io_excel.reader import read_roster
from io_excel.writer import write_roster
from roster_core.data_builder import build_problem
from roster_core.fairness import spread, staff_stats
from roster_core.models import FEASIBLE, MODEL_INVALID, OPTIMAL, STATUS_TEXT, InputError, Result, Ruleset
from roster_core.optimizer import solve
from roster_core.validator import LOI, summary, validate

DEFAULT_RULESET = Path(__file__).resolve().parent.parent / "rulesets" / "khoa_san_dieu_duong.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Xếp lịch trực điều dưỡng Khoa Sản (dữ liệu giả lập)")
    ap.add_argument("input", help="File Excel theo mẫu của khoa (.xlsx)")
    ap.add_argument("-o", "--out", help="File kết quả (.xlsx)")
    ap.add_argument("--ruleset", default=str(DEFAULT_RULESET))
    ap.add_argument("--time-limit", type=float, default=None, help="Giới hạn thời gian giải (giây)")
    ap.add_argument("--kiem-tra", action="store_true", help="Chỉ kiểm tra lịch đã có, không xếp lại")
    a = ap.parse_args(argv)

    out = Path(a.out) if a.out else Path(a.input).with_name(Path(a.input).stem + "_ket_qua.xlsx")
    try:
        ruleset = Ruleset.load(a.ruleset)
        problem = build_problem(read_roster(a.input), ruleset)
    except InputError as e:
        print(f"[{MODEL_INVALID}] {STATUS_TEXT[MODEL_INVALID]}")
        for err in e.errors:
            print("  -", err)
        return 2

    if a.kiem_tra:
        result = Result(status=FEASIBLE, grid=dict(problem.prefilled))
        violations = validate(problem, result.grid, check_only=True)
        result.status = "KIEM_TRA_LOI" if any(v.severity == LOI for v in violations) else "KIEM_TRA_DAT"
        print("Chế độ kiểm tra lịch đã xếp (không xếp lại).")
    else:
        result = solve(problem, a.time_limit)
        violations = validate(problem, result.grid) if result.grid else []

    print(f"[{result.status}] {STATUS_TEXT[result.status]}")
    print(f"Thời gian máy chạy: {result.wall_time:.1f} giây")
    for msg in result.explanations:
        print("  -", msg)

    if result.grid:
        ok, total, warns = summary(violations, ruleset.data)
        print(f"Validator độc lập: đạt {ok}/{total} quy tắc bắt buộc, {warns} cảnh báo.")
        for v in violations:
            if v.severity == LOI:
                print("  LỖI:", v.message)
        stats = staff_stats(problem, result.grid)
        if stats:
            hours = [s.hours for s in stats]
            lo, hi = problem.hours_range()
            print(f"Tổng giờ nội trú: {min(hours)}–{max(hours)}h (định mức {stats[0].quota}h, cho phép {lo}–{hi}h). "
                  f"Chênh ca N: {spread([s.N for s in stats])}. Chênh ca CN: {spread([s.CN for s in stats])}. "
                  f"Chênh Chủ nhật đi làm: {spread([s.sundays_worked for s in stats])}.")
            if problem.holidays:
                print("Ngày lễ (cột tô tím hồng): " + ", ".join(f"{d:%d/%m}" for d in sorted(problem.holidays)) + ".")
    if result.grid or result.explanations:
        write_roster(a.input, out, problem, result, violations)
        print(f"Đã ghi: {out}")
    return 0 if result.status in (OPTIMAL, FEASIBLE, "KIEM_TRA_DAT") else 1


if __name__ == "__main__":
    sys.exit(main())
