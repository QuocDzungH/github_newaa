"""Nguyện vọng ca của nhân viên: quy tắc "nên có", máy cố đáp ứng nhưng không bảo đảm.

Khác đơn xin nghỉ (P, NB…): đơn nghỉ được duyệt là ô có sẵn, máy phải giữ; nguyện vọng chỉ là
một khoản phạt trong hàm mục tiêu (weights.preference_unmet), không bao giờ đánh đổi quy tắc bắt buộc.

Dùng chung cho optimizer (khoản phạt) và giao diện (đếm số nguyện vọng được đáp ứng), nên không import ortools.
"""
from __future__ import annotations

OFF = "OFF"          # muốn nghỉ ngày đó (không D, N, AD, CN)
WANT_D = "D"         # muốn ca ngày
WANT_N = "N"         # muốn ca đêm
NO_N = "NO_N"        # không muốn trực đêm ngày đó

KINDS = {OFF: "Muốn nghỉ", WANT_D: "Muốn ca ngày (D)", WANT_N: "Muốn ca đêm (N)", NO_N: "Không muốn trực đêm"}
WORK = ("D", "N", "AD", "CN")
DEFAULT_WEIGHT = 25
DEFAULT_MAX_PER_STAFF = 6


def met(kind: str, code: str | None) -> bool:
    """Nguyện vọng `kind` có được đáp ứng khi ô lịch là `code` không. Ô có mã nghỉ (P…) tính là nghỉ."""
    if kind == OFF:
        return code not in WORK
    if kind == WANT_D:
        return code == "D"
    if kind == WANT_N:
        return code == "N"
    if kind == NO_N:
        return code != "N"
    return True


def summary(prefs: dict[tuple[str, int], str], grid: dict[tuple[str, int], str]) -> tuple[int, int]:
    """(số nguyện vọng được đáp ứng, tổng số nguyện vọng) trên lịch `grid`."""
    ok = sum(1 for (s, d), k in prefs.items() if met(k, grid.get((s, d))))
    return ok, len(prefs)


def weight(ruleset) -> int:
    return int(ruleset["weights"].get("preference_unmet", DEFAULT_WEIGHT))


def max_per_staff(ruleset) -> int:
    return int((ruleset.data.get("preferences") or {}).get("max_per_staff", DEFAULT_MAX_PER_STAFF))
