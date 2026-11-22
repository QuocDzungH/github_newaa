"""Màn hình xếp lịch trực: mở file hoặc tạo lịch tháng mới → sửa trực tiếp trên bảng như Excel
(màu đổi ngay theo mã ca) → bấm Xếp lịch → xem kiểm tra → tải file Excel đúng mẫu của khoa.

Chạy:  ./app/run.sh   hoặc   app\\run.bat
(chỉ mở trên máy này ở 127.0.0.1, nền trắng, không gửi thống kê sử dụng)
"""
from __future__ import annotations

import hashlib
import sys
import uuid
from dataclasses import replace
from datetime import date
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app import service as svc  # noqa: E402
from app.grid import payload_of, roster_grid  # noqa: E402
from app.views import render_checks, render_metrics, render_solve_message  # noqa: E402
from roster_core.models import MODEL_INVALID, STATUS_TEXT, InputError  # noqa: E402
from roster_core.period import month_label, month_title  # noqa: E402
from roster_core.validator import summary  # noqa: E402

MAX_MB = 5
SCENARIOS = {
    "binh_thuong": "Bình thường (có người nghỉ phép)",
    "thieu_nguoi": "Thiếu người (cả 4 Lead cùng nghỉ)",
    "lich_tu_xep": "Lịch đã xếp tay, có lỗi",
}

st.set_page_config(page_title="Xếp lịch trực Khoa Sản", page_icon="🗓️", layout="wide")


def open_doc(doc: svc.RosterDoc, message: str | None = None, keep_previous: svc.RosterDoc | None = None) -> None:
    st.session_state["doc"] = doc
    st.session_state["prev_doc"] = keep_previous
    st.session_state["solve_info"] = None
    st.session_state["wall_time"] = None
    st.session_state["open_errors"] = None
    if message:
        st.session_state["flash"] = message


def grid_edits(key: str) -> dict:
    """Phần đã sửa trên bảng ở lần tương tác trước (đọc trước khi vẽ bảng để tính lỗi và xếp lịch)."""
    state = st.session_state.get(key)
    if state is None:
        return {}
    edits = state.get("edits") if hasattr(state, "get") else getattr(state, "edits", None)
    return edits if isinstance(edits, dict) else {}


# ---------- Thanh bên --------------------------------------------------------
with st.sidebar:
    st.header("Thiết lập")
    time_limit = st.slider("Thời gian tối đa cho máy xếp (giây)", 5, 60, 20, step=5,
                           help="Máy tìm ra một lịch đạt mọi quy tắc bắt buộc trước, rồi dùng thời gian còn lại "
                                "để làm lịch đều hơn (giờ, CN, Chủ nhật). Thời gian dài hơn thường cho lịch đều hơn.")
    st.divider()
    st.caption("Chưa có file? Dùng dữ liệu **giả lập** để thử:")
    scenario = st.selectbox("Kịch bản", list(SCENARIOS), format_func=SCENARIOS.get)
    if st.button("📂 Mở kịch bản này", use_container_width=True):
        open_doc(svc.sample_doc(scenario), f"Đã mở dữ liệu giả lập: {SCENARIOS[scenario]}.")
    st.download_button("⬇️ Tải file mẫu giả lập", data=partial(svc.sample_bytes, scenario),
                       file_name=f"vao_{scenario}.xlsx", use_container_width=True, on_click="ignore")
    st.divider()
    st.caption("Chạy trên máy này, không gửi dữ liệu ra ngoài. Chỉ dùng dữ liệu giả lập trong giai đoạn thử nghiệm.")


st.title("🗓️ Xếp lịch trực điều dưỡng – Khoa Sản")
st.caption("Bản thử nghiệm · lịch tạo ra là **bản nháp**, cần Điều dưỡng trưởng xem và duyệt trước khi công bố.")
toolbar = st.container(border=True)        # thanh nút chính, luôn ở trên cùng (điền nội dung bên dưới)


# ---------- 1. Mở file lịch ---------------------------------------------------
has_doc = st.session_state.get("doc") is not None
with st.expander("📂 Mở file lịch của khoa (.xlsx)", expanded=not has_doc):
    upload = st.file_uploader("File lịch của khoa (.xlsx), đúng mẫu đang dùng", type=["xlsx"])
if upload is None:
    st.session_state["upload_sig"] = None
else:
    data = upload.getvalue()
    sig = hashlib.sha256(data).hexdigest()
    if st.session_state.get("upload_sig") != sig:
        st.session_state["upload_sig"] = sig
        if len(data) > MAX_MB * 1024 * 1024:
            st.session_state["open_errors"] = [f"File quá lớn ({len(data) // 1024} KB). Tối đa {MAX_MB} MB."]
        else:
            try:
                open_doc(svc.open_roster(upload.name, data), f"Đã mở file {upload.name}.")
            except InputError as e:
                st.session_state["open_errors"] = e.errors

doc: svc.RosterDoc | None = st.session_state.get("doc")
key = f"grid_{doc.version}" if doc else ""
cur = svc.with_edits(doc, grid_edits(key)) if doc else None
today = date.today()
nxt = svc.next_month_days(cur, today)
problem, violations = svc.check(cur) if cur else (None, [])
prev: svc.RosterDoc | None = st.session_state.get("prev_doc")


# ---------- Thanh nút chính ------------------------------------------------------
with toolbar:
    b_solve, b_down, b_new, b_back = st.columns(4, vertical_alignment="center")
    if b_solve.button("▶️ Xếp lịch giúp tôi", type="primary", use_container_width=True, disabled=cur is None,
                      help="Giữ nguyên ô chữ đen (có sẵn trong file hoặc bạn đã nhập) và ô bạn đã xóa; "
                           "máy xếp các ô còn lại."):
        with st.spinner("Đang xếp lịch…"):
            out = svc.solve_doc(cur, time_limit)
        st.session_state["solve_info"] = {
            "status": out.result.status, "ok": out.doc is not None, "wall_time": out.result.wall_time,
            "explanations": out.result.explanations,
            "verified": summary(out.violations)[:2] if out.doc else None,
        }
        if out.doc is not None:
            st.session_state["doc"] = out.doc
            st.session_state["wall_time"] = out.result.wall_time
        st.rerun()

    b_down.download_button(
        "⬇️ Tải file Excel", type="primary", use_container_width=True, on_click="ignore", disabled=cur is None,
        data=partial(svc.export_doc, cur, violations, st.session_state.get("wall_time") or 0.0) if cur else b"",
        file_name=svc.download_name(cur) if cur else "lich_truc.xlsx",
        help="Đúng mẫu của khoa, gồm cả phần bạn vừa sửa, thêm sheet Kiem_tra và Thong_ke.")

    help_new = (f"Tạo {month_title(nxt).lower()} ({nxt[0]:%d/%m} – {nxt[-1]:%d/%m/%Y}) từ lịch đang mở: giữ danh sách "
                "nhân sự, dòng hành chính lặp lại nhịp tuần, dòng nội trú để trống chờ xếp, mang 2 ngày cuối tháng "
                "sang để giữ quy tắc nghỉ sau ca N."
                if cur else
                f"Chưa mở lịch nào: tạo lịch tháng kế tiếp ({nxt[0]:%d/%m} – {nxt[-1]:%d/%m/%Y}) "
                "với danh sách nhân sự giả lập.")
    if b_new.button(f"➕ Tạo lịch {month_label(nxt)}", type="secondary" if cur else "primary",
                    use_container_width=True, help=help_new):
        try:
            open_doc(svc.new_month(cur, today), f"Đã tạo lịch {month_label(nxt)}.", keep_previous=cur)
        except InputError as e:
            st.session_state["open_errors"] = e.errors
        st.rerun()

    if prev is not None and b_back.button(f"↩ Quay lại lịch {month_label(prev.days)}", use_container_width=True):
        open_doc(replace(prev, version=uuid.uuid4().hex[:12]), f"Đã mở lại lịch {month_label(prev.days)}.")
        st.rerun()
    st.caption(f"Lịch tháng sau: {nxt[0]:%d/%m} – {nxt[-1]:%d/%m/%Y}."
               + (" Tải file Excel của tháng đang mở trước khi tạo tháng sau." if cur else ""))

if st.session_state.get("open_errors"):
    st.error(f"**{STATUS_TEXT[MODEL_INVALID]}** Hãy sửa các ô sau trong file rồi tải lên lại:")
    for err in st.session_state["open_errors"]:
        st.write("•", err)
if (msg := st.session_state.pop("flash", None)):
    st.toast(msg)

if cur is None:
    st.info("Chưa có lịch. Tải file lịch của khoa lên, bấm **Tạo lịch tháng mới**, "
            "hoặc mở dữ liệu giả lập ở thanh bên trái.")
    st.stop()


# ---------- 2. Lịch đang mở: sửa trực tiếp như Excel ------------------------------
days = cur.days
st.subheader(f"{cur.layout.title or month_title(days)} ({days[0]:%d/%m} – {days[-1]:%d/%m/%Y})")
notes = [cur.note] if cur.note else []
if problem.holidays:
    notes.append("Ngày lễ (cột tô tím hồng trong file): " + ", ".join(f"{d:%d/%m}" for d in sorted(problem.holidays)) + ".")
if notes:
    st.caption(" ".join(notes))

render_solve_message(st.session_state.get("solve_info"))
render_metrics(problem, cur.grid, violations, st.session_state.get("wall_time"))
roster_grid(payload_of(doc, problem, violations), key=key)
render_checks(problem, cur.grid, violations)
