"""Các trang của người xếp lịch (vai trò XEP_LICH): kỳ lịch, xếp / sửa, điều chỉnh sau chốt,
yêu cầu nghỉ chờ duyệt, giờ thừa, nhập / xuất Excel."""
from __future__ import annotations

from dataclasses import replace
from functools import partial

import pandas as pd
import streamlit as st

from app import domain as dm
from app import service as svc
from app import ui
from app.grid import payload_of, roster_grid
from app.views import render_checks, render_metrics, render_solve_message
from roster_core import preferences as pf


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
def _lock_dialog(pid: int) -> None:
    p = dm.period(pid)
    errs = dm.errors(dm.load_doc(pid))
    st.write(f"Chốt **{p.label}** ({p.range})? Sau khi chốt, nhân viên thấy lịch ngay. "
             "Sửa giữa tháng làm ở trang “Điều chỉnh sau chốt”.")
    ok = True
    if errs:
        ok = ui.confirm_box(errs, "lock_ok", "Tôi đã xem lỗi và vẫn chốt lịch. Nhân viên sẽ thấy lịch ngay sau khi chốt.")
    a, b = st.columns(2)
    if a.button("Chốt lịch", type="primary", disabled=not ok, width="stretch"):
        if ui.guard(dm.lock, _user(), pid, confirm_errors=bool(errs), ok=f"Đã chốt {p.label}. Nhân viên đã thấy lịch."):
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

    stt = st.session_state.setdefault(f"xep_{p.id}", {"gen": 0, "init": {}, "last": {}, "ver": saved.version})
    if stt["ver"] != saved.version:
        stt.update(gen=stt["gen"] + 1, init={}, last={}, ver=saved.version)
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
                             data=partial(svc.export_doc, cur, violations, p.solve_sec or 0.0),
                             file_name=("NHAP_" + svc.download_name(cur)))
        lock = c[3].button("🔒 Chốt lịch", width="stretch")
        reason = c[4].text_input("Lý do sửa (không bắt buộc, ghi vào nhật ký)", key=f"reason_{p.id}",
                                 placeholder="vd. NV8 xin nghỉ 07–08/01")
        with st.expander("Thiết lập máy xếp"):
            tl = st.slider("Thời gian tối đa cho máy xếp (giây)", 5, 60, 20, step=5, key="time_limit")
        if dirty:
            if st.button(f"↩ Bỏ {dirty} ô chưa lưu", type="tertiary"):
                stt.update(gen=stt["gen"] + 1, init={}, last={})
                st.rerun()

    if solve:
        with st.spinner("Đang xếp lịch… thường mất dưới 1 phút. Không cần bấm lại."):
            out = svc.solve_doc(cur, st.session_state.get("time_limit", 20), prefs=dm.pref_map(p))
        from roster_core.validator import summary
        st.session_state["solve_info"] = {
            "status": out.result.status, "ok": out.doc is not None, "wall_time": out.result.wall_time,
            "explanations": out.result.explanations, "verified": summary(out.violations)[:2] if out.doc else None}
        if out.doc is not None:
            dm.save_solve_time(p.id, out.result.wall_time)
            stt.update(gen=stt["gen"] + 1, init=_edits_from(saved, out.doc))
            stt["last"] = stt["init"]
        st.rerun()
    if save:
        n = ui.guard(dm.save_draft, _user(), p.id, cur, reason)
        if n:
            stt.update(gen=stt["gen"] + 1, init={}, last={})
            ui.flash("ok", f"Đã lưu nháp {n} ô. Lịch chưa chốt, nhân viên chưa thấy thay đổi.")
            st.rerun()
    if lock:
        if dirty:
            st.warning(f"⚠️ Còn {dirty} ô chưa lưu. Bấm Lưu nháp trước khi chốt.")
        else:
            _lock_dialog(p.id)

    render_solve_message(st.session_state.pop("solve_info", None))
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
                             data=partial(svc.export_doc, doc, violations, p.solve_sec or 0.0),
                             file_name=svc.download_name(doc))
        if c[1].button("🔓 Mở lại chốt", width="stretch"):
            _unlock_dialog(p.id)
        c[2].caption("Sửa giữa tháng mà không mở lại chốt: dùng trang “Điều chỉnh sau chốt”.")
    render_metrics(problem, doc.grid, violations, p.solve_sec)
    render_prefs(p, doc)
    ui.legend(extra="<span>✎ đổi sau chốt</span><span>Góc đỏ = lỗi</span>")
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
    ta, tb, tc, td = st.tabs([f"Đổi ca chờ duyệt ({len(sw)})", f"Nghỉ đã duyệt chưa điền ({len(vac)})",
                              "Nghỉ đột xuất / đổi trực", "Nghỉ nhiều ngày (máy gợi ý người thay)"])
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
                             lambda conf: dm.decide_swap(_user(), sid, True, note, conf),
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
                                 dm.fill_vacancy(_user(), vid, w, conf)))
    with tc:
        _tab_replace(p, doc, info)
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
                                 dm.apply_after_lock(_user(), p.id, ch, "Nghỉ nhiều ngày (máy gợi ý người thay)", conf)))
    with st.expander(f"Xem lịch {p.label} (chỉ xem)"):
        ui.legend(extra="<span>✎ đổi sau chốt</span>")
        ui.html(ui.roster_html(doc, adjusted=dm.adjusted(p.id), past_before=t))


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
                     dm.apply_after_lock(_user(), p.id, changes, reason, conf)))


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
    st.title("Giờ thừa")
    ui.html(f"<div>{ui.assume()} <span class='sc-sub'>Số dư cuối kỳ theo người. Dương: làm thừa giờ, được nghỉ bù (NB). "
            "Âm: còn nợ giờ.</span></div>")
    st.info("**Cách tính:** giờ thừa tháng = giờ làm − định mức · số dư cuối kỳ = số dư đầu kỳ + giờ thừa tháng. "
            "Định mức = số ngày làm việc của kỳ × 8 giờ. Chỉ tính các kỳ đã chốt, bắt đầu từ 0. "
            "Khoa chưa xác nhận định mức và cách cộng dồn.")
    ps, ot = dm.overtime(_dept())
    if not ps:
        st.info("Chưa có kỳ nào được chốt.")
        return
    cols = [p.label for p in ps]
    df = pd.DataFrame({s: [v[2] for v in vals] for s, vals in ot.items()}, index=cols).T
    df.index.name = "Mã NV"
    a, b = st.columns([1.1, 1])
    a.dataframe(df.style.format("{:+d}h"), width="stretch")
    pick = b.multiselect("Người trên biểu đồ", list(ot), default=list(ot)[:3], max_selections=5)
    if pick:
        b.line_chart(df.loc[pick].T, y_label="Số dư (giờ)", x_label="Kỳ")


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
            st.download_button("⬇️ Tải file Excel", type="primary", on_click="ignore",
                               data=partial(svc.export_doc, doc, vs, p.solve_sec or 0.0),
                               file_name=("" if p.locked else "NHAP_") + svc.download_name(doc))
            st.caption("File đúng mẫu của khoa, thêm sheet Kiem_tra (lỗi, cảnh báo) và Thong_ke (giờ, số ca). "
                       "Kỳ Nháp có chữ NHAP ở tên file.")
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
