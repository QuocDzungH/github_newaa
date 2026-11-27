"""Kiểm tra dữ liệu đầu vào và dựng bài toán chuẩn hóa.

Lỗi dữ liệu được chặn ở đây (trạng thái MODEL_INVALID), trước khi gọi solver,
và báo theo dòng/cột Excel để người dùng sửa được.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .models import INPATIENT, InputError, Problem, Ruleset, Staff


@dataclass
class RawRow:
    row: int                    # số dòng Excel
    code: str                   # mã nhân viên (cột "Họ và tên" đã mã hóa)
    title: str                  # chức danh
    cells: list[str | None]     # mã ca từng ngày, None = ô trống
    block: str = ""             # tên khối ở cột B (ô gộp), ví dụ "Phòng khám/hành chính"


@dataclass
class RawRoster:
    days: list[date]
    day_columns: list[int]      # số cột Excel của từng ngày
    rows: list[RawRow]
    date_row: int | None = None  # dòng Excel ghi ngày (dòng ngay trên là thứ)
    # Hai ngày cuối của lịch tháng trước (sheet "Thang_truoc"), nếu file có
    history: dict[str, list[str | None]] = field(default_factory=dict)
    history_days: list[date] = field(default_factory=list)
    # Ngày lễ: cột ngày được tô tím hồng trong file
    holidays: list[date] = field(default_factory=list)
    # Ô ghi N có tô xanh trong file: người trực CN bị gọi vào làm ca N (cách khoa đánh dấu trên Excel)
    called_in: list[tuple[str, int]] = field(default_factory=list)


def col_letter(col: int) -> str:
    s = ""
    while col:
        col, r = divmod(col - 1, 26)
        s = chr(65 + r) + s
    return s


def build_problem(raw: RawRoster, ruleset: Ruleset,
                  blocked: set[tuple[str, int]] | None = None,
                  called_in: set[tuple[str, int]] | None = None) -> Problem:
    """blocked: ô người dùng đã xóa trên màn hình, khi xếp lại phải để trống.
    called_in: ô người trực CN bị gọi vào làm N (thêm vào các ô đọc được từ file); chỉ giữ ô của
    điều dưỡng nội trú đang ghi N."""
    errors: list[str] = []

    if not raw.days:
        errors.append("Không tìm thấy dòng ngày (dòng 5). Kiểm tra lại file mẫu.")
    for i in range(1, len(raw.days)):
        if (raw.days[i] - raw.days[i - 1]).days != 1:
            errors.append(f"Cột {col_letter(raw.day_columns[i])}: ngày {raw.days[i]:%d/%m} không liền sau ngày trước.")

    seen: dict[str, int] = {}
    staff: list[Staff] = []
    prefilled: dict[tuple[str, int], str] = {}
    valid = ruleset.valid_codes
    group = 0
    pos = 0                                 # vị trí trong tua hiện tại (Lead = 1)

    for r in raw.rows:
        if r.code in seen:
            errors.append(f"Dòng {r.row}: mã nhân viên {r.code} trùng với dòng {seen[r.code]}.")
            continue
        seen[r.code] = r.row
        kind = ruleset.classify(r.code)
        if kind == INPATIENT and ruleset.is_lead(r.code):
            group += 1
            pos = 0
        if kind == INPATIENT and group > 0:
            pos += 1
        staff.append(Staff(
            code=r.code, title=r.title, row=r.row, kind=kind,
            is_lead=ruleset.is_lead(r.code), can_lead=ruleset.can_lead(r.code),
            group=group if kind == INPATIENT and group > 0 else None, block=r.block,
            tier=pos if kind == INPATIENT and group > 0 else None,
        ))
        if len(r.cells) != len(raw.days):
            errors.append(f"Dòng {r.row}: có {len(r.cells)} ô ngày, cần {len(raw.days)}.")
            continue
        for d, v in enumerate(r.cells):
            if v is None:
                continue
            if v not in valid:
                errors.append(
                    f"Ô {col_letter(raw.day_columns[d])}{r.row} ({r.code}, ngày {raw.days[d]:%d/%m}): "
                    f"mã '{v}' không có trong danh sách mã ca ({', '.join(sorted(valid))})."
                )
                continue
            prefilled[(r.code, d)] = v

    inpatient = [s for s in staff if s.kind == INPATIENT]
    if not inpatient:
        errors.append("Không tìm thấy điều dưỡng nội trú (LeadDD..., NV...).")
    if inpatient and not any(s.can_lead for s in inpatient):
        errors.append("Không có ai đủ điều kiện đứng đầu tua (Lead hoặc người thay Lead).")

    history: dict[str, list[str | None]] = {}
    for code, values in raw.history.items():
        if code not in seen:
            continue                        # người không còn trong lịch tháng này
        for v in values:
            if v is not None and v not in valid:
                errors.append(f"Sheet Thang_truoc: {code} có mã '{v}' không có trong danh sách mã ca.")
        history[code] = list(values)

    if errors:
        raise InputError(errors)
    inpatient_codes = {s.code for s in inpatient}
    calls = {(c, d) for c, d in set(raw.called_in) | set(called_in or ())
             if c in inpatient_codes and prefilled.get((c, d)) == "N"}
    return Problem(days=raw.days, staff=staff, prefilled=prefilled, ruleset=ruleset,
                   day_columns=raw.day_columns, date_row=raw.date_row, history=history,
                   blocked={k for k in (blocked or set()) if k not in prefilled},
                   holidays=set(raw.holidays) & set(raw.days), called_in=calls)
