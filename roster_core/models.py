"""Kiểu dữ liệu dùng chung cho lõi xếp lịch.

File này chỉ chứa dữ liệu, không chứa logic xếp lịch. Cả solver và validator
đều import file này; validator KHÔNG được import constraints.py.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

# Trạng thái kết quả, theo PRD v1.2 mục 7.6
OPTIMAL = "OPTIMAL"
FEASIBLE = "FEASIBLE"
INFEASIBLE = "INFEASIBLE"
UNKNOWN = "UNKNOWN"
MODEL_INVALID = "MODEL_INVALID"

STATUS_TEXT = {
    OPTIMAL: "Đã xếp được lịch, và đã chứng minh đây là phương án tốt nhất theo các mục tiêu.",
    FEASIBLE: "Đã xếp được lịch thỏa mọi quy tắc bắt buộc; hết giờ trước khi chứng minh được là tốt nhất.",
    INFEASIBLE: "Không có cách xếp nào thỏa hết các quy tắc bắt buộc.",
    UNKNOWN: "Hết giờ mà chưa tìm được lịch nào, cũng chưa kết luận được là vô nghiệm.",
    MODEL_INVALID: "Dữ liệu đầu vào không hợp lệ, chưa thể xếp lịch.",
    "KIEM_TRA_DAT": "Lịch có sẵn đạt mọi quy tắc bắt buộc.",
    "KIEM_TRA_LOI": "Lịch có sẵn vi phạm quy tắc bắt buộc (xem chi tiết).",
    "DA_SUA_DAT": "Lịch đã sửa tay vẫn đạt mọi quy tắc bắt buộc.",
    "DA_SUA_LOI": "Lịch đã sửa tay vi phạm quy tắc bắt buộc (xem chi tiết).",
}

# Loại nhân sự
INPATIENT = "noi_tru"   # solver xếp lịch cho nhóm này
FIXED = "co_dinh"       # giữ nguyên như file đầu vào (HCT, HC, OUT1-3)
RESERVE = "du_phong"    # chỉ gọi khi thiếu người (OUT4-5)

WORK_CODES = ("D", "N", "AD", "CN")


class InputError(Exception):
    """Lỗi dữ liệu đầu vào, kèm danh sách lỗi theo dòng/cột."""

    def __init__(self, errors: list[str]):
        super().__init__("\n".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class Ruleset:
    data: dict[str, Any]

    @classmethod
    def load(cls, path: str | Path) -> "Ruleset":
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        required = ["shift_hours", "leave_codes", "leave_hours", "staff_groups",
                    "coverage", "hard_rules", "ad_target", "hours_target", "weights", "solver"]
        missing = [k for k in required if k not in data]
        if missing:
            raise InputError([f"Ruleset thiếu mục: {', '.join(missing)}"])
        return cls(data)

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    @property
    def id(self) -> str:
        return f"{self.data.get('ruleset_id', 'ruleset')} v{self.data.get('version', '?')}"

    @property
    def leave_codes(self) -> set[str]:
        return set(self.data["leave_codes"])

    @property
    def valid_codes(self) -> set[str]:
        return set(self.data["shift_hours"]) | self.leave_codes

    def hours_of(self, code: str | None) -> int:
        if code is None:
            return 0
        if code in self.data["shift_hours"]:
            return int(self.data["shift_hours"][code])
        return int(self.data["leave_hours"].get(code, 0))

    def classify(self, staff_code: str) -> str:
        g = self.data["staff_groups"]
        if re.match(g["inpatient_regex"], staff_code):
            return INPATIENT
        if re.match(g["reserve_regex"], staff_code):
            return RESERVE
        return FIXED

    def is_lead(self, staff_code: str) -> bool:
        return bool(re.match(self.data["staff_groups"]["lead_regex"], staff_code))

    def can_lead(self, staff_code: str) -> bool:
        return self.is_lead(staff_code) or staff_code in self.data["staff_groups"]["lead_substitutes"]

    def is_hc(self, staff_code: str) -> bool:
        """Người thuộc khối hành chính (nghỉ thì khối nội trú phải làm AD bù)."""
        return bool(re.match(self.data["staff_groups"].get("hc_regex", r"^HCT?\d+$"), staff_code))


@dataclass(frozen=True)
class Staff:
    code: str
    title: str
    row: int            # dòng trong file Excel (để báo lỗi và ghi lại)
    kind: str           # INPATIENT / FIXED / RESERVE
    is_lead: bool
    can_lead: bool
    group: int | None   # nhóm (tua) của điều dưỡng nội trú, đánh số từ 1
    block: str = ""     # tên khối ở cột B của file, ví dụ "Nội trú"
    # Cọc (mức kinh nghiệm) của điều dưỡng nội trú = vị trí trong tua theo thứ tự dòng của file:
    # Lead = cọc 1, ba người sau là cọc 2, 3, 4. None với người ngoài tua.
    tier: int | None = None


@dataclass
class Problem:
    """Bài toán đã chuẩn hóa: ai, ngày nào, ô nào đã điền sẵn."""

    days: list[date]
    staff: list[Staff]
    prefilled: dict[tuple[str, int], str]   # (mã NV, chỉ số ngày) -> mã ca có sẵn trong file
    ruleset: Ruleset
    day_columns: list[int]                  # số cột Excel của từng ngày
    date_row: int | None = None             # dòng Excel ghi ngày; dòng trên nó ghi thứ
    # Mã ca các ngày cuối của lịch tháng trước (cũ -> mới), để giữ quy tắc nghỉ sau ca N qua ranh giới tháng
    history: dict[str, list[str | None]] = field(default_factory=dict)
    # Ô người dùng đã xóa trên màn hình: khi xếp lại phải để trống
    blocked: set[tuple[str, int]] = field(default_factory=set)
    # Ngày lễ đọc từ file (cột tô tím hồng), cộng với danh sách hours_target.holidays của ruleset
    holidays: set[date] = field(default_factory=set)
    # Nguyện vọng ca của nhân viên: (mã NV, chỉ số ngày) -> loại (xem preferences.py). Chỉ là quy tắc nên có.
    preferences: dict[tuple[str, int], str] = field(default_factory=dict)
    # Ô người trực CN bị gọi vào làm ca N (ô ghi N, tô xanh): người đó vẫn là người CN của ngày,
    # làm thêm ngoài tua N (không tính vào số người tua N), tính giờ như ca N.
    called_in: set[tuple[str, int]] = field(default_factory=set)
    # Mục tiêu giờ riêng của từng người cho bộ giải (ví dụ người còn giờ thừa được xếp ít giờ hơn để nghỉ bù).
    # Chỉ đổi điểm mục tiêu của máy, không đổi khoảng giờ cho phép mà phần kiểm tra dùng.
    staff_targets: dict[str, int] = field(default_factory=dict)

    @property
    def n_days(self) -> int:
        return len(self.days)

    def seats(self, shift: str) -> int:
        """Số người thường ngày của tua D hoặc N (coverage), cũng là số chỗ cọc của tua."""
        return int(self.ruleset["coverage"]["D_per_day" if shift == "D" else "N_per_day"])

    def event(self, d: int) -> dict | None:
        """Ngày sự kiện (khoa cần thêm người) chứa ngày d, nếu có: {"D": số người, "N": số người, "note": ...}."""
        ev = (self.ruleset.data.get("events") or {}).get(self.days[d].isoformat())
        return ev if isinstance(ev, dict) else None

    def need(self, shift: str, d: int) -> int:
        """Số người cần cho tua D hoặc N ngày d: ngày sự kiện thì theo số khoa đặt (không thấp hơn ngày thường)."""
        base = self.seats(shift)
        ev = self.event(d)
        return max(base, int(ev.get(shift, base))) if ev else base

    def is_called_in(self, code: str, d: int) -> bool:
        return (code, d) in self.called_in

    def n_called_in(self, d: int) -> int:
        return sum(1 for _, dd in self.called_in if dd == d)

    def before(self, code: str, k: int) -> str | None:
        """Mã ca của người `code` k ngày trước ngày đầu kỳ (k=1 là ngày cuối tháng trước)."""
        h = self.history.get(code) or []
        return h[-k] if 0 < k <= len(h) else None

    def is_working_day(self, d: int) -> bool:
        """Ngày làm hành chính: không phải Chủ nhật, không phải ngày lễ."""
        return not self.is_sunday(d) and not self.is_holiday(d)

    def is_sunday(self, d: int) -> bool:
        return self.days[d].weekday() == 6

    def is_saturday(self, d: int) -> bool:
        return self.days[d].weekday() == 5

    def is_weekend(self, d: int) -> bool:
        return self.days[d].weekday() >= 5

    def is_holiday(self, d: int) -> bool:
        day = self.days[d]
        return day in self.holidays or day.isoformat() in set(self.ruleset["hours_target"]["holidays"])

    def by_kind(self, kind: str) -> list[Staff]:
        return [s for s in self.staff if s.kind == kind]

    def monthly_quota(self) -> int:
        ht = self.ruleset["hours_target"]
        working = sum(1 for d in range(self.n_days) if not self.is_sunday(d) and not self.is_holiday(d))
        return working * int(ht["hours_per_working_day"])

    def full_weeks(self) -> list[list[int]]:
        """Các tuần trọn vẹn (Thứ 2 – Chủ nhật) nằm hẳn trong kỳ, mỗi tuần là danh sách chỉ số ngày."""
        out, d = [], 0
        while d < self.n_days and self.days[d].weekday() != 0:
            d += 1
        while d + 7 <= self.n_days:
            out.append(list(range(d, d + 7)))
            d += 7
        return out

    def week_hours_range(self) -> tuple[int, int] | None:
        """Khoảng giờ mỗi tuần (min_hours_per_week..max_hours_per_week); None nếu khoa không đặt."""
        ht = self.ruleset["hours_target"]
        lo, hi = int(ht.get("min_hours_per_week") or 0), int(ht.get("max_hours_per_week") or 0)
        return (lo, hi or 10_000) if lo or hi else None

    def hours_range(self) -> tuple[int, int]:
        """Khoảng tổng giờ/tháng cho phép của điều dưỡng nội trú (min_hours..max_hours)."""
        ht = self.ruleset["hours_target"]
        q = self.monthly_quota()
        return int(ht.get("min_hours", q)), int(ht.get("max_hours", q))

    def min_hours_hard(self) -> bool:
        """Khoa bật "giờ tối thiểu mỗi kỳ là bắt buộc" (K5): dưới mức là lỗi, không chỉ cảnh báo."""
        return bool(self.ruleset["hard_rules"].get("min_hours_hard"))

    def min_week_hours_hard(self) -> bool:
        """Khoa bật "giờ tối thiểu mỗi tuần là bắt buộc": tuần trọn (T2–CN) dưới mức là lỗi V12, không chỉ cảnh báo W6."""
        wk = self.week_hours_range()
        return bool(self.ruleset["hard_rules"].get("min_week_hours_hard")) and bool(wk and wk[0])


@dataclass
class Violation:
    rule: str
    severity: str          # "LOI" (vi phạm quy tắc bắt buộc) hoặc "CANH_BAO"
    message: str
    staff: str | None = None
    day: int | None = None


@dataclass
class Result:
    status: str
    grid: dict[tuple[str, int], str] = field(default_factory=dict)   # lịch đầy đủ
    objective: float | None = None
    wall_time: float = 0.0
    explanations: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Change:
    """Một ô người dùng sửa tay trên màn hình (ghi vào nhật ký và sheet Thay_doi)."""

    staff: str
    day: int
    before: str | None
    after: str | None
    kind: str           # "Sửa ô" hoặc "Đổi ca A↔B"
    reason: str = ""
