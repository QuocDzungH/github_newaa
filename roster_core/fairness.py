"""Thống kê từng người để xem lịch có chia đều không."""
from __future__ import annotations

from dataclasses import dataclass

from .models import INPATIENT, Problem


@dataclass
class StaffStats:
    code: str
    group: int | None
    tier: int | None
    D: int
    N: int
    AD: int
    CN: int
    leave: int
    sundays_worked: int
    hours: int
    quota: int
    cn_called: int = 0          # số lần đang trực CN bị gọi vào làm N (ô N tô xanh)


def staff_stats(problem: Problem, grid: dict[tuple[str, int], str]) -> list[StaffStats]:
    rs = problem.ruleset
    quota = problem.monthly_quota()
    rows = []
    for s in problem.staff:
        if s.kind != INPATIENT:
            continue
        cells = [grid.get((s.code, d)) for d in range(problem.n_days)]
        rows.append(StaffStats(
            code=s.code, group=s.group, tier=s.tier,
            D=cells.count("D"), N=cells.count("N"), AD=cells.count("AD"), CN=cells.count("CN"),
            leave=sum(1 for c in cells if c in rs.leave_codes),
            sundays_worked=sum(1 for d, c in enumerate(cells) if problem.is_sunday(d) and c in ("D", "N", "AD")),
            hours=sum(rs.hours_of(c) for c in cells),
            quota=quota,
            cn_called=sum(1 for d in range(problem.n_days) if (s.code, d) in problem.called_in),
        ))
    return rows


def spread(values: list[int]) -> int:
    return max(values) - min(values) if values else 0
