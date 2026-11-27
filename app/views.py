"""Phần hiển thị kết quả kiểm tra và thống kê (tách riêng để test được bằng streamlit.testing)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from roster_core.fairness import spread, staff_stats
from roster_core.models import INFEASIBLE, STATUS_TEXT, Problem, Violation
from roster_core.validator import CANH_BAO, LOI, RULES, active_rules, summary


def render_solve_message(info: dict | None) -> None:
    """Thông báo của lần bấm Xếp lịch gần nhất."""
    if not info:
        return
    status = info["status"]
    if status == INFEASIBLE or not info.get("ok"):
        st.error(f"**Không xếp được lịch.** {STATUS_TEXT.get(status, '')} Hệ thống không tự nới quy tắc; "
                 "lịch trên bảng giữ nguyên như trước khi bấm.")
        for m in info.get("explanations", []):
            st.write("•", m)
        return
    ok, total = info["verified"]
    text = (f"**Đã xếp xong** trong {info['wall_time']:.1f} giây. {STATUS_TEXT.get(status, '')} "
            f"Kiểm tra độc lập ngay sau khi xếp: đạt {ok}/{total} quy tắc bắt buộc.")
    (st.success if ok == total else st.warning)(text)


def render_metrics(problem: Problem, grid: dict, violations: list[Violation], wall_time: float | None) -> None:
    ok, total, warns = summary(violations, problem.ruleset.data)
    stats = staff_stats(problem, grid)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Quy tắc bắt buộc đạt", f"{ok}/{total}", help="Kiểm tra lại mỗi khi bạn sửa bảng.")
    c2.metric("Cảnh báo", warns)
    if stats:
        hours = [s.hours for s in stats]
        lo, hi = problem.hours_range()
        c3.metric("Tổng giờ nội trú", f"{min(hours)}–{max(hours)}h", f"cho phép {lo}–{hi}h", delta_color="off")
    c4.metric("Máy xếp lần gần nhất", f"{wall_time:.1f} giây" if wall_time is not None else "chưa xếp")


ASSUMED = {"V9", "V11", "W1", "W2"}     # quy tắc khoa chưa xác nhận: hiện nhãn "giả định"


def render_checks(problem: Problem, grid: dict, violations: list[Violation], log: list[dict] | None = None) -> None:
    names = ["✅ Kiểm tra quy tắc", "📊 Thống kê"] + ([f"📝 Nhật ký sửa ({len(log)})"] if log is not None else [])
    tabs = st.tabs(names)
    tab_kt, tab_tk = tabs[0], tabs[1]
    if log is not None:
        with tabs[2]:
            if not log:
                st.info("Chưa có lần sửa nào được lưu.")
            else:
                st.dataframe(pd.DataFrame([{"Lúc": r["at"], "Người sửa": r["by"], "Mã NV": r["staff"],
                                            "Ngày": f"{r['day'][8:]}/{r['day'][5:7]}", "Trước": r["before"] or "nghỉ",
                                            "Sau": r["after"] or "nghỉ", "Lý do": r["reason"] or ""} for r in log[:300]]),
                             hide_index=True, width="stretch")
    with tab_kt:
        failed: dict[str, list[Violation]] = {}
        for v in violations:
            failed.setdefault(v.rule, []).append(v)
        on = active_rules(problem.ruleset.data)
        table = []
        for k, text in RULES.items():
            n = len(failed.get(k, []))
            kind = "Bắt buộc" if k.startswith("V") else "Nên có"
            if k.startswith("V") and k not in on:
                state = "➖ Không áp dụng (khoa tắt)"
            else:
                state = "✅ Đạt" if n == 0 else (f"❌ Vi phạm ({n})" if k.startswith("V") else f"⚠️ Cảnh báo ({n})")
            table.append({"Mã": k, "Quy tắc": text, "Loại": kind, "Kết quả": state,
                          "Ghi chú": "giả định (khoa chưa xác nhận)" if k in ASSUMED else ""})
        st.dataframe(pd.DataFrame(table), hide_index=True, width="stretch")
        errs = [v for v in violations if v.severity == LOI]
        if errs:
            st.write("**Lỗi cần sửa** (ô lỗi có góc đỏ trên bảng)")
            for v in errs:
                st.write("❌", v.message)
        w = [v for v in violations if v.severity == CANH_BAO]
        if w:
            with st.expander(f"Xem {len(w)} cảnh báo"):
                for v in w:
                    st.write("⚠️", v.message)

    with tab_tk:
        stats = staff_stats(problem, grid)
        if not stats:
            st.info("Chưa có điều dưỡng nội trú trong lịch.")
            return
        sdf = pd.DataFrame([{
            "Mã NV": s.code, "Tua": s.group, "Cọc": s.tier, "Ca D": s.D, "Ca N": s.N, "AD": s.AD, "CN": s.CN,
            "CN bị gọi vào": s.cn_called, "Nghỉ": s.leave, "Chủ nhật đi làm": s.sundays_worked, "Tổng giờ": s.hours,
            "Chênh so với định mức": s.hours - s.quota} for s in stats])
        st.dataframe(sdf, hide_index=True, width="stretch")
        st.bar_chart(sdf.set_index("Mã NV")[["Tổng giờ"]])
        a, b, c = st.columns(3)
        a.metric("Chênh ca N (cao nhất − thấp nhất)", spread([s.N for s in stats]))
        b.metric("Chênh số ca CN (call N)", spread([s.CN for s in stats]))
        c.metric("Chênh Chủ nhật đi làm", spread([s.sundays_worked for s in stats]))
