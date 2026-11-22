"""Giải thích bằng tiếng Việt khi không xếp được lịch.

1. precheck: đếm nhanh, bắt các trường hợp thiếu người rõ ràng trước khi giải.
2. diagnose: giải lại với 'cho phép thiếu người' (có phạt rất nặng) để chỉ ra
   ngày nào, tua nào thiếu bao nhiêu. Không tự nới quy tắc cho lịch thật:
   kết quả chẩn đoán chỉ để giải thích, không được xuất ra làm lịch.
"""
from __future__ import annotations

from ortools.sat.python import cp_model

from .models import INPATIENT, RESERVE, Problem


def _fmt(problem: Problem, d: int) -> str:
    wd = ["T.2", "T.3", "T.4", "T.5", "T.6", "T.7", "CN"][problem.days[d].weekday()]
    return f"ngày {problem.days[d]:%d/%m} ({wd})"


def precheck(problem: Problem) -> list[str]:
    cov = problem.ruleset["coverage"]
    leave = problem.ruleset.leave_codes
    need = int(cov["D_per_day"]) + int(cov["N_per_day"])
    pool = [s for s in problem.staff if s.kind in (INPATIENT, RESERVE)]
    msgs: list[str] = []
    if problem.n_days:
        for s in pool:
            pre = problem.prefilled.get((s.code, 0))
            if problem.before(s.code, 1) == "N" and pre in ("D", "AD"):
                msgs.append(f"{s.code} trực N ngày cuối tháng trước, nhưng ô {_fmt(problem, 0)} đã điền '{pre}'. "
                            f"Sau ca N hôm sau phải nghỉ ban ngày (không D, AD): sửa ô này.")
    # Các ô đã điền sẵn (có trong file hoặc người dùng nhập) mâu thuẫn với nhau
    for s in pool:
        for d in range(problem.n_days - 1):
            nxt = problem.prefilled.get((s.code, d + 1))
            if problem.prefilled.get((s.code, d)) == "N" and nxt in ("D", "AD"):
                msgs.append(f"{s.code} đã điền N {_fmt(problem, d)} và '{nxt}' {_fmt(problem, d + 1)}. "
                            f"Sau ca N hôm sau phải nghỉ ban ngày (không D, AD): sửa một trong hai ô.")
    if problem.ruleset["hard_rules"].get("tier_substitution") and "tiers" in problem.ruleset.data:
        from .validator import _tiers_fit          # cùng một định nghĩa "đúng cọc" với phần kiểm tra
        g = problem.ruleset["staff_groups"]
        seats = {int(k) for k in problem.ruleset["tiers"].get("reserve_slots", [3, 4])}
        for d in range(problem.n_days):
            for shift, key in (("D", "D_per_day"), ("N", "N_per_day")):
                team = [s for s in pool if problem.prefilled.get((s.code, d)) == shift]
                if team and len(team) <= int(cov[key]) and not _tiers_fit(
                        team, int(cov[key]), g["lead_regex"], set(g["lead_substitutes"]), seats):
                    who = ", ".join(f"{s.code} ({'dự phòng' if s.tier is None else f'cọc {s.tier}'})" for s in team)
                    msgs.append(f"{_fmt(problem, d)}: tua {shift} đã điền sẵn {who}, không xếp được theo cọc "
                                f"(người thay chỉ được cùng cọc hoặc lệch 1 cọc). Sửa các ô này.")
    for d in range(problem.n_days):
        free = [s for s in pool if problem.prefilled.get((s.code, d)) not in leave
                and (s.code, d) not in problem.blocked]          # người vừa trực N vẫn nhận được tua N
        if len(free) < need:
            off = [s.code for s in pool if problem.prefilled.get((s.code, d)) in leave]
            msgs.append(f"{_fmt(problem, d)}: chỉ còn {len(free)} người đi làm được, cần {need} "
                        f"(tua D {cov['D_per_day']} + tua N {cov['N_per_day']}). Đang nghỉ: {', '.join(off)}.")
        free_leads = [s for s in free if s.can_lead]
        if len(free_leads) < 2:
            off_l = [s.code for s in pool if s.can_lead and problem.prefilled.get((s.code, d)) in leave]
            msgs.append(f"{_fmt(problem, d)}: chỉ còn {len(free_leads)} người đứng đầu tua được "
                        f"(Lead hoặc người thay Lead), cần 2 (1 cho tua D, 1 cho tua N). "
                        f"Đang nghỉ: {', '.join(off_l) or 'không có'}.")
    return msgs


_LABELS = {"D": "tua D", "N": "tua N", "lead_D": "người đứng đầu tua D",
           "lead_N": "người đứng đầu tua N", "CN": "người CN",
           "ad_cover": "người nội trú làm AD bù cho người hành chính nghỉ",
           "sun_ad": "điều dưỡng nội trú làm AD (Chủ nhật, ngày lễ cần tối thiểu 1 người)"}


def _label(kind: str) -> str:
    if kind.startswith("seat"):                       # chỗ cọc k của tua D/N, ví dụ "seat3_D"
        k, shift = kind[4:].split("_", 1)
        if k == "1":
            return f"người đứng đầu tua {shift} (Lead hoặc người thay Lead)"
        return f"người cọc {k} cho tua {shift} (người cùng cọc hoặc cọc liền kề)"
    return _LABELS.get(kind, kind)


def diagnose(problem: Problem, time_limit: float = 20) -> list[str]:
    from .constraints import build_model   # chỉ phía solver dùng constraints

    bundle = build_model(problem, with_slack=True)
    bundle.model.Minimize(sum(bundle.slack.values()))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit)
    solver.parameters.num_search_workers = 8
    code = solver.Solve(bundle.model)
    if code not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return ["Không xếp được lịch, và chưa xác định được nguyên nhân cụ thể. "
                "Kiểm tra các ô đã điền sẵn có mâu thuẫn với nhau không (ví dụ ca N rồi hôm sau D, "
                "hoặc trong một tua có người lệch 2 cọc so với chỗ cần thay)."]
    msgs = []
    for (kind, d), var in sorted(bundle.slack.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        v = solver.Value(var)
        if v > 0:
            msgs.append(f"{_fmt(problem, d)}: thiếu {v} {_label(kind)}.")
    if not msgs:
        msgs.append("Không thiếu người, nhưng các ô đã điền sẵn mâu thuẫn với quy tắc nghỉ sau ca N.")
    msgs.append("Gợi ý: duyệt lại đơn nghỉ của ngày đó, gọi người dự phòng (OUT4-5), "
                "hoặc bỏ bớt ô đã ghim. Hệ thống không tự nới quy tắc.")
    return msgs
