"""Kiểm tra ĐỘC LẬP một lịch trực đã xếp xong.

Quy định: file này chỉ được import roster_core.models. Không import
constraints.py, objective.py hay ortools. Kiểm tra bằng vòng lặp đơn giản để
bắt được cả lỗi của solver lẫn lỗi khi người dùng sửa tay.

Dùng được cho 2 trường hợp:
- kiểm tra lịch do solver tạo ra (so với file đầu vào), và
- kiểm tra một lịch người dùng tự xếp tay (check_only).
"""
from __future__ import annotations

import re
from itertools import combinations, permutations

from .models import FIXED, INPATIENT, RESERVE, Problem, Staff, Violation

LOI = "LOI"
CANH_BAO = "CANH_BAO"

RULES = {
    "V1": "Mỗi ngày đủ số người tua D và tua N",
    "V2": "Mỗi tua D và tua N có người đứng đầu (Lead hoặc người thay Lead)",
    "V3": "Sau ca N, hôm sau nghỉ ban ngày (không D, AD; được N hoặc CN)",
    "V4": "Giữ nguyên ngày nghỉ đã đăng ký",
    "V5": "Giữ nguyên các ô đã điền sẵn và các dòng cố định",
    "V6": "Mỗi ngày đúng số người CN, người CN không đi làm ca khác",
    "V7": "Chủ nhật, ngày lễ có tối thiểu 1 điều dưỡng nội trú làm AD",
    "V8": "Chỉ dùng mã ca hợp lệ; người dự phòng chỉ vào tua D/N",
    "V9": "Người hành chính nghỉ thì khối nội trú có người làm AD bù",
    "V10": "Thay người trong tua D/N đúng cọc (cùng cọc hoặc lệch 1 cọc)",
    "V11": "Mỗi điều dưỡng nội trú đạt giờ tối thiểu của kỳ (khi khoa bật bắt buộc)",
    "V12": "Mỗi người nội trú đạt giờ tối thiểu mỗi tuần trọn T2–CN (khi khoa bật bắt buộc)",
    "W1": "Tổng giờ nằm trong khoảng cho phép",
    "W2": "Số người có mặt làm AD mỗi ngày nằm trong khoảng mong muốn",
    "W5": "Có gọi người dự phòng",
    "W6": "Giờ mỗi tuần nằm trong khoảng khoa đặt",
}


def active_rules(rs: dict) -> set[str]:
    """Các quy tắc bắt buộc đang áp dụng theo bộ quy tắc. Quy tắc khoa tắt không tính khi đếm "đạt x/y"."""
    hr = rs["hard_rules"]
    on = {"V1", "V4", "V5", "V6", "V8"}
    if int(rs["coverage"].get("lead_per_shift", 0) or 0):
        on.add("V2")
    if hr.get("rest_after_N", True):
        on.add("V3")
    if int(hr.get("inpatient_AD_on_sunday_holiday", 0) or 0):
        on.add("V7")
    if hr.get("hc_leave_cover"):
        on.add("V9")
    if hr.get("tier_substitution") and "tiers" in rs:
        on.add("V10")
    if hr.get("min_hours_hard"):
        on.add("V11")
    if hr.get("min_week_hours_hard") and int(rs["hours_target"].get("min_hours_per_week") or 0):
        on.add("V12")
    return on


def _day(problem: Problem, d: int) -> str:
    wd = ["T.2", "T.3", "T.4", "T.5", "T.6", "T.7", "CN"][problem.days[d].weekday()]
    return f"{problem.days[d]:%d/%m} ({wd})"


def validate(problem: Problem, grid: dict[tuple[str, int], str], check_only: bool = False) -> list[Violation]:
    rs = problem.ruleset.data
    cov = rs["coverage"]
    leave = set(rs["leave_codes"])
    valid = set(rs["shift_hours"]) | leave
    lead_subs = set(rs["staff_groups"]["lead_substitutes"])
    lead_re = rs["staff_groups"]["lead_regex"]
    out: list[Violation] = []
    n = problem.n_days

    def add(rule, sev, msg, staff=None, day=None):
        out.append(Violation(rule, sev, f"{RULES[rule]}: {msg}", staff, day))

    def g(s, d):
        return grid.get((s, d))

    def before(s, k):
        """Mã ca k ngày trước ngày đầu kỳ, lấy từ lịch tháng trước (k=1: ngày cuối tháng trước)."""
        h = problem.history.get(s) or []
        return h[-k] if 0 < k <= len(h) else None

    listed = set(rs["hours_target"]["holidays"])

    def off_day(d) -> bool:
        """Chủ nhật hoặc ngày lễ (ngày lễ: cột tô tím hồng trong file, hoặc danh sách trong ruleset)."""
        day = problem.days[d]
        return day.weekday() == 6 or day in problem.holidays or day.isoformat() in listed

    pool = [s for s in problem.staff if s.kind in (INPATIENT, RESERVE)]
    inpatient = [s for s in problem.staff if s.kind == INPATIENT]

    # V8: mã hợp lệ
    for (s, d), v in grid.items():
        if v not in valid:
            add("V8", LOI, f"{s} ngày {_day(problem, d)} có mã '{v}' không hợp lệ.", s, d)
    for s in pool:
        if s.kind == RESERVE:
            for d in range(n):
                if g(s.code, d) not in (None, "D", "N") and g(s.code, d) not in leave:
                    add("V8", LOI, f"{s.code} (dự phòng) ngày {_day(problem, d)} nhận '{g(s.code, d)}'.", s.code, d)

    tiers_on = bool(rs["hard_rules"].get("tier_substitution")) and "tiers" in rs
    reserve_seats = {int(k) for k in (rs.get("tiers") or {}).get("reserve_slots", [3, 4])}
    called = problem.called_in                    # người CN bị gọi vào làm N: không thuộc tua N
    for d in range(n):
        # V1, V2, V10
        for shift in ("D", "N"):
            people = [s for s in pool if g(s.code, d) == shift and not (shift == "N" and (s.code, d) in called)]
            need = problem.need(shift, d)
            if len(people) != need:
                ev = " (ngày sự kiện)" if need != problem.seats(shift) else ""
                add("V1", LOI, f"ngày {_day(problem, d)}{ev} tua {shift} có {len(people)} người, cần {need}.", day=d)
            heads = [s for s in people if re.match(lead_re, s.code) or s.code in lead_subs]
            if len(heads) < int(cov["lead_per_shift"]):
                add("V2", LOI, f"ngày {_day(problem, d)} tua {shift} không có Lead.", day=d)
            n_seats = problem.seats(shift)
            if tiers_on and len(people) <= max(n_seats, need) and not _tiers_fit(people, n_seats, lead_re, lead_subs,
                                                                                  reserve_seats):
                who = ", ".join(f"{s.code} ({'dự phòng' if s.kind == RESERVE else f'cọc {s.tier}'})" for s in people)
                missing = sorted(set(range(1, n_seats + 1)) - {s.tier for s in people})
                add("V10", LOI, f"ngày {_day(problem, d)} tua {shift} gồm {who}: "
                                f"thiếu cọc {', '.join(map(str, missing)) or '-'} mà người thay lệch quá 1 cọc "
                                f"(chỗ cọc 1 chỉ Lead hoặc người thay Lead; dự phòng chỉ thay cọc "
                                f"{', '.join(map(str, sorted(reserve_seats)))}).", day=d)
        # V6: người CN của ngày, kể cả người CN bị gọi vào làm N
        cn = [s for s in inpatient if g(s.code, d) == "CN" or (s.code, d) in called]
        if len(cn) != int(cov["CN_per_day"]):
            add("V6", LOI, f"ngày {_day(problem, d)} có {len(cn)} người CN, cần {cov['CN_per_day']}.", day=d)

    for s in pool if rs["hard_rules"].get("rest_after_N", True) else []:
        # V3 ở ranh giới tháng: trực N ngày cuối tháng trước (ngày 25) thì ngày đầu kỳ (26) không làm D, AD
        if n and before(s.code, 1) == "N" and g(s.code, 0) in ("D", "AD"):
            add("V3", LOI, f"{s.code} trực N ngày cuối tháng trước rồi làm '{g(s.code, 0)}' ngày "
                           f"{_day(problem, 0)}.", s.code, 0)
        for d in range(n):
            v = g(s.code, d)
            # V3
            if v == "N" and d + 1 < n and g(s.code, d + 1) in ("D", "AD"):
                add("V3", LOI, f"{s.code} trực N ngày {_day(problem, d)} rồi làm '{g(s.code, d + 1)}' hôm sau.", s.code, d + 1)

    # V7: Chủ nhật, ngày lễ có tối thiểu k người nội trú làm AD
    k_ad = int(rs["hard_rules"].get("inpatient_AD_on_sunday_holiday", 0) or 0)
    if k_ad:
        for d in range(n):
            if not off_day(d):
                continue
            ad = [s.code for s in inpatient if g(s.code, d) == "AD"]
            if len(ad) < k_ad:
                hol = "" if problem.days[d].weekday() == 6 else " (ngày lễ)"
                add("V7", LOI, f"ngày {_day(problem, d)}{hol} có {len(ad)} điều dưỡng nội trú làm AD, "
                               f"cần tối thiểu {k_ad}.", day=d)

    # V9: người hành chính nghỉ ngày làm việc nào thì khối nội trú có đủ người làm AD bù ngày đó
    if rs["hard_rules"].get("hc_leave_cover"):
        hc_re = rs["staff_groups"].get("hc_regex", r"^HCT?\d+$")
        hc = [s.code for s in problem.staff if s.kind == FIXED and re.match(hc_re, s.code)]
        for d in range(n):
            if off_day(d):
                continue
            off = [c for c in hc if g(c, d) in leave]
            if not off:
                continue
            cover = [s.code for s in inpatient if g(s.code, d) == "AD"]
            if len(cover) < len(off):
                add("V9", LOI, f"ngày {_day(problem, d)} có {len(off)} người hành chính nghỉ ({', '.join(off)}) "
                               f"nhưng khối nội trú chỉ có {len(cover)} người làm AD bù.", day=d)

    if not check_only:
        # V4, V5: so với file đầu vào
        for (s, d), v in problem.prefilled.items():
            if g(s, d) != v:
                rule = "V4" if v in leave else "V5"
                add(rule, LOI, f"ô {s} ngày {_day(problem, d)} đầu vào là '{v}', kết quả là '{g(s, d)}'.", s, d)
        for s, d in sorted(problem.blocked, key=lambda k: (k[1], k[0])):
            if g(s, d) is not None:
                add("V5", LOI, f"ô {s} ngày {_day(problem, d)} bạn đã để trống, kết quả là '{g(s, d)}'.", s, d)
        for s in problem.staff:
            if s.kind == FIXED:
                for d in range(n):
                    if (s.code, d) not in problem.prefilled and g(s.code, d) is not None:
                        add("V5", LOI, f"dòng cố định {s.code} bị thêm '{g(s.code, d)}' ngày {_day(problem, d)}.", s.code, d)

    # V11 (khi khoa bật giờ tối thiểu bắt buộc) và cảnh báo W1 (quy tắc 'nên có')
    ht = rs["hours_target"]
    working = sum(1 for d in range(n) if not off_day(d))
    quota = working * int(ht["hours_per_working_day"])
    lo, hi = int(ht.get("min_hours", quota)), int(ht.get("max_hours", quota))
    hard_min = bool(rs["hard_rules"].get("min_hours_hard"))
    for s in inpatient:
        hours = sum(_hours(rs, g(s.code, d)) for d in range(n))
        if hard_min and hours < lo:
            add("V11", LOI, f"{s.code} có {hours}h, cần tối thiểu {lo}h.", s.code)
        elif not lo <= hours <= hi:
            add("W1", CANH_BAO, f"{s.code} có {hours}h, cho phép {lo}–{hi}h.", s.code)

    wlo = int(ht.get("min_hours_per_week") or 0)
    whi = int(ht.get("max_hours_per_week") or 0)
    hard_week = bool(rs["hard_rules"].get("min_week_hours_hard")) and wlo > 0
    if wlo or whi:
        d0 = next((d for d in range(n) if problem.days[d].weekday() == 0), n)
        weeks = [range(d, d + 7) for d in range(d0, n - 6, 7)]
        for s in inpatient:
            for wk in weeks:
                h = sum(_hours(rs, g(s.code, d)) for d in wk)
                if hard_week and h < wlo:
                    add("V12", LOI, f"{s.code} tuần {_day(problem, wk[0])} – {_day(problem, wk[-1])} có {h}h, "
                                    f"cần tối thiểu {wlo}h.", s.code, wk[0])
                elif h < wlo or (whi and h > whi):
                    add("W6", CANH_BAO, f"{s.code} tuần {_day(problem, wk[0])} – {_day(problem, wk[-1])} có {h}h, "
                                        f"khoa đặt {wlo}–{whi or '∞'}h.", s.code, wk[0])

    t = rs["ad_target"]
    codes = set(t["count_codes"])
    for d in range(n):
        if off_day(d):
            continue                                  # Chủ nhật, ngày lễ: đã có V7
        wd = problem.days[d].weekday()
        lo, hi = (t["saturday_min"], t["saturday_max"]) if wd == 5 else (t["weekday_min"], t["weekday_max"])
        cnt = sum(1 for s in problem.staff if g(s.code, d) in codes)
        if not lo <= cnt <= hi:
            add("W2", CANH_BAO, f"ngày {_day(problem, d)} có {cnt} người làm AD, mong muốn {lo}–{hi}.", day=d)

    for s in pool:
        if s.kind == RESERVE:
            used = [d for d in range(n) if g(s.code, d) in ("D", "N")]
            if used:
                add("W5", CANH_BAO, f"{s.code} được gọi {len(used)} ca.", s.code)
    return out


def _tiers_fit(people: list[Staff], n_seats: int, lead_re: str, lead_subs: set[str],
               reserve_seats: set[int]) -> bool:
    """Có cách cho người trong tua ngồi các chỗ cọc (1..n_seats) hợp lệ không.

    - Chỗ cọc 1: Lead hoặc người thay Lead. Chỗ khác: cùng cọc hoặc lệch 1 cọc. Dự phòng: reserve_seats.
    - Không thay dây chuyền: có người cọc k trong tua thì chỗ cọc k phải do người cọc k ngồi
      (trừ người thay Lead đang ngồi chỗ cọc 1).
    - Tua đông hơn số chỗ (ngày sự kiện): n_seats người ngồi các chỗ cọc, người còn lại là người bổ sung,
      không ngồi chỗ nào nhưng vẫn theo quy tắc không thay dây chuyền.
    """
    def can(s: Staff, k: int) -> bool:
        if s.kind == RESERVE:
            return k in reserve_seats
        if k == 1:
            return s.tier == 1 or bool(re.match(lead_re, s.code)) or s.code in lead_subs
        return s.tier is None or abs(s.tier - k) <= 1

    n_sit = min(len(people), n_seats)
    for picked in combinations(range(len(people)), n_sit):
        sitting = [people[i] for i in picked]
        extra = [people[i] for i in range(len(people)) if i not in picked]
        for seats in permutations(range(1, n_seats + 1), n_sit):
            if not all(can(s, k) for s, k in zip(sitting, seats)):
                continue
            holder = {k: s for s, k in zip(sitting, seats)}
            chain = False
            for s, k in [*zip(sitting, seats), *((e, None) for e in extra)]:
                t = s.tier
                if s.kind == RESERVE or t is None or t > n_seats or (k == 1 and t != 1):
                    continue
                if holder.get(t) is None or holder[t].tier != t:
                    chain = True
                    break
            if not chain:
                return True
    return False


def _hours(rs: dict, code: str | None) -> int:
    if code is None:
        return 0
    if code in rs["shift_hours"]:
        return int(rs["shift_hours"][code])
    return int(rs["leave_hours"].get(code, 0))


def summary(violations: list[Violation], rs: dict | None = None) -> tuple[int, int, int]:
    """(số quy tắc bắt buộc đạt, tổng số quy tắc bắt buộc, số cảnh báo).
    rs: dữ liệu bộ quy tắc; có thì chỉ đếm các quy tắc bắt buộc khoa đang bật (active_rules)."""
    hard = active_rules(rs) if rs is not None else {k for k in RULES if k.startswith("V")}
    failed = {v.rule for v in violations if v.severity == LOI} & hard
    warns = sum(1 for v in violations if v.severity == CANH_BAO)
    return len(hard) - len(failed), len(hard), warns
