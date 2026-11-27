"""Các trang quản trị: khoa, tài khoản, gán vai trò, sao lưu dữ liệu."""
from __future__ import annotations

from datetime import datetime
from functools import partial

import pandas as pd
import streamlit as st

from app import domain as dm
from app import service as svc
from app import ui

RESET_WORD = "DAT LAI"


def _user() -> str:
    return st.session_state["user"]


def _rs_label(r: dict) -> str:
    return f"{r['name']} (v{r['version']})" + (" · mẫu" if r["template"] else " · giả lập" if r["simulated"] else "")


def page_depts() -> None:
    st.title("Các khoa trong bệnh viện")
    st.caption("Tình hình lịch trực của mọi khoa. Mỗi khoa có bộ quy tắc riêng; khoa chưa khảo sát dùng bộ "
               "giả lập hoặc bộ mẫu cho đến khi phỏng vấn xong.")
    ds = dm.depts()
    info = {d["id"]: (dm.dept_ruleset(d["id"]), dm.dept_overview(d["id"])) for d in ds}
    q = st.text_input("Tìm khoa", placeholder="Gõ một phần tên khoa", key="dept_q") if len(ds) > 6 else ""
    shown = [d for d in ds if q.strip().lower() in d["label"].lower()]
    n_cur = sum(1 for d in ds if info[d["id"]][1]["current"] is not None)
    n_tpl = sum(1 for d in ds if info[d["id"]][0]["unconfirmed"])
    n_wait = sum(o["pending"] for _, o in info.values())
    n_khoa = len({d["khoa"] for d in ds})
    ui.kpis([("Số khoa", str(n_khoa), f"{len(ds)} lịch theo chức danh", ""),
             ("Có lịch kỳ hiện tại", f"{n_cur}/{len(ds)}", "lịch đã có kỳ chứa hôm nay", ""),
             ("Quy tắc chưa xác nhận", str(n_tpl), "bộ giả lập hoặc mẫu, lịch chỉ để thử", "warn" if n_tpl else ""),
             ("Yêu cầu đang chờ duyệt", str(n_wait), "nghỉ và đổi ca, cả bệnh viện", "")])

    def period_text(p) -> str:
        return f"{p.label} · {'Đã chốt' if p.locked else 'Nháp'}" if p else "Chưa có"

    st.dataframe(pd.DataFrame([{
        "Khoa": d["khoa"],
        "Chức danh": d["cd_label"],
        "Bộ quy tắc": _rs_label(info[d["id"]][0]),
        "Kỳ hiện tại": period_text(info[d["id"]][1]["current"]),
        "Kỳ sau": period_text(info[d["id"]][1]["next"]),
        "Người xếp lịch": info[d["id"]][1]["xep"],
        "Người xem": info[d["id"]][1]["xem"],
        "Chờ duyệt": info[d["id"]][1]["pending"],
    } for d in shown]), hide_index=True, width="stretch")
    if not shown:
        st.info("Không có khoa nào khớp. Xóa ô tìm kiếm để xem tất cả.")
    no_xep = [d["label"] for d in ds if info[d["id"]][1]["xep"] == 0]
    if no_xep:
        st.warning("Chưa có người xếp lịch: " + ", ".join(no_xep) + ". Gán vai trò XEP_LICH ở trang “Gán vai trò”.")

    rss = svc.rulesets()
    labels = {r["id"]: _rs_label(r) for r in rss}
    a, b = st.columns(2)
    with a.form("dept_form", clear_on_submit=True, border=True):
        st.subheader("Thêm khoa")
        name = st.text_input("Tên khoa", placeholder="vd. Khoa Mắt (giả lập)")
        cd = st.selectbox("Chức danh của lịch", list(dm.CHUC_DANH), index=0, format_func=dm.CHUC_DANH.get,
                          help="Mỗi khoa có thể có lịch riêng cho Bác sĩ, Điều dưỡng, Dược sĩ. Thêm từng lịch một.")
        ids = list(labels)
        rid = st.selectbox("Bộ quy tắc", ids, format_func=labels.get,
                           index=next((i for i, r in enumerate(rss) if r["template"]), 0))
        if st.form_submit_button("Thêm khoa", type="primary"):
            if ui.guard(dm.add_dept, _user(), name, rid, cd,
                        ok=f"Đã thêm {name} · {dm.CHUC_DANH[cd]}. Gán người xếp lịch ở trang “Gán vai trò”."):
                st.rerun()
    with b.form("dept_rs_form", border=True):
        st.subheader("Đổi bộ quy tắc của khoa")
        names = {d["id"]: d["label"] for d in ds}
        did = st.selectbox("Khoa", list(names), format_func=names.get)
        rid2 = st.selectbox("Bộ quy tắc mới", list(labels), format_func=labels.get, key="rs_new")
        st.caption("Áp dụng cho mọi kỳ của khoa, kể cả khi kiểm tra kỳ đã chốt. Nên đổi trước khi xếp kỳ mới.")
        if st.form_submit_button("Đổi bộ quy tắc"):
            if ui.guard(dm.set_dept_ruleset, _user(), did, rid2, ok=f"Đã đổi bộ quy tắc của {names.get(did)}."):
                st.rerun()
    with st.expander("Các bộ quy tắc có trong hệ thống"):
        for r in rss:
            used = [d["label"] for d in ds if info[d["id"]][0]["id"] == r["id"]]
            st.markdown(f"**{_rs_label(r)}** · file `rulesets/{r['id']}.json`  \n{r['status'] or '–'}  \n"
                        f"Đang dùng: {', '.join(used) if used else 'chưa khoa nào'}")
            for line in r["diff"]:
                st.markdown(f"- {line}")
        st.caption("Thêm bộ quy tắc cho khoa mới: sao chép file mẫu trong thư mục rulesets/, sửa theo kết quả "
                   "phỏng vấn khoa, rồi chọn ở ô “Đổi bộ quy tắc”.")


def page_accounts() -> None:
    st.title("Tài khoản")
    shown = st.session_state.get("shown_pw")
    if shown:
        with st.container(border=True):
            st.markdown(f":orange[**Mật khẩu của {shown[0]} (chỉ hiện một lần)**]")
            st.code(shown[1], language=None)
            st.caption("Đưa mật khẩu này cho người dùng ngay. Đóng hộp này thì không xem lại được; "
                       "nếu mất, bấm “Đặt lại mật khẩu”.")
            if st.button("Đã đưa mật khẩu, đóng", type="primary"):
                st.session_state.pop("shown_pw", None)
                st.rerun()
    with st.form("acc_form", clear_on_submit=True, border=True):
        st.subheader("Tạo tài khoản")
        a, b = st.columns(2)
        u = a.text_input("Tên đăng nhập", placeholder="vd. nv13.demo")
        n = b.text_input("Tên hiển thị", placeholder="vd. Điều dưỡng NV13 (giả lập)")
        if st.form_submit_button("Tạo tài khoản", type="primary"):
            pw = ui.guard(dm.create_account, _user(), u, n)
            if pw:
                st.session_state["shown_pw"] = (u.strip().lower(), pw)
                st.session_state["vt_user"] = u.strip().lower()
                ui.flash("ok", f"Đã tạo {u}. Gán khoa và vai trò ở trang “Gán vai trò”.")
                st.rerun()
    st.subheader("Danh sách")
    ds = {d["id"]: d["label"] for d in dm.depts()}
    for a in dm.accounts():
        roles = "Quản trị" if a["is_admin"] else ", ".join(f"{ds.get(x['dept'], x['dept'])} · {x['role']}"
                                                         for x in dm.assignments(a["username"])) or "–"
        state = ("Đã tắt", "draft") if not a["active"] else (("Bị khóa", "no") if a["locked"] else ("Đang bật", "lock"))
        c = st.columns([1.6, 2.4, 2.6, 1, 1, 1.4, 0.9], vertical_alignment="center")
        c[0].write(a["username"])
        c[1].write(a["display"])
        c[2].write(roles)
        c[3].html(ui.pill(*state))
        if a["locked"] and c[4].button("Mở khóa", key=f"ul_{a['username']}"):
            if ui.guard(dm.unlock_account, _user(), a["username"], ok=f"Đã mở khóa {a['username']}."):
                st.rerun()
        if not a["is_admin"]:
            if c[5].button("Đặt lại mật khẩu", key=f"rp_{a['username']}"):
                pw = ui.guard(dm.reset_password, _user(), a["username"])
                if pw:
                    st.session_state["shown_pw"] = (a["username"], pw)
                    st.rerun()
            if c[6].button("Tắt" if a["active"] else "Bật", key=f"tg_{a['username']}"):
                msg = f"Đã tắt {a['username']}. Người này không đăng nhập được nữa." if a["active"] else f"Đã bật {a['username']}."
                if ui.guard(dm.set_active, _user(), a["username"], not a["active"], ok=msg):
                    st.rerun()


@st.dialog("Đổi vai trò?")
def _confirm_role(u: str, d: str, role: str, staff: str, old: dict) -> None:
    st.write(f"{u} đang là **{old['role']}**{' (mã ' + old['staff'] + ')' if old['staff'] else ''} ở "
             f"{dm.dept(d)['label']}. Đổi thành **{role}**{' (mã ' + staff + ')' if staff else ''}?")
    if st.button("Đổi vai trò", type="primary"):
        if ui.guard(dm.assign, _user(), u, d, role, staff, ok=f"Đã đổi vai trò của {u} thành {role}."):
            st.rerun()


@st.dialog("Bỏ khỏi khoa?")
def _confirm_unassign(u: str, d: str) -> None:
    st.write(f"{u} sẽ không vào được {dm.dept(d)['label']} nữa.")
    if st.button("Bỏ khỏi khoa", type="primary"):
        if ui.guard(dm.unassign, _user(), u, d, ok="Đã bỏ khỏi khoa."):
            st.rerun()


def page_roles() -> None:
    st.title("Gán vai trò")
    st.caption("Một người có thể có vai trò ở nhiều khoa. Vai trò tính riêng cho từng khoa.")
    accs = [a["username"] for a in dm.accounts() if not a["is_admin"]]
    ds = dm.depts()
    with st.container(border=True):
        c = st.columns(4)
        pre = st.session_state.get("vt_user")
        u = c[0].selectbox("Tài khoản", accs, index=accs.index(pre) if pre in accs else 0, key="vt_u")
        d = c[1].selectbox("Khoa", [x["id"] for x in ds], format_func=lambda i: dm.dept(i)["label"], key="vt_d")
        role = c[2].selectbox("Vai trò", list(dm.ROLES), key="vt_r")
        taken = {a["staff"] for a in dm.assignments() if a["dept"] == d and a["username"] != u and a["staff"]}
        ps = dm.periods(d)
        codes = [r.code for r in dm.load_doc(ps[0].id).raw.rows] if ps else []
        opts = [""] + [x for x in codes if x not in taken]
        old = dm.assignment(u, d)
        staff = c[3].selectbox("Mã NV trong lịch", opts, key="vt_s",
                               index=opts.index(old["staff"]) if old and old["staff"] in opts else 0,
                               format_func=lambda x: x or "– Không có –")
        st.caption("Mã đã gán cho người khác trong cùng khoa không hiện trong danh sách.")
        if st.button("Gán", type="primary"):
            if old and (old["role"] != role or old["staff"] != staff):
                _confirm_role(u, d, role, staff, old)
            elif old:
                st.info(f"{u} đã có vai trò {role} ở {dm.dept(d)['label']}. Không có gì thay đổi.")
            elif ui.guard(dm.assign, _user(), u, d, role, staff, ok=f"Đã gán {u} vào {dm.dept(d)['label']} với vai trò {role}."):
                st.rerun()
    names = {x["id"]: x["label"] for x in ds}
    for a in dm.assignments():
        c = st.columns([2, 2, 1.4, 1.2, 1.4], vertical_alignment="center")
        c[0].write(a["username"])
        c[1].write(names.get(a["dept"], a["dept"]))
        c[2].write(a["role"])
        c[3].write(a["staff"] or "–")
        if c[4].button("Bỏ khỏi khoa", key=f"ua_{a['username']}_{a['dept']}"):
            _confirm_unassign(a["username"], a["dept"])


def _logout_all(info: str) -> None:
    """Sau khi khôi phục / đặt lại, mọi phiên cũ bị xóa: đưa quản trị về trang đăng nhập với thông báo."""
    ss = st.session_state
    for k in list(ss.keys()):
        del ss[k]
    ss["login_info"] = info
    st.rerun()


def page_data() -> None:
    st.title("Sao lưu dữ liệu")
    st.caption("Toàn bộ dữ liệu của app (khoa, tài khoản, kỳ lịch, yêu cầu, nhật ký) nằm trong một file CSDL trên máy này: "
               f"`{dm.store.db_path()}`. Chỉ dữ liệu giả lập; không đưa file này lên GitHub hay dịch vụ ngoài.")
    with st.container(border=True):
        st.subheader("Tải file sao lưu")
        st.caption("Nên tải trước và sau mỗi buổi thử với người dùng. File .db mở lại được bằng nút “Khôi phục” bên dưới.")
        st.download_button("⬇️ Tải file sao lưu (.db)", data=partial(dm.backup_db, st.session_state["user"]),
                           file_name=f"sc04_sao_luu_{datetime.now():%Y%m%d_%H%M}.db", mime="application/octet-stream",
                           on_click="ignore", type="primary")
    with st.container(border=True):
        st.subheader("Khôi phục từ file sao lưu")
        st.warning("Khôi phục **thay toàn bộ** dữ liệu hiện tại bằng dữ liệu trong file. Máy tự sao lưu dữ liệu hiện tại "
                   "trước (xem danh sách bên dưới). Mọi người, kể cả bạn, phải đăng nhập lại.")
        up = st.file_uploader("File sao lưu (.db, tối đa 5 MB)", type=["db"], key="restore_file")
        ok = st.checkbox("Tôi hiểu dữ liệu hiện tại sẽ được thay bằng file này.", key="restore_ok")
        if st.button("Khôi phục", disabled=up is None or not ok):
            if ui.guard(dm.restore_db, st.session_state["user"], up.getvalue()):
                _logout_all("Đã khôi phục dữ liệu từ file sao lưu. Đăng nhập lại.")
    with st.container(border=True):
        st.subheader("Đặt lại dữ liệu demo")
        st.caption("Xóa toàn bộ dữ liệu, tạo lại khoa, tài khoản demo (mật khẩu “demo”) và các kỳ lịch giả lập như lúc "
                   "mới cài. Máy tự sao lưu dữ liệu hiện tại trước. Mất khoảng 20–30 giây.")
        word = st.text_input(f"Gõ {RESET_WORD} để xác nhận", key="reset_word")
        if st.button("Đặt lại dữ liệu demo", disabled=word.strip().upper() != RESET_WORD):
            with st.spinner("Đang tạo lại dữ liệu giả lập (xếp 2 kỳ lịch)…"):
                done = ui.guard(dm.reset_demo, st.session_state["user"])
            if done:
                _logout_all("Đã đặt lại dữ liệu demo. Đăng nhập lại (mật khẩu “demo”).")
    with st.expander("Bản tự sao lưu trước khi khôi phục / đặt lại"):
        files = dm.auto_backups(st.session_state["user"])
        if not files:
            st.caption("Chưa có bản nào.")
        for f in files:
            a, b = st.columns([4, 1.4], vertical_alignment="center")
            a.write(f"{f['name']} · {f['at']:%d/%m/%Y %H:%M} · {f['size'] // 1024} KB")
            b.download_button("⬇️ Tải", data=partial(dm.auto_backup_bytes, st.session_state["user"], f["name"]),
                              file_name=f["name"], key=f"bk_{f['name']}", on_click="ignore", width="stretch")
        st.caption(f"Giữ {dm.store.BACKUP_KEEP} bản mới nhất trong `{dm.store.backup_dir()}`.")
