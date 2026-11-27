"""Các trang của người xếp lịch (vai trò XEP_LICH): kỳ lịch, xếp / sửa, điều chỉnh sau chốt,
yêu cầu nghỉ chờ duyệt, giờ thừa và nghỉ bù, nhân sự, nhập / xuất Excel, điều kiện xếp lịch."""
from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from functools import partial

import pandas as pd
import streamlit as st

from app import domain as dm
from app import service as svc
from app import ui
from app.grid import payload_of, roster_grid
from app.views import render_checks, render_metrics, render_solve_message
from roster_core import preferences as pf
from roster_core.models import INPATIENT


def _user() -> str:
    return st.session_state["user"]


def _dept() -> str:
    return st.session_state["dept"]


def _no_periods() -> bool:
    if not dm.periods(_dept()):
        st.info(f"{dm.dept(_dept())['label']} chưa có kỳ lịch nào. Tạo kỳ ở trang “Các kỳ lịch”.")
        return True
    return False


def render_prefs(p: dm.Period, doc: svc.RosterDoc) -> None:
    """Nguyện vọng ca nhân viên đã gửi cho kỳ này và lịch đang hiện đáp ứng được bao nhiêu."""
    rows = dm.pref_status(p, doc)
    if not rows:
        st.caption("Chưa có nhân viên nào gửi nguyện vọng ca cho kỳ này.")
        return
    ok = sum(r["met"] for r in rows)
    with st.expander(f"💬 Nguyện vọng ca của nhân viên: đáp ứng {ok}/{len(rows)}"
                     + (f" · {len(rows) - ok} chưa đáp ứng" if ok < len(rows) else ""), expanded=ok < len(rows)):
        st.caption("Máy cố đáp ứng khi bấm “Xếp lịch giúp tôi”, nhưng luôn giữ quy tắc bắt buộc trước. "
                   "Ô bạn đã nhập tay (chữ đen) được giữ nguyên, nên có thể làm nguyện vọng không được đáp ứng.")
        st.dataframe(pd.DataFrame([{
            "Mã NV": r["staff"], "Ngày": ui.date_label(r["day_d"]), "Nguyện vọng": pf.KINDS.get(r["kind"], r["kind"]),
            "Ca trên lịch": r["code"] or "nghỉ", "Đáp ứng": "✅" if r["met"] else "❌", "Ghi chú": r["note"] or ""}
            for r in sorted(rows, key=lambda r: (r["met"], r["day"]))]), hide_index=True, width="stretch")


# ============================== 1. Các kỳ lịch ==============================

def page_periods() -> None:
    st.title("Các kỳ lịch")
    st.caption("Chọn một kỳ để xếp, sửa hoặc xem. Kỳ đã chốt sửa giữa tháng ở trang “Điều chỉnh sau chốt”.")
    ps = dm.periods(_dept())
    if ps:
        head = st.columns([2.4, 1, 1.2, 1.2, 2, 1.6, 1.6], vertical_alignment="center")
        for c, t in zip(head, ["Kỳ", "Trạng thái", "Kỳ trước", "Kỳ sau", "Người chốt", "Lúc chốt", ""]):
            c.caption(t)
        for p in ps:
            prev = next((x for x in ps if (p.start - x.end).days == 1), None)
            nxt = next((x for x in ps if (x.start - p.end).days == 1), None)
            c = st.columns([2.4, 1, 1.2, 1.2, 2, 1.6, 1.6], vertical_alignment="center")
            c[0].markdown(f"**{p.label}**  \n{p.range}")
            c[1].html(ui.status_pill(p))
            c[2].write(prev.label if prev else "–")
            c[3].write(nxt.label if nxt else "–")
            c[4].write(p.locked_by or "–")
            c[5].write(p.locked_at or "–")
            if c[6].button("Mở để xếp/sửa", key=f"open_{p.id}", type="primary" if not p.locked else "secondary"):
                st.session_state["pid"] = p.id
                st.switch_page(ui.PAGES["xep"])
    else:
        st.info("Chưa có kỳ nào. Tạo kỳ đầu tiên ở dưới.")

    with st.container(border=True):
        st.subheader("Tạo kỳ mới")
        nd = dm.next_period_days(_dept())
        opts = {"next": f"Kỳ kế tiếp ({nd[0]:%d/%m/%Y} – {nd[-1]:%d/%m/%Y}), nối tiếp danh sách nhân sự của kỳ gần nhất",
                "file": "Từ file Excel đúng mẫu của khoa (.xlsx, tối đa 5 MB)",
                "syn": "Nhân sự giả lập ({0}1–4, {1}1–12, HC1–7, OUT1–5), chọn ngày bắt đầu và kết thúc".format(
                    *dm.staff_names(_dept()))}
        mode = st.radio("Cách tạo", list(opts), format_func=opts.get, key="ky_mode")
        up = s = e = None
        if mode == "file":
            up = st.file_uploader("File lịch (.xlsx)", type=["xlsx"], key="ky_file")
        if mode == "syn":
            a, b = st.columns(2)
            s = a.date_input("Ngày bắt đầu", nd[0], format="DD/MM/YYYY", key="ky_s")
            e = b.date_input("Ngày kết thúc", nd[-1], format="DD/MM/YYYY", key="ky_e")
        if st.button("Tạo kỳ mới", type="primary"):
            if mode == "next":
                pid = ui.guard(dm.create_next_period, _user(), _dept())
            elif mode == "file":
                if up is None:
                    st.error("⛔ Chưa chọn file. Bấm “Browse files” để chọn file .xlsx.")
                    pid = None
                else:
                    pid = ui.guard(dm.create_period_from_file, _user(), _dept(), up.name, up.getvalue())
            else:
                pid = ui.guard(dm.create_synthetic_period, _user(), _dept(), s, e)
            if pid:
                p = dm.period(pid)
                ui.flash("ok", f"Đã tạo {p.label} ({p.range}). Bấm “Xếp lịch giúp tôi” để máy xếp khối nội trú.")
                st.session_state["pid"] = pid
                st.switch_page(ui.PAGES["xep"])
        st.caption("Kỳ mới ở trạng thái Nháp. Nhân viên chưa thấy cho đến khi chốt.")


# ============================== 2. Xếp / sửa lịch ==============================

def _merge(a: dict, b: dict) -> dict:
    return {"cells": {**(a.get("cells") or {}), **(b.get("cells") or {})},
            "fills": {**(a.get("fills") or {}), **(b.get("fills") or {})}}


def _edits_from(saved: svc.RosterDoc, new: svc.RosterDoc) -> dict:
    """Biểu diễn lịch `new` thành phần sửa so với `saved` (dạng bảng gửi về)."""
    idx = {r.code: i for i, r in enumerate(saved.raw.rows)}
    cells = {}
    for (s, d) in set(saved.grid) | set(new.grid) | saved.pinned | new.pinned | saved.blocked | new.blocked:
        if s not in idx:
            continue
        v_old, v_new = saved.grid.get((s, d)), new.grid.get((s, d))
        pin_old = (s, d) in saved.pinned or (s, d) in saved.blocked
        pin_new = (s, d) in new.pinned or (s, d) in new.blocked
        if v_old != v_new or pin_old != pin_new:
            cells[f"{idx[s]}|{d}"] = [v_new or "", 1 if pin_new else 0]
    return {"cells": cells, "fills": {}}


def _grid_edits(key: str) -> dict:
    state = st.session_state.get(key)
    if state is None:
        return {}
    edits = state.get("edits") if hasattr(state, "get") else getattr(state, "edits", None)
    return edits if isinstance(edits, dict) else {}


def _has_edits(edits: dict | None) -> bool:
    return bool((edits or {}).get("cells") or (edits or {}).get("fills"))


def _rebase(edits: dict, old_codes: list[str], new_codes: list[str]) -> dict:
    """Phần đang sửa (khóa "dòng|ngày" theo danh sách nhân sự cũ) đổi sang số dòng của danh sách mới.
    Người không còn trong danh sách thì bỏ phần sửa của họ."""
    idx = {c: i for i, c in enumerate(new_codes)}
    out: dict = {"cells": {}, "fills": {}}
    for part in ("cells", "fills"):
        for key, v in (edits.get(part) or {}).items():
            try:
                i, d = (int(x) for x in str(key).split("|"))
            except ValueError:
                continue
            if 0 <= i < len(old_codes) and old_codes[i] in idx:
                out[part][f"{idx[old_codes[i]]}|{d}"] = v
    return out


def _sync_with_saved(p: dm.Period, saved: svc.RosterDoc) -> dict:
    """Trạng thái phần đang sửa của kỳ. Kỳ vừa được lưu bản mới (người khác, hoặc duyệt nghỉ điền vào Nháp):
    giữ các ô đang sửa trên bản mới và ghi lại các ô cả hai cùng sửa để báo."""
    codes = [r.code for r in saved.raw.rows]
    stt = st.session_state.setdefault(f"xep_{p.id}", {"gen": 0, "init": {}, "last": {}, "ver": saved.version,
                                                      "codes": codes, "base": dict(saved.grid)})
    if stt["ver"] == saved.version:
        return stt
    pending = stt.get("last") or {}
    if _has_edits(pending):
        moved = _rebase(pending, stt.get("codes") or codes, codes)
        old = stt.get("base") or {}
        both = []
        for key, val in (moved.get("cells") or {}).items():
            i, d = (int(x) for x in key.split("|"))
            cell = (codes[i], d)
            if saved.grid.get(cell) != old.get(cell):
                both.append((cell, saved.grid.get(cell), (val[0] or None) if isinstance(val, (list, tuple)) else None))
        n = len(dm.diff_grid(saved.grid, svc.with_edits(saved, moved).grid))
        stt["notice"] = {"by": p.saved_by, "at": p.saved_at, "n": n, "both": both}
        stt.update(gen=stt["gen"] + 1, init=moved, last=moved, ver=saved.version, codes=codes, base=dict(saved.grid))
    else:
        stt.update(gen=stt["gen"] + 1, init={}, last={}, ver=saved.version, codes=codes, base=dict(saved.grid))
        stt.pop("notice", None)
    return stt


def _render_notice(p: dm.Period, stt: dict) -> None:
    nt = stt.get("notice")
    if not nt:
        return
    with st.container(border=True):
        at = f" lúc {nt['at'][11:16]}" if nt.get("at") else ""
        st.warning(f"⚠️ Kỳ này vừa được **{nt.get('by') or 'người khác'}** lưu{at}. Bảng đã tải bản mới nhất; "
                   f"**{nt['n']} ô bạn đang sửa** (chưa lưu) vẫn được giữ. Xem lại rồi bấm Lưu nháp, "
                   "hoặc “Bỏ … ô chưa lưu” để lấy đúng bản vừa lưu.")
        if nt["both"]:
            items = [f"{s} {ui.date_label(p.day(d))}: bản đã lưu {dm.show(theirs)}, bạn đang sửa {dm.show(mine)}"
                     for (s, d), theirs, mine in nt["both"][:8]]
            st.markdown("**Ô cả hai cùng sửa** (bảng đang hiện bản của bạn):\n" + "\n".join(f"- {x}" for x in items)
                        + (f"\n- … và {len(nt['both']) - 8} ô khác" if len(nt["both"]) > 8 else ""))
        if st.button("Đã xem", key=f"notice_ok_{p.id}"):
            stt.pop("notice", None)
            st.rerun()


def _pick_period() -> dm.Period:
    ps = dm.periods(_dept())
    pid = st.session_state.get("pid")
    if pid not in {p.id for p in ps}:
        pid = next((p.id for p in ps if not p.locked), ps[0].id)
    ids = [p.id for p in ps]
    labels = {p.id: f"{p.label} · {'Đã chốt' if p.locked else 'Nháp'}" for p in ps}
    pid = st.selectbox("Kỳ", ids, index=ids.index(pid), format_func=labels.get, key="xep_pid_sel")
    st.session_state["pid"] = pid
    return dm.period(pid)


@st.dialog("Chốt lịch")
def _lock_dialog(pid: int, version: str) -> None:
    p = dm.period(pid)
    errs = dm.errors(dm.load_doc(pid))
    st.write(f"Chốt **{p.label}** ({p.range})? Sau khi chốt, nhân viên thấy lịch ngay. "
             "Sửa giữa tháng làm ở trang “Điều chỉnh sau chốt”.")
    ok = True
    if errs:
        ok = ui.confirm_box(errs, "lock_ok", "Tôi đã xem lỗi và vẫn chốt lịch. Nhân viên sẽ thấy lịch ngay sau khi chốt.")
    a, b = st.columns(2)
    if a.button("Chốt lịch", type="primary", disabled=not ok, width="stretch"):
        if ui.guard(dm.lock, _user(), pid, confirm_errors=bool(errs), base_version=version,
                    ok=f"Đã chốt {p.label}. Nhân viên đã thấy lịch."):
            st.rerun()
    if b.button("Quay lại sửa", width="stretch"):
        st.rerun()


@st.dialog("Mở lại chốt")
def _unlock_dialog(pid: int) -> None:
    p = dm.period(pid)
    st.write(f"Mở lại chốt **{p.label}**? Lịch trở về Nháp. Nhân viên không thấy lịch này cho đến khi chốt lại.")
    reason = st.text_input("Lý do mở lại chốt (bắt buộc)", placeholder="vd. Khoa đổi định biên tháng 12")
    if st.button("Mở lại chốt", type="primary"):
        if ui.guard(dm.unlock, _user(), pid, reason, ok=f"Đã mở lại chốt {p.label}. Lịch đang là Nháp."):
            st.rerun()


def page_edit() -> None:
    if _no_periods():
        return
    top = st.columns([3, 1.3], vertical_alignment="bottom")
    with top[1]:
        p = _pick_period()
    with top[0]:
        st.title(f"{p.label}")
        st.html(f'<div class="sc-sub">{p.range} · {ui.status_pill(p)} '
                + (f"· Đã chốt bởi {p.locked_by} lúc {p.locked_at}. Bảng chỉ xem.</div>" if p.locked else
                   "· Nhân viên chỉ thấy lịch sau khi chốt.</div>"))
    saved = dm.load_doc(p.id)
    if p.locked:
        return _edit_locked(p, saved)

    stt = _sync_with_saved(p, saved)
    _render_notice(p, stt)
    key = f"grid_{p.id}_{saved.version}_{stt['gen']}"
    if key not in st.session_state and stt["last"] and stt["last"] != stt["init"]:
        # quay lại trang sau khi đi trang khác: giữ phần đã sửa chưa lưu
        stt.update(gen=stt["gen"] + 1, init=stt["last"])
        key = f"grid_{p.id}_{saved.version}_{stt['gen']}"
    base = svc.with_edits(saved, stt["init"])
    base = replace(base, version=key)
    effective = _merge(stt["init"], _grid_edits(key))
    stt["last"] = effective
    cur = svc.with_edits(saved, effective)
    dirty = len(dm.diff_grid(saved.grid, cur.grid))
    problem, violations = svc.check(cur)

    with st.container(border=True):
        c = st.columns(4, vertical_alignment="bottom") + [st.container()]
        solve = c[0].button("⚙️ Xếp lịch giúp tôi", width="stretch",
                            help="Giữ nguyên ô có sẵn, ô bạn đã nhập và ô bạn đã xóa; máy xếp các ô còn lại.")
        save = c[1].button(f"💾 Lưu nháp ({dirty})", type="primary", disabled=not dirty, width="stretch")
        c[2].download_button("⬇️ Tải file Excel", width="stretch", on_click="ignore",
                             data=partial(dm.export_period, p.id, cur, violations, p.solve_sec or 0.0),
                             file_name=("NHAP_" + svc.download_name(cur)))
        lock = c[3].button("🔒 Chốt lịch", width="stretch")
        reason = c[4].text_input("Lý do sửa (không bắt buộc, ghi vào nhật ký)", key=f"reason_{p.id}",
                                 placeholder="vd. NV8 xin nghỉ 07–08/01")
        with st.expander("Thiết lập máy xếp"):
            tl = st.slider("Thời gian tối đa cho máy xếp (giây)", 5, 60, 20, step=5, key="time_limit")
        if dirty:
            if st.button(f"↩ Bỏ {dirty} ô chưa lưu", type="tertiary"):
                stt.update(gen=stt["gen"] + 1, init={}, last={})
                stt.pop("notice", None)
                st.rerun()

    if solve:
        targets = dm.payback_targets(p, cur)
        with st.spinner("Đang xếp lịch… thường mất dưới 1 phút. Không cần bấm lại."):
            out = svc.solve_doc(cur, st.session_state.get("time_limit", 20), prefs=dm.pref_map(p), targets=targets)
        from roster_core.validator import summary
        st.session_state["solve_info"] = {
            "status": out.result.status, "ok": out.doc is not None, "wall_time": out.result.wall_time,
            "explanations": out.result.explanations, "payback": targets,
            "verified": summary(out.violations, svc.rs(out.doc).data)[:2] if out.doc else None}
        if out.doc is not None:
            dm.save_solve_time(p.id, out.result.wall_time)
            stt.update(gen=stt["gen"] + 1, init=_edits_from(saved, out.doc))
            stt["last"] = stt["init"]
        st.rerun()
    if save:
        n = ui.guard(dm.save_draft, _user(), p.id, cur, reason, base_version=saved.version)
        if n is not None:
            stt.update(gen=stt["gen"] + 1, init={}, last={})
            stt.pop("notice", None)
            ui.flash("ok", f"Đã lưu nháp {n} ô. Lịch chưa chốt, nhân viên chưa thấy thay đổi.")
            st.rerun()
    if lock:
        if dirty:
            st.warning(f"⚠️ Còn {dirty} ô chưa lưu. Bấm Lưu nháp trước khi chốt.")
        else:
            _lock_dialog(p.id, saved.version)

    info = st.session_state.pop("solve_info", None)
    render_solve_message(info)
    if info and info.get("ok") and info.get("payback"):
        pb = info["payback"]
        st.caption(f"Ưu tiên nghỉ bù {ui.assume()}: máy đặt mục tiêu giờ thấp hơn cho {len(pb)} người còn giờ thừa: "
                   + ", ".join(f"{s} {h}h" for s, h in sorted(pb.items())) + ".", unsafe_allow_html=True)
    render_metrics(problem, cur.grid, violations, p.solve_sec)
    render_prefs(p, cur)
    st.caption("📱 Bảng lịch rộng, nên sửa trên máy tính. Gõ mã vào ô, kéo để chọn vùng, kéo góc ô để điền tiếp, "
               "Ctrl+Z hoàn tác, Ctrl+C / Ctrl+V chép dán.")
    roster_grid(payload_of(base, problem, violations), key=key)
    render_checks(problem, cur.grid, violations, log=dm.edit_log(p.id))


def _edit_locked(p: dm.Period, doc: svc.RosterDoc) -> None:
    problem, violations = svc.check(doc)
    with st.container(border=True):
        c = st.columns([1, 1, 3], vertical_alignment="center")
        c[0].download_button("⬇️ Tải file Excel", width="stretch", on_click="ignore",
                             data=partial(dm.export_period, p.id, doc, violations, p.solve_sec or 0.0),
                             file_name=svc.download_name(doc))
        if c[1].button("🔓 Mở lại chốt", width="stretch"):
            _unlock_dialog(p.id)
        c[2].caption("Sửa giữa tháng mà không mở lại chốt: dùng trang “Điều chỉnh sau chốt”.")
    render_metrics(problem, doc.grid, violations, p.solve_sec)
    render_prefs(p, doc)
    ui.legend(extra="<span>✎ đổi sau chốt</span><span>Góc đỏ = lỗi</span>"
                    "<span>Viền xanh = CN bị gọi vào làm N</span><span>Gạch cam dưới ngày = ngày sự kiện</span>")
    ui.html(ui.roster_html(doc, adjusted=dm.adjusted(p.id), errors=violations))
    render_checks(problem, doc.grid, violations, log=dm.edit_log(p.id))


# ============================== 3. Điều chỉnh sau chốt ==============================

def _adj_period() -> dm.Period | None:
    t = dm.today()
    ps = [p for p in dm.locked_periods(_dept()) if p.end >= t]
    if not ps:
        st.info("Không có kỳ đã chốt nào còn ngày chưa qua. Chốt một kỳ ở trang “Xếp / sửa lịch” trước.")
        return None
    default = next((p for p in ps if p.has(t)), ps[0])
    ids = [p.id for p in ps]
    pid = st.selectbox("Kỳ đã chốt", ids, index=ids.index(default.id), key="adj_pid",
                       format_func=lambda i: f"{dm.period(i).label} · {dm.period(i).range}")
    return dm.period(pid)


def _apply_block(p: dm.Period, doc: svc.RosterDoc, changes: list, key: str, label: str, on_apply, reject=None) -> None:
    """Xem trước → (tick xác nhận nếu có lỗi mới) → áp dụng."""
    ne = dm.new_errors(doc, changes)
    st.markdown(f"**Xem trước: {len(changes)} ô thay đổi**")
    ui.html(ui.diff_table(p, changes, {(v.staff, v.day) for v in ne}))
    ok = ui.confirm_box(ne, f"cf_{key}")
    c = st.columns([1.3, 1, 3], vertical_alignment="center")
    if c[0].button(label, type="primary", disabled=not ok, key=f"ap_{key}", width="stretch"):
        res = ui.guard(on_apply, bool(ne))
        if res:
            ui.flash("ok", res if isinstance(res, str) else "Đã áp dụng.")
            st.rerun()
    if reject is not None and c[1].button("Từ chối", key=f"rj_{key}", width="stretch"):
        res = ui.guard(reject)
        if res:
            ui.flash("ok", res if isinstance(res, str) else "Đã từ chối.")
            st.rerun()
    c[2].caption("Người bị đổi ca nhận thông báo trong ứng dụng ngay sau khi áp dụng.")


def page_adjust() -> None:
    st.title("Điều chỉnh sau chốt")
    if _no_periods():
        return
    p = _adj_period()
    if p is None:
        return
    t = dm.today()
    doc = dm.load_doc(p.id)
    st.caption(f"Hôm nay {t:%d/%m}. " + (f"Các ngày {p.start:%d/%m}–{(t - dm.timedelta(days=1)):%d/%m} đã qua, không sửa được. "
                                         if t > p.start else "") + "Mọi thay đổi: xem trước rồi mới áp dụng.")
    sw = [r for r in dm.swaps(_dept(), status="wait_mgr") if r["period"] == p.id]
    vac = dm.vacancies(p.id)
    gaps = dm.event_gaps(p, doc)
    ver = doc.version              # bản lịch đang xem: người khác vừa đổi thì không áp dụng đè
    ta, tb, tc, td, te, tf = st.tabs([f"Đổi ca chờ duyệt ({len(sw)})", f"Nghỉ đã duyệt chưa điền ({len(vac)})",
                                      "Nghỉ đột xuất / đổi trực", "Nghỉ nhiều ngày (máy gợi ý người thay)",
                                      f"Ngày sự kiện ({len(gaps)})", "CN bị gọi vào trực"])
    info = dm.staff_info(doc)
    with ta:
        if not sw:
            st.info("Không có yêu cầu đổi ca nào đang chờ. Yêu cầu mới sẽ hiện ở đây và có số trên menu.")
        else:
            labels = {r["id"]: f"{r['from_staff']} ⇄ {r['to_staff']} · Đổi ca {r['give_d']:%d/%m}"
                               + (f", {r['from_staff']} trực lại ngày {r['take_d']:%d/%m}" if r["take_d"]
                                  else f" ({r['to_staff']} trực thay, không trả ca)") for r in sw}
            sid = st.radio("Yêu cầu", list(labels), format_func=labels.get, key="sw_pick")
            r = next(x for x in sw if x["id"] == sid)
            with st.container(border=True):
                a, b = st.columns([3, 1], vertical_alignment="center")
                a.markdown(f"**{r['from_staff']} đổi ca với {r['to_staff']}**"
                           + ("" if r["take_d"] else f" · {r['to_staff']} trực thay, không trả ca") + "  \n"
                           f"Lý do: {r['reason'] or '–'} · Gửi {r['created'][8:]}/{r['created'][5:7]} · {r['to_staff']} đã đồng ý")
                b.download_button("⬇️ Tải phiếu đổi trực", dm.swap_slip(r), f"phieu_doi_truc_{r['id']}.xlsx",
                                  key=f"slip_{r['id']}", on_click="ignore")
                fs, ts = info.get(r["from_staff"]), info.get(r["to_staff"])
                if fs is not None and ts is not None and fs.tier and ts.tier:
                    st.caption(f"{r['from_staff']} cọc {fs.tier}, {r['to_staff']} cọc {ts.tier}: "
                               + ("cùng cọc." if fs.tier == ts.tier else "khác cọc."))
                note = st.text_input("Ghi chú gửi kèm (không bắt buộc)", key=f"swn_{sid}")
                ch = dm.swap_changes(doc, p, r)
                _apply_block(p, doc, ch, f"sw{sid}", "Duyệt và áp dụng",
                             lambda conf: dm.decide_swap(_user(), sid, True, note, conf, base_version=ver),
                             reject=lambda: dm.decide_swap(_user(), sid, False, note))
    with tb:
        if not vac:
            st.info("Mọi ca trống do nghỉ đã có người thay.")
        for v in vac:
            d = p.day(v["day"])
            with st.container(border=True):
                left = info.get(v["left_staff"])
                st.markdown(f"**{v['left_staff']} nghỉ · {ui.date_label(d)}** · ca bị trống: "
                            f"{v['shift']} chỗ cọc {getattr(left, 'tier', '–')}")
                if d < t:
                    st.warning("⚠️ Ngày này đã qua, không điền được nữa.")
                    continue
                cands = dm.candidates(doc, v["day"], v["shift"], exclude={v["left_staff"]},
                                      ref_tier=getattr(left, "tier", None))
                if not cands:
                    st.error("⛔ Không còn ai rảnh để thay ca này. Dùng tab “Nghỉ đột xuất / đổi trực” để đổi ca của người khác.")
                    continue
                labels = {c.staff: f"{c.staff} · {'cọc ' + str(c.tier) if c.tier else 'dự phòng'} · "
                                   f"{'⚠️ ' + str(len(c.new_errors)) + ' lỗi mới' if c.new_errors else '✅'} · "
                                   f"{c.hours_after}h sau khi nhận" + (" · " + ", ".join(c.notes) if c.notes else "")
                          for c in cands}
                who = st.selectbox("Người thay (máy gợi ý sẵn người phù hợp nhất)", list(labels), format_func=labels.get,
                                   key=f"vac_{v['id']}")
                c = next(x for x in cands if x.staff == who)
                _apply_block(p, doc, [c.change], f"v{v['id']}_{who}", "Áp dụng",
                             lambda conf, vid=v["id"], w=who: (lambda names: f"Đã áp dụng. Đã báo cho {', '.join(names)}.")(
                                 dm.fill_vacancy(_user(), vid, w, conf, base_version=ver)))
    with tc:
        _tab_replace(p, doc, info)
    with te:
        _tab_event(p, doc, gaps, ver)
    with tf:
        _tab_call_in(p, doc, ver)
    with td:
        st.caption("Dùng khi một người nghỉ nhiều ngày liền. Máy ghi mã nghỉ cho cả khoảng ngày, rồi với mỗi ca D/N bị "
                   "trống chọn một người thay phù hợp nhất (ít lỗi, cùng cọc, giờ gần định mức). Các ô khác của lịch "
                   "giữ nguyên. Xem bảng trước/sau rồi mới áp dụng.")
        future = ui.next_days(p)
        inp = [s.code for s in info.values() if s.kind == "noi_tru"]
        a, b, c3, d4 = st.columns(4)
        staff = a.selectbox("Người xin nghỉ", inp, key="mx_staff")
        d0 = b.selectbox("Từ ngày", future, key="mx_d0", format_func=ui.date_label)
        d1 = c3.selectbox("Đến ngày", [d for d in future if d >= d0], key="mx_d1", format_func=ui.date_label)
        code = d4.selectbox("Loại nghỉ", list(dm.LEAVE_CODES), key="mx_code",
                            format_func=lambda c: f"{c} · {ui.LABEL.get(c, c)}")
        if st.button("Máy đề xuất", type="primary"):
            st.session_state["mx_prop"] = (p.id, staff, d0, d1, code, dm.replan(doc, p, staff, d0, d1, code))
        prop = st.session_state.get("mx_prop")
        if prop and prop[:5] == (p.id, staff, d0, d1, code):
            ch = prop[5]
            if not ch:
                st.info(f"{staff} đã có mã {code} ở các ngày này. Không cần đổi.")
            else:
                st.caption(f"Máy đổi {len(ch)} ô của {len({c[0] for c in ch})} người (càng ít càng tốt). "
                           "Mỗi ca D/N bị trống được giao cho một người phù hợp nhất.")
                _apply_block(p, doc, ch, f"mx_{staff}_{d0}_{d1}_{code}", "Áp dụng đề xuất",
                             lambda conf: (lambda names: (st.session_state.pop("mx_prop", None),
                                                          f"Đã áp dụng {len(ch)} ô. Đã báo cho {', '.join(names)}.")[1])(
                                 dm.apply_after_lock(_user(), p.id, ch, "Nghỉ nhiều ngày (máy gợi ý người thay)", conf,
                                                     base_version=ver)))
    with st.expander(f"Xem lịch {p.label} (chỉ xem)"):
        ui.legend(extra="<span>✎ đổi sau chốt</span><span>Viền xanh = CN bị gọi vào làm N</span>")
        ui.html(ui.roster_html(doc, adjusted=dm.adjusted(p.id), past_before=t))


def _tab_event(p: dm.Period, doc: svc.RosterDoc, gaps: list, ver: str) -> None:
    """Ngày có sự kiện phát sinh (K6): bổ sung người vào tua D/N còn thiếu, máy gợi ý người phù hợp nhất."""
    st.caption("Ngày sự kiện (ví dụ khách phòng tổng thống) cần nhiều người hơn ngày thường. Thêm hoặc bỏ ngày sự kiện "
               "ở trang “Điều kiện xếp lịch”. Ở đây bổ sung người cho các ngày từ hôm nay trở đi còn thiếu; người bổ sung "
               "làm thêm giờ, phần thừa vào sổ nghỉ bù.")
    if not gaps:
        upcoming = [e for e in dm.event_days(_dept()) if p.has(e["day_d"]) and e["day_d"] >= dm.today()]
        st.info("Không có ngày sự kiện nào còn thiếu người trong kỳ này."
                + (" Các ngày sự kiện đã đủ người: " + ", ".join(ui.date_label(e["day_d"]) for e in upcoming) + "."
                   if upcoming else ""))
        return
    for i, shift, have, need in gaps:
        with st.container(border=True):
            st.markdown(f"**{ui.date_label(p.day(i))} · tua {shift}: có {have}/{need} người** (ngày sự kiện)")
            cands = dm.candidates(doc, i, shift)
            if not cands:
                st.error("⛔ Không còn ai rảnh để bổ sung. Dùng tab “Nghỉ đột xuất / đổi trực” để đổi ca của người khác.")
                continue
            labels = {c.staff: f"{c.staff} · {'cọc ' + str(c.tier) if c.tier else 'dự phòng'} · "
                               f"{'⚠️ ' + str(len(c.new_errors)) + ' lỗi mới' if c.new_errors else '✅'} · "
                               f"{c.hours_after}h sau khi nhận" + (" · " + ", ".join(c.notes) if c.notes else "")
                      for c in cands}
            who = st.selectbox("Người bổ sung (máy gợi ý sẵn người phù hợp nhất)", list(labels), format_func=labels.get,
                               key=f"ev_{p.id}_{i}_{shift}")
            c = next(x for x in cands if x.staff == who)
            _apply_block(p, doc, [c.change], f"ev{i}{shift}_{who}", "Bổ sung vào tua",
                         lambda conf, ch=[c.change]: (lambda names: f"Đã bổ sung. Đã báo cho {', '.join(names)}.")(
                             dm.apply_after_lock(_user(), p.id, ch, "Bổ sung người ngày sự kiện", conf,
                                                 base_version=ver)))


def _tab_call_in(p: dm.Period, doc: svc.RosterDoc, ver: str) -> None:
    """CN bị gọi vào trực N (K8): ô CN thành N, tô xanh, tính giờ như ca N, đếm số lần mỗi người bị gọi."""
    st.caption("Khi đông bệnh nhân, người trực CN (gọi tại nhà) bị gọi vào làm ca N. Ghi nhận ở đây: ô đổi thành N, "
               "tô xanh, tính giờ như ca N; người đó vẫn là người CN của ngày và không tính vào số người tua N. "
               "Ghi nhận được cho hôm nay hoặc ngày đã qua của kỳ.")
    calls = sorted(doc.called_in, key=lambda c: (c[1], c[0]))
    if calls:
        st.markdown(f"**Đã ghi nhận trong {p.label}: {len(calls)} lần**")
        for s, i in calls:
            a, b = st.columns([4, 1.2], vertical_alignment="center")
            a.write(f"{ui.date_label(p.day(i))} · {s} trực CN, bị gọi vào làm N")
            if b.button("Bỏ ghi nhận", key=f"uncall_{s}_{i}", width="stretch"):
                if ui.guard(dm.undo_call_in, _user(), p.id, s, i, ok=f"Đã bỏ ghi nhận {s} ngày {p.day(i):%d/%m}."):
                    st.rerun()
        counts: dict[str, int] = {}
        for s, _ in calls:
            counts[s] = counts.get(s, 0) + 1
        st.caption("Số lần bị gọi trong kỳ: " + ", ".join(f"{s} {n}" for s, n in sorted(counts.items())) + ".")
    opts = dm.call_in_options(p, doc)
    if not opts:
        st.info("Chưa có ngày nào (từ đầu kỳ đến hôm nay) có người đang trực CN để ghi nhận.")
        return
    labels = {f"{i}|{s}": f"{ui.date_label(p.day(i))} · {s} trực CN" for i, s in reversed(opts)}
    pick = st.selectbox("Ngày và người trực CN bị gọi vào", list(labels), format_func=labels.get, key=f"call_{p.id}")
    i, s = int(pick.split("|")[0]), pick.split("|")[1]
    reason = st.text_input("Lý do (không bắt buộc, ghi vào nhật ký)", placeholder="vd. Đông sản phụ chuyển dạ",
                           key=f"call_reason_{p.id}")
    ne = dm.call_in_preview(doc, s, i)
    ok = ui.confirm_box(ne, f"call_ok_{pick}")
    if st.button("Ghi nhận gọi vào trực N", type="primary", disabled=not ok):
        if ui.guard(dm.record_call_in, _user(), p.id, s, i, reason, confirm=bool(ne), base_version=ver,
                    ok=f"Đã ghi nhận {s} trực CN bị gọi vào làm N ngày {p.day(i):%d/%m}. Đã báo cho {s}."):
            st.rerun()


def _staff_label(info: dict, code: str) -> str:
    s = info.get(code)
    if s is None:
        return code
    return f"{code} · {'cọc ' + str(s.tier) if s.tier else ('dự phòng' if s.kind == 'du_phong' else 'nội trú')}"


def _code_label(code: str | None) -> str:
    return f"{code} · {ui.LABEL.get(code, code)}" if code else "Để trống (nghỉ, không ghi mã)"


def _tab_replace(p: dm.Period, doc: svc.RosterDoc, info: dict) -> None:
    """Người xếp lịch ghi nhận thay đổi sau chốt cho một nhân viên: nghỉ đột xuất, đổi trực, hoặc sửa một ô."""
    future = ui.next_days(p)
    if not future:
        st.info("Kỳ này không còn ngày nào chưa qua.")
        return
    inp = [s.code for s in info.values() if s.kind == "noi_tru"]
    mode = st.radio("Tình huống", ["off", "swap", "cell"], horizontal=True, key="rp_mode", format_func={
        "off": "Nhân viên nghỉ đột xuất, cần người thay",
        "swap": "Hai nhân viên đổi trực cho nhau",
        "cell": "Sửa một ô (nâng cao)"}.get)
    if mode == "off":
        st.caption("Dùng khi nhân viên báo nghỉ sau khi lịch đã chốt (ốm, việc gia đình…). Máy ghi mã nghỉ vào ngày đó "
                   "và gợi ý người thay ca D/N bị trống. Nhân viên tự gửi yêu cầu nghỉ thì duyệt ở trang “Yêu cầu nghỉ chờ duyệt”.")
        a, b, c3 = st.columns(3)
        staff = a.selectbox("Nhân viên xin nghỉ", inp, key="rp_staff", format_func=lambda c: _staff_label(info, c))
        day = b.selectbox("Ngày nghỉ (từ hôm nay trở đi)", future, key="rp_day",
                          format_func=lambda d: f"{ui.date_label(d)} · đang có {doc.grid.get((staff, p.idx(d))) or 'nghỉ'}")
        new = c3.selectbox("Loại nghỉ", list(dm.LEAVE_CODES), key="rp_code", format_func=_code_label)
        i = p.idx(day)
        cur = doc.grid.get((staff, i))
        if cur in dm.LEAVE_CODES:
            st.info(f"{staff} đã có mã nghỉ {cur} ngày {day:%d/%m}. Chọn ngày khác.")
            return
        changes = [(staff, i, cur, new)]
        if cur in ("D", "N"):
            cands = dm.candidates(doc, i, cur, pre=changes, exclude={staff},
                                  ref_tier=getattr(info.get(staff), "tier", None))
            st.markdown(f"**Người thay ca {cur} ngày {day:%d/%m}** (máy xếp người phù hợp nhất lên đầu)")
            st.dataframe(pd.DataFrame([{"Người thay": x.staff, "Kiểm tra": "⚠️ " + str(len(x.new_errors)) + " lỗi mới"
                                        if x.new_errors else "✅ Không lỗi", "Cọc": x.tier or "–",
                                        "Giờ kỳ này sau khi nhận": x.hours_after, "Ghi chú": ", ".join(x.notes)}
                                       for x in cands]), hide_index=True, width="stretch")
            pick = st.radio("Chọn người thay", [x.staff for x in cands] + ["(chưa chọn, để ca trống)"],
                            horizontal=True, key="rp_pick")
            cx = next((x for x in cands if x.staff == pick), None)
            if cx:
                changes.append(cx.change)
        else:
            st.caption(f"Ngày này {staff} đang {'làm ' + cur if cur else 'nghỉ'}, không phải ca D/N nên không cần người thay.")
        reason = f"{staff} nghỉ đột xuất ({new})"
    elif mode == "swap":
        st.caption("Dùng khi hai người thỏa thuận đổi trực trực tiếp với người xếp lịch. Người A đưa ca của mình cho "
                   "người B. B có thể trả lại A một ca vào ngày khác, hoặc không trả ca. Nhân viên tự gửi yêu cầu "
                   "trên app thì duyệt ở tab “Đổi ca chờ duyệt”.")
        a, b = st.columns(2)
        sa = a.selectbox("Người A (đưa ca)", inp, key="sw_a", format_func=lambda c: _staff_label(info, c))
        days_a = [d for d in future if doc.grid.get((sa, p.idx(d))) in ("D", "N", "CN", "AD")]
        if not days_a:
            st.info(f"{sa} không còn ca nào từ hôm nay trở đi trong kỳ này.")
            return
        da = b.selectbox("Ca của A muốn đổi", days_a, key="sw_da",
                         format_func=lambda d: f"{ui.date_label(d)} · {doc.grid.get((sa, p.idx(d)))}")
        c, d = st.columns(2)
        ia = p.idx(da)
        # người nhận phải rảnh hôm đó (hoặc đang làm hành chính AD), không lấy người đã có ca D/N/CN hay đang nghỉ phép
        free = [x for x in inp if x != sa and doc.grid.get((x, ia)) in (None, "AD")]
        if not free:
            st.info(f"Ngày {da:%d/%m} không còn ai rảnh để nhận ca của {sa}.")
            return
        sb = c.selectbox("Người B (nhận ca, chỉ người rảnh hoặc làm AD hôm đó)", free, key="sw_b",
                         format_func=lambda c_: f"{_staff_label(info, c_)} · hôm đó {doc.grid.get((c_, ia)) or 'rảnh'}")
        days_b = [None] + [x for x in future if x != da and doc.grid.get((sb, p.idx(x))) in ("D", "N", "CN", "AD")]
        db = d.selectbox("Ca B trả lại cho A", days_b, key="sw_db",
                         format_func=lambda x: "Không trả ca" if x is None
                         else f"{ui.date_label(x)} · {doc.grid.get((sb, p.idx(x)))}")
        r = {"from_staff": sa, "to_staff": sb, "give_d": da, "take_d": db, "kind": "swap" if db else "give"}
        changes = dm.swap_changes(doc, p, r)
        rs = svc.rs(doc)
        lo, hi = svc.check(doc)[0].hours_range()
        st.markdown("**Bảng nhân viên đổi trực**")
        rows = []
        for who in (sa, sb):
            mine = [c_ for c_ in changes if c_[0] == who]
            h0 = dm.hours(doc, who)
            h1 = h0 + sum(rs.hours_of(after) - rs.hours_of(before) for _, _, before, after in mine)
            for _, i, before, after in mine:
                rows.append({"Nhân viên": who, "Vai trò": "A · đưa ca" if who == sa else "B · nhận ca",
                             "Ngày": ui.date_label(p.day(i)), "Ca trước": before or "nghỉ", "Ca sau": after or "nghỉ",
                             "Giờ kỳ này": f"{h0}h → {h1}h" + ("" if lo <= h1 <= hi else f" ⚠️ ngoài {lo}–{hi}h")})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        reason = f"Đổi trực {sa} {'⇄' if db else '→'} {sb}"
    else:
        st.caption("Ghi một mã bất kỳ vào một ô của lịch đã chốt. Chỉ dùng khi hai tình huống trên không phù hợp.")
        a, b, c3 = st.columns(3)
        staff = a.selectbox("Nhân viên", inp, key="rc_staff", format_func=lambda c: _staff_label(info, c))
        day = b.selectbox("Ngày cần sửa (từ hôm nay trở đi)", future, key="rc_day",
                          format_func=lambda d: f"{ui.date_label(d)} · đang có {doc.grid.get((staff, p.idx(d))) or 'nghỉ'}")
        codes = [""] + sorted(svc.rs(doc).valid_codes)
        new = c3.selectbox("Mã ca hoặc mã nghỉ mới ghi vào ô", codes, key="rc_code",
                           format_func=lambda x: _code_label(x or None))
        i = p.idx(day)
        cur = doc.grid.get((staff, i))
        if cur == (new or None):
            st.info("Mã mới giống mã đang có. Chọn mã khác.")
            return
        changes = [(staff, i, cur, new or None)]
        reason = "Sửa ô sau chốt"
    _apply_block(p, doc, changes, f"rp_{mode}_" + "_".join(f"{c_[0]}{c_[1]}{c_[3]}" for c_ in changes), "Áp dụng",
                 lambda conf: (lambda names: f"Đã áp dụng {len(changes)} ô. Đã báo cho {', '.join(names)}.")(
                     dm.apply_after_lock(_user(), p.id, changes, reason, conf, base_version=doc.version)))


# ============================== Điều kiện xếp lịch (khoa tự chỉnh) ==============================

def page_rules() -> None:
    st.title("Điều kiện xếp lịch")
    d = _dept()
    info = dm.dept_ruleset(d)
    st.caption(f"Bộ quy tắc gốc của khoa: **{info['name']}** (v{info['version']}). Bạn chỉnh các điều kiện dưới đây "
               "cho riêng khoa mình; bộ quy tắc gốc không đổi. Cột “Gốc” là giá trị của bộ quy tắc.")
    upd = dm.rule_params_updated(d)
    if upd and info["n_custom"]:
        st.info(f"Khoa đang chỉnh {info['n_custom']} điều kiện so với bộ gốc · lần sửa cuối {upd['updated']} bởi {upd['by']}.")
    st.warning("Điều kiện mới áp dụng cho **mọi kỳ** của khoa, kể cả khi kiểm tra kỳ đã chốt. Sau khi đổi, mở kỳ Nháp "
               "và bấm “Xếp lịch giúp tôi” để máy xếp lại theo điều kiện mới.")
    params = dm.rule_params(d)
    values = {}
    with st.form("rules_form"):
        for group in dict.fromkeys(r["group"] for r in params):
            st.subheader(group)
            cols = st.columns(2)
            for k, r in enumerate([x for x in params if x["group"] == group]):
                col = cols[k % 2]
                label = r["label"] + (" ✎" if r["changed"] else "")
                help_ = f"{r['help']} Gốc: {('bật' if r['base'] else 'tắt') if r['type'] is bool else r['base']}."
                if r["type"] is bool:
                    values[r["path"]] = col.toggle(label, value=r["value"], help=help_, key=f"rule_{r['path']}")
                else:
                    values[r["path"]] = col.number_input(label, min_value=r["min"], max_value=r["max"], step=1,
                                                         value=r["value"], help=help_, key=f"rule_{r['path']}")
        if values.get("hard_rules.tier_substitution") and (
                values.get("coverage.D_per_day") != 4 or values.get("coverage.N_per_day") != 4):
            st.caption("⚠️ Khi bật thay người theo cọc, mỗi tua nên có đúng số người bằng số cọc (4). "
                       "Tua khác 4 người dễ làm máy không xếp được.")
        if st.form_submit_button("Lưu điều kiện", type="primary"):
            n = ui.guard(dm.set_rule_params, _user(), d, values)
            if n is not None:
                ui.flash("ok", f"Đã lưu. Khoa đang chỉnh {n} điều kiện so với bộ gốc. Mở kỳ Nháp và bấm Xếp lịch để áp dụng.")
                st.rerun()
    changed = [r for r in params if r["changed"]]
    if changed:
        st.subheader("Đang khác bộ gốc")
        st.dataframe(pd.DataFrame([{"Điều kiện": r["label"], "Gốc": r["base"], "Khoa đang dùng": r["value"]}
                                   for r in changed]), hide_index=True, width="stretch")
        if st.button("↩ Khôi phục toàn bộ về bộ gốc"):
            if ui.guard(dm.reset_rule_params, _user(), d, ok="Đã khôi phục điều kiện theo bộ quy tắc gốc."):
                st.rerun()
    _rules_holidays(d)
    _rules_events(d)


def _rules_holidays(d: str) -> None:
    st.subheader("Ngày lễ của khoa")
    st.caption("Ngày lễ không tính vào định mức giờ và cần tối thiểu 1 điều dưỡng nội trú làm AD như Chủ nhật. Máy còn "
               "đọc ngày lễ từ cột tô tím hồng trong file Excel. Kỳ tạo sau khi thêm được tô cột ngày lễ; file Excel tải về "
               "của mọi kỳ đều tô cột này. Cách tính giờ ngày lễ (công, dư giờ) chờ khoa trả lời.")
    hol = dm.dept_holidays(d)
    for h in hol:
        a, b = st.columns([4, 1], vertical_alignment="center")
        a.write(f"{ui.date_label(h['day_d'])}/{h['day_d'].year}" + (f" · {h['name']}" if h["name"] else ""))
        if b.button("Bỏ", key=f"hol_rm_{h['day']}", width="stretch"):
            if ui.guard(dm.remove_holiday, _user(), d, h["day_d"], ok=f"Đã bỏ ngày lễ {h['day_d']:%d/%m/%Y}."):
                st.rerun()
    if not hol:
        st.caption("Khoa chưa nhập ngày lễ nào.")
    with st.form("hol_form", clear_on_submit=True, border=True):
        a, b = st.columns([1, 2])
        day = a.date_input("Ngày lễ", dm.today() + timedelta(days=30), format="DD/MM/YYYY")
        name = b.text_input("Tên (không bắt buộc)", placeholder="vd. Tết Dương lịch")
        if st.form_submit_button("Thêm ngày lễ"):
            if ui.guard(dm.add_holiday, _user(), d, day, name, ok=f"Đã thêm ngày lễ {day:%d/%m/%Y}. Kỳ Nháp chứa ngày "
                                                                  "này cần bấm Xếp lịch lại."):
                st.rerun()


def _rules_events(d: str) -> None:
    st.subheader("Ngày sự kiện (cần thêm người)")
    cov = dm.dept_rules(d)["coverage"]
    bd, bn = int(cov["D_per_day"]), int(cov["N_per_day"])
    st.caption(f"Ngày có sự kiện phát sinh (ví dụ khách phòng tổng thống) cần nhiều người hơn ngày thường ({bd}D + {bn}N). "
               "Kỳ Nháp: bấm Xếp lịch lại. Kỳ đã chốt: bổ sung người ở “Điều chỉnh sau chốt” → “Ngày sự kiện”. "
               f"Số người ngày sự kiện do khoa đặt {ui.assume()} (khoa nói tối thiểu 4D + 4N, chưa rõ so với ngày thường).",
               unsafe_allow_html=True)
    evs = [e for e in dm.event_days(d) if e["day_d"] >= dm.today() - timedelta(days=31)]
    for e in evs:
        a, b = st.columns([4, 1], vertical_alignment="center")
        past = " · đã qua" if e["day_d"] < dm.today() else ""
        a.write(f"{ui.date_label(e['day_d'])}/{e['day_d'].year} · cần {e['d_need']}D + {e['n_need']}N"
                + (f" · {e['note']}" if e["note"] else "") + past)
        if b.button("Bỏ", key=f"ev_rm_{e['day']}", width="stretch"):
            if ui.guard(dm.remove_event_day, _user(), d, e["day_d"], ok=f"Đã bỏ ngày sự kiện {e['day_d']:%d/%m/%Y}."):
                st.rerun()
    if not evs:
        st.caption("Chưa có ngày sự kiện nào.")
    with st.form("ev_form", clear_on_submit=True, border=True):
        a, b, c = st.columns(3)
        day = a.date_input("Ngày", dm.today(), min_value=dm.today(), format="DD/MM/YYYY")
        dn = b.number_input("Số người tua D", min_value=bd, max_value=bd + 10, value=bd + 1, step=1)
        nn = c.number_input("Số người tua N", min_value=bn, max_value=bn + 10, value=bn + 1, step=1)
        note = st.text_input("Ghi chú (không bắt buộc)", placeholder="vd. Khách phòng tổng thống")
        if st.form_submit_button("Lưu ngày sự kiện"):
            if ui.guard(dm.set_event_day, _user(), d, day, dn, nn, note,
                        ok=f"Đã lưu ngày sự kiện {day:%d/%m/%Y}: {dn}D + {nn}N."):
                st.rerun()


# ============================== 4. Yêu cầu nghỉ chờ duyệt ==============================

def page_leaves() -> None:
    pend = dm.leaves(_dept(), status="pending")
    st.title(f"Yêu cầu nghỉ chờ duyệt ({len(pend)})")
    st.caption("Duyệt xong, nếu kỳ đã chốt thì ca bị trống chuyển sang “Điều chỉnh sau chốt” → “Nghỉ đã duyệt chưa điền”.")
    if not pend:
        st.info("Không có yêu cầu nào đang chờ. Yêu cầu mới sẽ hiện ở đây và có số trên menu.")
    for r in pend:
        p = dm.period_of_day(_dept(), r["start_d"])
        with st.container(border=True):
            ui.html(f"<div style='display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap'>"
                    f"<b>{r['staff']} · {r['code']} {ui.LABEL.get(r['code'], '').lower()} · {dm.leave_range(r)}</b>"
                    f"<span>{ui.pill('Gửi muộn', 'late') if r['late'] else ''} "
                    f"<span class='sc-sub'>Gửi {r['created'][8:]}/{r['created'][5:7]}</span></span></div>")
            aff = ""
            if p:
                doc = dm.load_doc(p.id)
                aff = " · ".join(f"{ui.chip(doc.grid.get((r['staff'], p.idx(d))))} {d:%d/%m}"
                                 for d in ui.days_between(r["start_d"], r["end_d"]) if p.has(d))
            ui.html(f"<div class='sc-sub'>Lý do: {r['reason'] or '–'} · Kỳ: "
                    f"{(p.label + (' · Đã chốt' if p.locked else ' · Nháp')) if p else 'chưa tạo'}</div>"
                    + (f"<div>Ca bị ảnh hưởng: {aff}</div>" if aff else ""))
            for w in dm.leave_warnings(r):
                st.warning("⚠️ " + w + (" (giả định)" if "Vượt phép" in w or "Thiếu giờ" in w else ""))
            note = st.text_input(f"Ghi chú cho {r['staff']} (không bắt buộc)", key=f"ln_{r['id']}")
            a, b, _ = st.columns([1, 1, 4])
            if a.button("Duyệt", type="primary", key=f"lo_{r['id']}", width="stretch"):
                msg = ui.guard(dm.decide_leave, _user(), r["id"], True, note)
                if msg:
                    ui.flash("ok", msg)
                    st.rerun()
            if b.button("Từ chối", key=f"lr_{r['id']}", width="stretch"):
                msg = ui.guard(dm.decide_leave, _user(), r["id"], False, note)
                if msg:
                    ui.flash("ok", msg)
                    st.rerun()
    done = [r for r in dm.leaves(_dept()) if r["status"] in ("approved", "rejected")]
    with st.expander(f"Đã xử lý ({len(done)})"):
        if done:
            st.dataframe(pd.DataFrame([{"Mã NV": r["staff"], "Ngày": dm.leave_range(r), "Loại": r["code"],
                                        "Kết quả": "Đã duyệt" if r["status"] == "approved" else "Từ chối",
                                        "Người duyệt": r["decided_by"] or "", "Ghi chú": r["note"] or ""} for r in done]),
                         hide_index=True, width="stretch")


# ============================== 5. Giờ thừa ==============================

def page_overtime() -> None:
    st.title("Giờ thừa, nghỉ bù")
    ui.html(f"<div>{ui.assume()} <span class='sc-sub'>Sổ ghi nợ giờ theo người. Dương: làm thừa giờ, được nghỉ bù (NB). "
            "Âm: còn nợ giờ.</span></div>")
    deadline = dm.param(_dept(), "ot_ledger.deadline_month")
    st.info("**Cách tính:** thừa / thiếu của kỳ = giờ tính − giờ nghỉ bù (NB) − định mức. Định mức = số ngày làm việc "
            "của kỳ (trừ Chủ nhật, ngày lễ) × 8 giờ. Ngày NB tính giờ như ngày đi làm khi kiểm tra khoảng giờ của kỳ, "
            "nhưng trừ vào số dư. Số dư cuối kỳ = số dư đầu kỳ + thừa / thiếu + điều chỉnh tay. "
            f"Giờ thừa năm X còn lại sau kỳ tháng {deadline} năm X+1 được báo quá hạn (vào trước, ra trước). "
            "Khoa chưa xác nhận cách tính.")
    incl = st.toggle("Tính cả kỳ Nháp (dự kiến)", key="ot_drafts")
    ps, ot = dm.overtime(_dept(), include_drafts=incl)
    if ps:
        cols = [p.label + (" (dự kiến)" if not p.locked else "") for p in ps]
        data = {}
        for s, rows in ot.items():
            by = {r.period.id: r.end for r in rows}
            data[s] = [by.get(p.id) for p in ps]
        df = pd.DataFrame(data, index=cols).T
        df.index.name = "Mã NV"
        df.insert(0, "Số dư đầu", [ot[s][0].start for s in df.index])
        late = {s: rows[-1] for s, rows in ot.items() if rows[-1].overdue}
        df["Quá hạn nghỉ bù"] = [f"{late[s].overdue}h ({late[s].overdue_year})" if s in late else "" for s in df.index]
        a, b = st.columns([1.3, 1])
        num_cols = [c for c in df.columns if c != "Quá hạn nghỉ bù"]
        a.dataframe(df.style.format("{:+.0f}h", subset=num_cols, na_rep="–"), width="stretch")
        if late:
            a.warning("⚠️ Có giờ thừa quá hạn nghỉ bù: " + ", ".join(f"{s} {r.overdue}h năm {r.overdue_year}"
                                                                   for s, r in late.items())
                      + ". Xếp nghỉ bù (NB), hoặc ghi điều chỉnh tay theo quyết định của khoa.")
        pick = b.multiselect("Người trên biểu đồ", list(df.index), default=list(df.index)[:3], max_selections=5)
        if pick:
            b.line_chart(df.loc[pick, cols].T, y_label="Số dư (giờ)", x_label="Kỳ")
        with st.expander("Chi tiết từng kỳ của một người"):
            who = st.selectbox("Mã NV", list(df.index), key="ot_who")
            st.dataframe(pd.DataFrame([{"Kỳ": r.period.label + (" (dự kiến)" if r.projected else ""),
                                        "Số dư đầu kỳ": r.start, "Giờ tính": r.hours, "Nghỉ bù (NB)": r.nb,
                                        "Định mức": r.quota, "Thừa / thiếu": r.delta, "Điều chỉnh tay": r.adjust,
                                        "Số dư cuối kỳ": r.end} for r in ot[who]]), hide_index=True, width="stretch")
    else:
        st.info("Chưa có kỳ nào được chốt. Nhập số dư đầu ở dưới nếu khoa đã có sổ ghi nợ từ trước.")
    _ot_forms()


def _ot_forms() -> None:
    d = _dept()
    all_ps = dm.periods(d)
    if not all_ps:
        return
    staff = [s.code for s in dm.staff_info(dm.load_doc(all_ps[0].id)).values() if s.kind == INPATIENT]
    a, b = st.columns(2)
    with a.form("ot_open", border=True):
        st.subheader("Số dư đầu")
        st.caption("Số dư giờ thừa trước kỳ đã chốt đầu tiên (lấy từ sổ ghi nợ của khoa). Âm nếu còn nợ giờ. 0 = xóa.")
        who = st.selectbox("Mã NV", staff, key="ot_open_who")
        cur = {r["staff"]: r for r in dm.openings(d)}
        h = st.number_input("Số giờ", min_value=-400, max_value=400, step=1,
                            value=int(cur[who]["hours"]) if who in cur else 0, key=f"ot_open_h_{who}")
        note = st.text_input("Ghi chú", placeholder="vd. Theo sổ ghi nợ tháng 11/2026", key="ot_open_note")
        if st.form_submit_button("Lưu số dư đầu"):
            if ui.guard(dm.set_opening, _user(), d, who, h, note, ok=f"Đã lưu số dư đầu của {who}: {h:+d}h."):
                st.rerun()
    locked = [p for p in all_ps if p.locked]
    with b.form("ot_adj", border=True):
        st.subheader("Điều chỉnh tay")
        st.caption("Cộng hoặc trừ số dư ở cuối một kỳ đã chốt, ví dụ quy ra tiền hoặc xóa giờ quá hạn theo quyết định "
                   "của khoa. Bắt buộc ghi lý do.")
        if not locked:
            st.caption("Chưa có kỳ đã chốt.")
            st.form_submit_button("Thêm điều chỉnh", disabled=True)
        else:
            who = st.selectbox("Mã NV", staff, key="ot_adj_who")
            pid = st.selectbox("Kỳ", [p.id for p in locked], format_func=lambda i: dm.period(i).label, key="ot_adj_p")
            h = st.number_input("Số giờ (âm để trừ)", min_value=-400, max_value=400, step=1, value=0, key="ot_adj_h")
            reason = st.text_input("Lý do", placeholder="vd. Quy ra tiền 16h theo quyết định ngày …", key="ot_adj_r")
            if st.form_submit_button("Thêm điều chỉnh"):
                if ui.guard(dm.add_adjustment, _user(), pid, who, h, reason, ok=f"Đã ghi điều chỉnh {h:+d}h cho {who}."):
                    st.rerun()
    adj = dm.adjustments(d)
    if adj:
        with st.expander(f"Các điều chỉnh tay ({len(adj)})"):
            for r in adj:
                p = dm.period(r["period"])
                x, y = st.columns([5, 1], vertical_alignment="center")
                x.write(f"{r['staff']} · {p.label if p else '–'} · {r['hours']:+d}h · {r['reason']} · {r['by']}, {r['at']}")
                if y.button("Xóa", key=f"adj_rm_{r['id']}", width="stretch"):
                    if ui.guard(dm.remove_adjustment, _user(), r["id"], ok="Đã xóa điều chỉnh."):
                        st.rerun()


# ============================== 6. Nhập / xuất Excel ==============================

def page_excel() -> None:
    st.title("Nhập / xuất Excel")
    ps = dm.periods(_dept())
    with st.container(border=True):
        st.subheader("Tải lịch về máy")
        if not ps:
            st.info("Chưa có kỳ nào.")
        else:
            pid = st.selectbox("Kỳ", [p.id for p in ps], key="ex_pid",
                               format_func=lambda i: f"{dm.period(i).label} · {'Đã chốt' if dm.period(i).locked else 'Nháp'}")
            p = dm.period(pid)
            doc = dm.load_doc(pid)
            _, vs = svc.check(doc)
            a, b = st.columns(2)
            a.download_button("⬇️ Tải file Excel", type="primary", on_click="ignore", width="stretch",
                              data=partial(dm.export_period, pid, doc, vs, p.solve_sec or 0.0),
                              file_name=("" if p.locked else "NHAP_") + svc.download_name(doc))
            b.download_button("⬇️ Tải bảng dài (.csv)", on_click="ignore", width="stretch",
                              data=partial(dm.export_period_csv, pid, doc), mime="text/csv",
                              file_name=("" if p.locked else "NHAP_") + svc.download_name(doc).replace(".xlsx", ".csv"))
            st.caption("Excel: đúng mẫu của khoa, thêm sheet Kiem_tra (lỗi, cảnh báo), Thong_ke (giờ, số ca, số lần CN bị "
                       "gọi) và Ghi_no (sổ giờ thừa, nghỉ bù). Kỳ Nháp có chữ NHAP ở tên file.")
            st.caption("CSV: mỗi dòng một người một ngày (mã ca, giờ, nghỉ, ngày lễ, ghi chú), để KHTH đọc bằng Excel hoặc "
                       "phần mềm khác. **Chưa phải định dạng nhập SAP**: KHTH chưa gửi định dạng.")
    with st.container(border=True):
        st.subheader("Tải file lên để tạo kỳ mới")
        up = st.file_uploader("File .xlsx đúng mẫu của khoa (tối đa 5 MB, chỉ dữ liệu giả lập)", type=["xlsx"], key="ex_up")
        if st.button("Tạo kỳ từ file", type="primary", disabled=up is None):
            pid = ui.guard(dm.create_period_from_file, _user(), _dept(), up.name, up.getvalue())
            if pid:
                p = dm.period(pid)
                ui.flash("ok", f"Đã tạo {p.label} ({p.range}) từ {up.name}.")
                st.session_state["pid"] = pid
                st.switch_page(ui.PAGES["xep"])
        st.download_button("Tải file mẫu giả lập", data=partial(svc.sample_bytes, "binh_thuong"),
                           file_name="vao_binh_thuong.xlsx", on_click="ignore")


# ============================== 7. Nhân sự ==============================

def page_staff() -> None:
    st.title("Danh sách nhân sự")
    if _no_periods():
        return
    ps = dm.periods(_dept())
    drafts = sorted((p for p in ps if not p.locked), key=lambda p: p.start, reverse=True)
    st.caption("Danh sách nhân sự của từng kỳ lấy từ file Excel hoặc từ kỳ trước. Sửa ở kỳ Nháp; kỳ tạo sau nối tiếp "
               "danh sách của kỳ gần nhất. Thứ tự dòng quyết định tua và cọc: Lead mở đầu một tua, người nội trú sau "
               "Lead thuộc tua đó, lần lượt cọc 2, 3, 4.")
    if not drafts:
        p = ps[0]
        st.info(f"Không có kỳ Nháp nên chỉ xem được danh sách của {p.label}. Tạo kỳ mới ở trang “Các kỳ lịch” "
                "(nối tiếp danh sách này) rồi sửa ở kỳ đó.")
        _staff_table(p)
        return
    ids = [p.id for p in drafts]
    pid = st.selectbox("Kỳ Nháp", ids, key="ns_pid", format_func=lambda i: f"{dm.period(i).label} · {dm.period(i).range}")
    p = dm.period(pid)
    rows = _staff_table(p)
    ver = dm.load_doc(pid).version
    codes = [r["code"] for r in rows]
    t1, t2 = st.tabs(["Sửa một người", "Thêm người"])
    with t1:
        pick = st.selectbox("Người", codes, key=f"ns_pick_{pid}",
                            format_func=lambda c: next(f"{r['code']} · {r['kind_label']}"
                                                       + (f" · tua {r['tua']} cọc {r['coc']}" if r["coc"] else "")
                                                       for r in rows if r["code"] == c))
        r = next(x for x in rows if x["code"] == pick)
        c = st.columns(4, vertical_alignment="bottom")
        if c[0].button("↑ Lên một dòng", width="stretch", key=f"ns_up_{pick}"):
            if ui.guard(dm.move_staff, _user(), pid, pick, -1, base_version=ver, ok=f"Đã chuyển {pick} lên."):
                st.rerun()
        if c[1].button("↓ Xuống một dòng", width="stretch", key=f"ns_dn_{pick}"):
            if ui.guard(dm.move_staff, _user(), pid, pick, 1, base_version=ver, ok=f"Đã chuyển {pick} xuống."):
                st.rerun()
        title = c[2].text_input("Chức danh", value=r["title"], key=f"ns_title_{pick}")
        if c[3].button("Lưu chức danh", width="stretch", key=f"ns_tsave_{pick}", disabled=title.strip() == r["title"]):
            if ui.guard(dm.set_staff_title, _user(), pid, pick, title, base_version=ver,
                        ok=f"Đã đổi chức danh của {pick}."):
                st.rerun()
        y = st.columns([1, 1, 2], vertical_alignment="bottom")
        year = y[0].number_input("Năm vào làm (để cộng phép thâm niên)", min_value=1960, max_value=dm.today().year,
                                 value=int(r["start_year"]) if r["start_year"] else dm.today().year, step=1,
                                 key=f"ns_year_{pick}")
        if y[1].button("Lưu năm vào làm", width="stretch", key=f"ns_ysave_{pick}"):
            if ui.guard(dm.set_start_year, _user(), _dept(), pick, year, ok=f"Đã lưu năm vào làm của {pick}: {year}."):
                st.rerun()
        if r["start_year"]:
            if y[2].button("Xóa năm vào làm", key=f"ns_yclear_{pick}"):
                if ui.guard(dm.set_start_year, _user(), _dept(), pick, None, ok=f"Đã xóa năm vào làm của {pick}."):
                    st.rerun()
        with st.container(border=True):
            st.markdown(f"**Bỏ {pick} khỏi danh sách của {p.label}**")
            warns = dm.remove_warnings(pid, pick)
            for w in warns:
                st.write("⚠️", w)
            ok = st.checkbox(f"Tôi muốn bỏ {pick} khỏi danh sách của kỳ này.", key=f"ns_rm_ok_{pick}")
            if st.button(f"Bỏ {pick}", disabled=not ok, key=f"ns_rm_{pick}"):
                if ui.guard(dm.remove_staff, _user(), pid, pick, base_version=ver,
                            ok=f"Đã bỏ {pick} khỏi danh sách {p.label}. Bấm Xếp lịch lại nếu cần."):
                    st.rerun()
    with t2:
        kinds = list(dm.STAFF_KINDS)
        kind = st.selectbox("Loại", kinds, format_func=dm.STAFF_KINDS.get, key=f"ns_kind_{pid}")
        sug = dm.suggest_code(pid, kind)
        if not sug:
            st.warning("Bộ quy tắc của khoa không còn mã nào cho loại này (ví dụ dự phòng chỉ có OUT4, OUT5). "
                       "Nhờ nhóm sửa bộ quy tắc nếu khoa cần thêm.")
        with st.form(f"ns_add_{pid}", clear_on_submit=False, border=True):
            a, b = st.columns(2)
            code = a.text_input("Mã NV", value=sug, help="Mã giả lập, không dùng tên thật. Mã quyết định loại nhân sự "
                                                        "theo bộ quy tắc của khoa (ví dụ NV13 là nội trú).")
            title = b.text_input("Chức danh", placeholder="vd. Hs")
            default = next((i for i in range(len(codes) - 1, -1, -1)
                            if rows[i]["kind"] in (("lead", "member") if kind in ("lead", "member") else (kind,))),
                           len(codes) - 1)
            after = st.selectbox("Thêm vào sau dòng", ["(đầu danh sách)"] + codes, index=default + 1,
                                 help="Thành viên nội trú thêm sau Lead hoặc sau thành viên của tua muốn vào.")
            if st.form_submit_button("Thêm người", type="primary"):
                if ui.guard(dm.add_staff, _user(), pid, kind, code, title,
                            None if after == "(đầu danh sách)" else after, base_version=ver,
                            ok=f"Đã thêm {code.strip()} vào {p.label}. Bấm Xếp lịch lại để máy xếp ca cho người mới."):
                    st.rerun()
        st.caption("Sau khi thêm, gán tài khoản cho mã mới ở trang quản trị “Gán vai trò” (nếu người đó cần xem lịch).")


def _staff_table(p: dm.Period) -> list[dict]:
    rows = dm.staff_rows(p.id)
    st.dataframe(pd.DataFrame([{
        "Khối": r["block"], "Mã NV": r["code"], "Chức danh": r["title"], "Loại": r["kind_label"]
        + (" · thay Lead được" if r["lead_sub"] else ""),
        "Tua": str(r["tua"] or ""), "Cọc": str(r["coc"] or ""), "Tài khoản": r["account"],
        "Năm vào làm": str(r["start_year"] or "")} for r in rows]), hide_index=True, width="stretch",
        height=min(38 + 35 * len(rows), 560))
    return rows
