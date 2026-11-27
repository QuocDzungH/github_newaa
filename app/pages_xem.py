"""Các trang của nhân viên (vai trò XEM), ưu tiên điện thoại: lịch của tôi, yêu cầu của tôi,
lịch cả khoa, giờ của tôi."""
from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

from app import domain as dm
from app import ui
from roster_core import preferences as pf


def _user() -> str:
    return st.session_state["user"]


def _dept() -> str:
    return st.session_state["dept"]


def _staff() -> str:
    a = dm.assignment(_user(), _dept())
    return a["staff"] if a else ""


def _need_staff_code() -> bool:
    if not _staff():
        st.info("Tài khoản chưa được gán mã nhân viên trong lịch của khoa này. Nhờ quản trị gán mã NV.")
        return False
    return True


def _period_select(key: str) -> dm.Period | None:
    lp = dm.locked_periods(_dept())
    if not lp:
        st.info("Chưa có kỳ nào được chốt. Lịch sẽ hiện ở đây sau khi người xếp lịch chốt.")
        return None
    default = dm.default_view_period(_dept())
    ids = [p.id for p in lp]
    pid = st.selectbox("Kỳ", ids, index=ids.index(default.id), key=key,
                       format_func=lambda i: f"{dm.period(i).label} · {dm.period(i).start:%d/%m} – {dm.period(i).end:%d/%m}")
    return dm.period(pid)


# ============================== 1. Lịch của tôi ==============================

def page_my_schedule() -> None:
    st.title("Lịch của tôi")
    if not _need_staff_code():
        return
    me = _staff()
    st.caption(dm.display(_user()))
    new = dm.notices(_dept(), me)
    if new:
        with st.container(border=True):
            a, b = st.columns([4, 1], vertical_alignment="center")
            a.markdown(f"**🔔 {len(new)} thông báo mới**")
            if b.button("Đã xem", width="stretch"):
                ui.guard(dm.mark_seen, _user(), _dept(), me)
                st.rerun()
            for n in new:
                st.markdown(f"{n['text']} <span class='sc-sub'>{n['created'][8:10]}/{n['created'][5:7]} "
                            f"{n['created'][11:]}</span>", unsafe_allow_html=True)
    p = _period_select("my_pid")
    if p is None:
        return
    doc = dm.load_doc(p.id)
    t = dm.today()
    adj = dm.adjusted(p.id)
    rs = dm.svc.rs(doc)
    cells = [doc.grid.get((me, i)) for i in range(p.n)]
    tc = cells[p.idx(t)] if p.has(t) else None
    nxt = next((i for i in range(p.n) if p.day(i) > t and cells[i] in dm.WORK), None)
    off_left = sum(1 for i in range(p.n) if p.day(i) >= t and cells[i] not in dm.WORK)
    h = sum(rs.hours_of(c) for c in cells)
    lo, hi = dm.svc.check(doc)[0].hours_range()
    ui.kpis([
        (f"Hôm nay · {ui.date_label(t)}", (ui.chip(tc) if tc else "Nghỉ") if p.has(t) else "–",
         (f"{ui.TIME.get(tc, ui.LABEL.get(tc, ''))} · {rs.hours_of(tc)}h" if tc else "Không có ca") if p.has(t) else "Ngoài kỳ này", ""),
        ("Ca tới", ui.chip(cells[nxt]) if nxt is not None else "–",
         f"{ui.date_label(p.day(nxt))} · {ui.TIME.get(cells[nxt], '').split('–')[0]}" if nxt is not None else "Hết ca trong kỳ này", ""),
        ("Ngày nghỉ còn lại", str(off_left), f"từ hôm nay đến {p.end:%d/%m}", ""),
        ("Giờ kỳ này", f"{h}h", f"cho phép {lo}–{hi}h {ui.assume()}", "warn" if not lo <= h <= hi else ""),
    ])
    days = [p.day(i) for i in range(p.n)]
    default_day = t if p.has(t) else days[0]
    left, right = st.columns([1, 1.1])
    with left:
        pick = st.session_state.get("my_day")
        if pick not in days:
            pick = default_day
        ui.html(ui.calendar_html(p, doc, me, adj, pick))
        ui.html('<div class="sc-legend"><span>Viền đậm: hôm nay</span><span>Mờ: đã qua</span><span>✎ đổi sau chốt</span></div>')
        pick = st.selectbox("Chọn một ngày", days, index=days.index(pick), key="my_day",
                            format_func=lambda d: f"{ui.date_label(d)} · {doc.grid.get((me, p.idx(d))) or 'nghỉ'}")
        c = doc.grid.get((me, p.idx(pick)))
        with st.container(border=True):
            ui.html(f"<b>{ui.date_label(pick)}/{pick.year} · {ui.chip(c)} {ui.LABEL.get(c, 'Nghỉ') if c else 'Nghỉ'}</b>")
            if pick <= t:
                st.caption("Ngày đã qua hoặc là hôm nay, không gửi yêu cầu được.")
            else:
                a, b = st.columns(2)
                if a.button("Xin nghỉ ngày này", width="stretch"):
                    st.session_state["yc_prefill"] = ("leave", pick)
                    st.switch_page(ui.PAGES["yeucau"])
                if b.button("Đổi ca", width="stretch", disabled=c not in ("D", "N"),
                            help=None if c in ("D", "N") else "Chỉ đổi được ca D hoặc N."):
                    st.session_state["yc_prefill"] = ("swap", pick)
                    st.switch_page(ui.PAGES["yeucau"])
    with right:
        st.subheader("Các ca sắp tới (14 ngày)")
        rows = []
        for k in range(14):
            d = t + timedelta(days=k)
            pp = dm.period_of_day(_dept(), d)
            if pp is None or not pp.locked:
                continue
            dd = doc if pp.id == p.id else dm.load_doc(pp.id)
            i = pp.idx(d)
            c = dd.grid.get((me, i))
            if not c:
                continue
            mates = ", ".join(s for (s, j), v in sorted(dd.grid.items()) if j == i and v == c and s != me) if c in ("D", "N") else "–"
            adj_note = ""
            if (me, i) in dm.adjusted(pp.id):
                lg = next((r for r in dm.edit_log(pp.id) if r["staff"] == me and r["day"] == d.isoformat()), None)
                adj_note = f"✎ {lg['before'] or 'nghỉ'} → {lg['after'] or 'nghỉ'}" if lg else "✎"
            rows.append({"Ngày": ui.date_label(d), "Ca": c, "Giờ": ui.TIME.get(c, ui.LABEL.get(c, "")),
                         "Cùng tua": mates, "Đã điều chỉnh": adj_note})
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            st.info("Không có ca nào trong 14 ngày tới.")
        st.download_button("📅 Thêm vào lịch điện thoại (.ics)", dm.ics(_dept(), me), f"lich_truc_{me}.ics",
                           mime="text/calendar", on_click="ignore", width="stretch")
        _, ot = dm.overtime(_dept())
        row = next((r for r in ot.get(me, []) if r.period.id == p.id), None)
        if row is not None:
            ui.html(f"<div class='sc-sub'>Giờ thừa: đầu kỳ <b>{row.start:+d}h</b> · cuối kỳ <b>{row.end:+d}h</b> "
                    f"{ui.assume()}</div>")
        calls = sorted(i for s, i in doc.called_in if s == me)
        if calls:
            st.caption("CN bị gọi vào làm N: " + ", ".join(ui.date_label(p.day(i)) for i in calls) + ".")


# ============================== 2. Yêu cầu của tôi ==============================

STATUS_PILL = {"pending": ("Chờ duyệt", "wait"), "approved": ("Đã duyệt", "lock"), "rejected": ("Từ chối", "no"),
               "withdrawn": ("Đã rút", "draft"), "wait_peer": ("Chờ đồng nghiệp đồng ý", "info"),
               "wait_mgr": ("Chờ người xếp lịch duyệt", "wait")}


def page_requests() -> None:
    st.title("Yêu cầu của tôi")
    if not _need_staff_code():
        return
    me = _staff()
    pre = st.session_state.pop("yc_prefill", None)
    asks = dm.swaps(_dept(), to_staff=me, status="wait_peer")
    if pre and pre[0] == "swap":
        st.info("Đã chọn sẵn ca của bạn ở tab “Đổi ca”.")
        st.session_state["sw_give"] = pre[1]
    t1, t2, t3, t4 = st.tabs(["Xin nghỉ", "Đổi ca", f"Đồng nghiệp hỏi tôi ({len(asks)})", "Nguyện vọng ca"])
    with t4:
        _tab_prefs(me)
    with t1:
        start = pre[1] if pre and pre[0] == "leave" else dm.today() + timedelta(days=30)
        dl = dm.leave_deadline(start, _dept())
        st.info(f"Hạn gửi cho kỳ chứa ngày {start:%d/%m}: **{dl:%d/%m/%Y}**. Gửi sau hạn vẫn được nhận, có nhãn “Gửi muộn”.")
        bal = dm.leave_balance(_dept(), me)
        ui.html(f"<div class='sc-sub'>Phép năm {bal['year']}: được <b>{bal['total']}</b> ngày ({ui.escape(bal['why'])}), "
                f"đã dùng hoặc đã xếp <b>{bal['used']}</b>, còn <b>{bal['left']}</b>"
                + (f", đang chờ duyệt {bal['pending']}" if bal["pending"] else "") + f". {ui.assume()}</div>")
        with st.form("leave_form", clear_on_submit=True):
            a, b = st.columns(2)
            d0 = a.date_input("Từ ngày", start, min_value=dm.today() + timedelta(days=1), format="DD/MM/YYYY")
            d1 = b.date_input("Đến ngày", start, min_value=dm.today() + timedelta(days=1), format="DD/MM/YYYY")
            code = st.selectbox("Loại nghỉ", list(dm.LEAVE_CODES), format_func=lambda c: f"{c} · {ui.LABEL[c]}")
            reason = st.text_area("Lý do", placeholder="vd. Về quê")
            if st.form_submit_button("Gửi yêu cầu nghỉ", type="primary", width="stretch"):
                late = ui.guard(dm.submit_leave, _user(), _dept(), me, d0, d1, code, reason)
                if late is not None:
                    rng = f"{d0:%d/%m}" if d0 == d1 else f"{d0:%d/%m}–{d1:%d/%m}"
                    dl0 = dm.leave_deadline(d0, _dept())
                    ui.flash("info" if dm.today() > dl0 else "ok",
                             f"Đã quá hạn {dl0:%d/%m/%Y}. Yêu cầu vẫn được gửi, kèm nhãn “Gửi muộn”."
                             if dm.today() > dl0 else
                             f"Đã gửi yêu cầu nghỉ {rng}. Bạn sẽ nhận thông báo khi được duyệt.")
                    st.rerun()
        st.subheader("Đã gửi")
        mine = dm.leaves(_dept(), me)
        if not mine:
            st.info("Bạn chưa gửi yêu cầu nghỉ nào.")
        for r in mine:
            with st.container(border=True):
                txt, kind = STATUS_PILL[r["status"]]
                a, b = st.columns([4, 1], vertical_alignment="center")
                a.html(f"<b>{r['code']} · {dm.leave_range(r)}</b> {ui.pill('Gửi muộn', 'late') if r['late'] else ''} "
                       f"{ui.pill(txt, kind)}<div class='sc-sub'>Gửi {r['created'][8:]}/{r['created'][5:7]}"
                       f"{' · Ghi chú: ' + r['note'] if r['note'] else ''}</div>")
                if r["status"] == "pending" and b.button("Rút", key=f"wl_{r['id']}", width="stretch"):
                    if ui.guard(dm.withdraw_leave, _user(), r["id"], ok="Đã rút yêu cầu nghỉ."):
                        st.rerun()
    with t2:
        shifts = dm.my_shifts(_dept(), me)
        if not shifts:
            st.info("Bạn không còn ca D/N nào sắp tới trong lịch đã chốt.")
        else:
            gives = [d for _, _, d, _ in shifts]
            g_default = st.session_state.get("sw_give")
            give = st.selectbox("Ca của tôi", gives, index=gives.index(g_default) if g_default in gives else 0,
                                key="sw_give", format_func=lambda d: f"{next(c for _, _, x, c in shifts if x == d)} · {ui.date_label(d)}")
            p, i = next((pp, ii) for pp, ii, x, _ in shifts if x == give)
            doc = dm.load_doc(p.id)
            info = dm.staff_info(doc)
            mytier = getattr(info.get(me), "tier", None)
            peers = [s.code for s in info.values() if s.kind == "noi_tru" and s.code != me]
            free = lambda s: doc.grid.get((s, i)) in (None, "AD")  # noqa: E731
            peers.sort(key=lambda s: (not free(s), getattr(info.get(s), "tier", 9) != mytier, s))
            to = st.selectbox("Đồng nghiệp", peers, key="sw_to",
                              format_func=lambda s: f"{s} · cọc {getattr(info.get(s), 'tier', '–')} · "
                                                    f"{'rảnh' if not doc.grid.get((s, i)) else 'đang làm ' + doc.grid.get((s, i))} ngày {give:%d/%m}")
            takes = [None] + [d for pp, _, d, _ in dm.my_shifts(_dept(), to) if pp.id == p.id and d != give
                              and doc.grid.get((me, p.idx(d))) not in ("D", "N")]
            take = st.selectbox(f"Ngày tôi nhận lại ca của {to}", takes, key="sw_take",
                                format_func=lambda d: "Không nhận lại ca (đồng nghiệp trực thay)" if d is None else
                                f"{doc.grid.get((to, p.idx(d)))} · {ui.date_label(d)}")
            reason = st.text_input("Lý do", key="sw_reason", placeholder="vd. Đi khám bệnh")
            if st.button(f"Gửi cho {to}", type="primary", width="stretch"):
                if ui.guard(dm.submit_swap, _user(), _dept(), me, to, give, take, reason,
                            ok=f"Đã gửi cho {to}. Sau khi {to} đồng ý, người xếp lịch sẽ duyệt."):
                    st.rerun()
        st.subheader("Đã gửi")
        mine = dm.swaps(_dept(), from_staff=me)
        if not mine:
            st.info("Bạn chưa gửi yêu cầu đổi ca nào.")
        for r in mine:
            with st.container(border=True):
                txt, kind = STATUS_PILL[r["status"]]
                what = (f"Đổi {r['give_d']:%d/%m} ⇄ {r['take_d']:%d/%m} với {r['to_staff']}" if r["take_d"]
                        else f"Đổi ca {r['give_d']:%d/%m} với {r['to_staff']} ({r['to_staff']} trực thay, không trả ca)")
                a, b = st.columns([4, 1.3], vertical_alignment="center")
                step = {"wait_peer": f"Bước 1/2: chờ {r['to_staff']} đồng ý", "wait_mgr": "Bước 2/2: chờ người xếp lịch duyệt"}
                a.html(f"<b>{what}</b> {ui.pill(txt, kind)}<div class='sc-sub'>{step.get(r['status'], '')}</div>")
                if r["status"] in ("wait_peer", "wait_mgr") and b.button("Rút", key=f"ws_{r['id']}", width="stretch"):
                    if ui.guard(dm.withdraw_swap, _user(), r["id"], ok="Đã rút yêu cầu đổi ca."):
                        st.rerun()
                if r["status"] == "approved":
                    b.download_button("⬇️ Phiếu đổi trực", dm.swap_slip(r), f"phieu_doi_truc_{r['id']}.xlsx",
                                      key=f"sl_{r['id']}", on_click="ignore", width="stretch")
    with t3:
        if not asks:
            st.info("Không có đồng nghiệp nào đang nhờ bạn.")
        for r in asks:
            p = dm.period(r["period"])
            doc = dm.load_doc(p.id)
            ch = [c for c in dm.swap_changes(doc, p, r) if c[0] == me]
            rs = dm.svc.rs(doc)
            h_after = dm.hours(doc, me) + sum(rs.hours_of(a) - rs.hours_of(b) for _, _, b, a in ch)
            lo, hi = dm.svc.check(doc)[0].hours_range()
            with st.container(border=True):
                ui.html(f"<b>{r['from_staff']} nhờ bạn {'đổi ca' if r['kind'] == 'swap' else 'nhận ca'}</b> "
                        f"{ui.pill('Chờ bạn trả lời', 'info')}")
                ui.html(ui.diff_table(p, ch))
                st.caption(f"Lý do của {r['from_staff']}: “{r['reason'] or '–'}” · Sau khi bạn đồng ý, người xếp lịch duyệt lần cuối.")
                if not lo <= h_after <= hi:
                    st.warning(f"⚠️ Nhận ca này, giờ kỳ này của bạn thành **{h_after}h** (ngoài {lo}–{hi}h).")
                else:
                    st.caption(f"Giờ kỳ này của bạn sau khi nhận: {h_after}h.")
                a, b = st.columns(2)
                if a.button("Từ chối", key=f"pn_{r['id']}", width="stretch"):
                    if ui.guard(dm.answer_swap, _user(), r["id"], False, ok=f"Đã từ chối. {r['from_staff']} đã nhận thông báo."):
                        st.rerun()
                if b.button("Đồng ý", key=f"py_{r['id']}", type="primary", width="stretch"):
                    if ui.guard(dm.answer_swap, _user(), r["id"], True, ok="Đã đồng ý. Yêu cầu chuyển sang người xếp lịch duyệt."):
                        st.rerun()


def _tab_prefs(me: str) -> None:
    """Nguyện vọng ca: gửi cho kỳ còn Nháp; sau khi chốt thì xem nguyện vọng nào được đáp ứng."""
    st.info("Nguyện vọng **không phải đơn nghỉ**: máy cố xếp theo khi xếp lịch, nhưng không bảo đảm, vì quy tắc "
            "của khoa (đủ người mỗi tua, Lead, cọc…) luôn được ưu tiên. Cần chắc chắn được nghỉ thì gửi ở tab “Xin nghỉ”.")
    t = dm.today()
    ps = sorted((p for p in dm.periods(_dept()) if p.end > t), key=lambda p: p.start)
    if not ps:
        st.info("Chưa có kỳ lịch nào sắp tới. Chờ người xếp lịch tạo kỳ mới rồi gửi nguyện vọng.")
        return
    first_draft = next((i for i, p in enumerate(ps) if not p.locked), 0)
    pid = st.selectbox("Kỳ", [p.id for p in ps], index=first_draft, key="pf_pid",
                       format_func=lambda i: next(f"{p.label} · {p.start:%d/%m} – {p.end:%d/%m} · "
                                                  f"{'Đã chốt' if p.locked else 'Nháp, đang nhận nguyện vọng'}"
                                                  for p in ps if p.id == i))
    p = dm.period(pid)
    mine = dm.prefs(_dept(), me, p)
    limit = dm.pref_limit(_dept())
    if not p.locked:
        days = [d for d in ui.days_between(max(p.start, t + timedelta(days=1)), p.end)]
        st.caption(f"Đã gửi **{len(mine)}/{limit}** nguyện vọng cho kỳ này. Gửi lại cùng một ngày thì nguyện vọng cũ được thay.")
        if days:
            with st.form("pref_form", clear_on_submit=True):
                a, b = st.columns(2)
                day = a.selectbox("Ngày", days, format_func=ui.date_label)
                kind = b.selectbox("Nguyện vọng", list(pf.KINDS), format_func=pf.KINDS.get)
                note = st.text_input("Ghi chú (không bắt buộc)", placeholder="vd. Đưa con đi tiêm")
                if st.form_submit_button("Gửi nguyện vọng", type="primary", width="stretch"):
                    if ui.guard(dm.submit_pref, _user(), _dept(), me, day, kind, note,
                                ok=f"Đã gửi nguyện vọng “{pf.KINDS[kind]}” ngày {ui.date_label(day)}."):
                        st.rerun()
    else:
        st.caption("Kỳ này đã chốt: không gửi hoặc rút nguyện vọng được nữa. Dưới đây là kết quả.")
    st.subheader("Nguyện vọng của tôi")
    if not mine:
        st.info("Bạn chưa gửi nguyện vọng nào cho kỳ này.")
        return
    doc = dm.load_doc(p.id) if p.locked else None
    for r in mine:
        with st.container(border=True):
            a, b = st.columns([4, 1], vertical_alignment="center")
            if doc is not None:
                code = doc.grid.get((me, p.idx(r["day_d"])))
                tag = ui.pill("Được đáp ứng", "lock") if pf.met(r["kind"], code) else ui.pill("Chưa đáp ứng", "no")
                got = f" · Lịch đã chốt: {ui.chip(code) if code else 'nghỉ'}"
            else:
                tag, got = ui.pill("Chờ xếp lịch", "wait"), ""
            a.html(f"<b>{ui.date_label(r['day_d'])} · {pf.KINDS.get(r['kind'], r['kind'])}</b> {tag}"
                   f"<div class='sc-sub'>{('Ghi chú: ' + ui.escape(r['note'])) if r['note'] else ''}{got}</div>")
            if not p.locked and b.button("Rút", key=f"pfw_{r['id']}", width="stretch"):
                if ui.guard(dm.withdraw_pref, _user(), r["id"], ok="Đã rút nguyện vọng."):
                    st.rerun()


# ============================== 3. Lịch cả khoa ==============================

def page_team() -> None:
    st.title("Lịch cả khoa")
    st.caption("Lịch đã chốt, chỉ xem. Dòng của bạn tô vàng.")
    p = _period_select("team_pid")
    if p is None:
        return
    draft = next((x for x in dm.periods(_dept()) if not x.locked), None)
    if draft:
        st.caption(f"{draft.label} chưa chốt. Lịch sẽ hiện ở đây sau khi người xếp lịch chốt.")
    ui.legend(extra="<span>✎ đổi sau chốt</span>")
    ui.html(ui.roster_html(dm.load_doc(p.id), me=_staff(), adjusted=dm.adjusted(p.id), past_before=dm.today()))
    st.caption("Trên điện thoại: vuốt ngang trong bảng để xem các ngày khác.")


# ============================== 4. Giờ của tôi ==============================

def page_my_hours() -> None:
    st.title("Giờ, phép của tôi")
    if not _need_staff_code():
        return
    me = _staff()
    bal = dm.leave_balance(_dept(), me)
    calls = dm.call_in_counts(_dept(), dm.today().year).get(me, 0)
    _, ot = dm.overtime(_dept())
    vals = ot.get(me, [])
    last = vals[-1] if vals else None
    ui.kpis([
        (f"Số dư giờ thừa {ui.assume()}", f"{last.end:+d}h" if last else "–",
         f"cuối {last.period.label}. Dương: được nghỉ bù; âm: còn nợ giờ." if last else "chưa có kỳ đã chốt", ""),
        (f"Phép năm {bal['year']} còn lại {ui.assume()}", f"{bal['left']}/{bal['total']}",
         f"đã dùng hoặc đã xếp {bal['used']} ngày" + (f", chờ duyệt {bal['pending']}" if bal["pending"] else ""),
         "warn" if bal["left"] < 0 else ""),
        (f"CN bị gọi vào năm {dm.today().year}", str(calls), "số lần trực CN bị gọi vào làm N", ""),
        ("Quá hạn nghỉ bù", f"{last.overdue}h" if last and last.overdue else "0h",
         f"giờ thừa năm {last.overdue_year} chưa nghỉ" if last and last.overdue else "không có", "warn"
         if last and last.overdue else ""),
    ])
    st.caption(f"Phép năm: {bal['why']}.")
    if not vals:
        st.info("Chưa có kỳ nào được chốt có tên bạn.")
        return
    df = pd.DataFrame([{"Kỳ": r.period.label, "Số dư đầu": f"{r.start:+d}h", "Giờ tính": r.hours,
                        "Nghỉ bù (NB)": r.nb, "Định mức": r.quota, "Thừa / thiếu": f"{r.delta:+d}h",
                        "Điều chỉnh": f"{r.adjust:+d}h" if r.adjust else "", "Số dư cuối": f"{r.end:+d}h"} for r in vals])
    st.line_chart(pd.DataFrame({"Số dư (giờ)": [r.end for r in vals]}, index=[r.period.label for r in vals]))
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption("Thừa / thiếu của kỳ = giờ tính − giờ nghỉ bù (NB) − định mức. Số dư cuối kỳ = số dư đầu kỳ + thừa / thiếu "
               "+ điều chỉnh của người xếp lịch. Chỉ tính các kỳ đã chốt. Khoa chưa xác nhận cách tính.")
