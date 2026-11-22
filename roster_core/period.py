"""Kỳ lịch (tháng) và cách dựng lịch tháng sau từ lịch tháng này.

Lịch của khoa chạy từ ngày 26 tháng trước đến ngày 25 tháng này và mang tên tháng
của ngày cuối: 26/11–25/12/2026 là "LỊCH TRỰC THÁNG 12. 2026".
"""
from __future__ import annotations

from calendar import monthrange
from collections import Counter
from datetime import date, timedelta

DEFAULT_START_DAY = 26
HISTORY_DAYS = 2        # số ngày cuối tháng trước mang sang để giữ quy tắc nghỉ sau ca N


def add_months(d: date, k: int) -> date:
    """Cùng ngày của k tháng sau (ngày lớn hơn số ngày của tháng đó thì lấy ngày cuối tháng)."""
    y, m = divmod(d.month - 1 + k, 12)
    y, m = d.year + y, m + 1
    return date(y, m, min(d.day, monthrange(y, m)[1]))


def _span(start: date) -> list[date]:
    end = add_months(start, 1) - timedelta(days=1)
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def next_period(days: list[date]) -> list[date]:
    """Kỳ lịch ngay sau kỳ `days`: bắt đầu ngày kế tiếp, dài đúng một tháng."""
    return _span(days[-1] + timedelta(days=1))


def period_containing(today: date, start_day: int = DEFAULT_START_DAY) -> list[date]:
    """Kỳ lịch chứa ngày `today` (mặc định kỳ 26 tháng trước – 25 tháng này)."""
    first = today.replace(day=1)
    start = first if today.day >= start_day else add_months(first, -1)
    start = start.replace(day=min(start_day, monthrange(start.year, start.month)[1]))
    return _span(start)


def month_of(days: list[date]) -> tuple[int, int]:
    """(tháng, năm) mà kỳ lịch mang tên: tháng của ngày cuối kỳ."""
    return days[-1].month, days[-1].year


def month_title(days: list[date]) -> str:
    m, y = month_of(days)
    return f"LỊCH TRỰC THÁNG {m}. {y}"


def month_label(days: list[date]) -> str:
    m, y = month_of(days)
    return f"Tháng {m}/{y}"


def weekly_pattern(cells: list[str | None], days: list[date], ignore: set[str]) -> dict[int, str | None]:
    """Mã ca thường gặp nhất theo từng thứ trong tuần (0 = Thứ 2), bỏ qua các mã trong `ignore`
    (ngày nghỉ). Dùng cho dòng hành chính khi tạo lịch tháng sau."""
    seen: dict[int, Counter] = {}
    for v, d in zip(cells, days):
        if v in ignore:
            continue
        seen.setdefault(d.weekday(), Counter())[v] += 1
    out: dict[int, str | None] = {}
    for wd in range(7):
        c = seen.get(wd)
        out[wd] = c.most_common(1)[0][0] if c else None
    return out


def tail(grid: dict[tuple[str, int], str], code: str, n_days: int, k: int = HISTORY_DAYS) -> list[str | None]:
    """k ngày cuối kỳ của một người (cũ -> mới)."""
    return [grid.get((code, d)) for d in range(max(0, n_days - k), n_days)]
