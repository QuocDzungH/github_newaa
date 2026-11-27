"""Trang "Tài khoản của tôi": đổi mật khẩu, đăng xuất khỏi các nơi khác. Dùng cho mọi vai trò."""
from __future__ import annotations

import streamlit as st

from app import domain as dm
from app import ui


def page_me() -> None:
    ss = st.session_state
    st.title("Tài khoản của tôi")
    acc = dm.account(ss["user"])
    st.caption(f"{acc['display']} · tên đăng nhập **{acc['username']}**"
               + (f" · phiên hết hạn lúc {ss['expires']:%H:%M}" if ss.get("expires") else ""))
    with st.form("pw_form", clear_on_submit=True, border=True):
        st.subheader("Đổi mật khẩu")
        old = st.text_input("Mật khẩu hiện tại", type="password", autocomplete="current-password")
        new = st.text_input("Mật khẩu mới", type="password", autocomplete="new-password",
                            help=f"Ít nhất {dm.MIN_PASSWORD} ký tự, không chứa tên đăng nhập, khác mật khẩu hiện tại.")
        new2 = st.text_input("Nhập lại mật khẩu mới", type="password", autocomplete="new-password")
        if st.form_submit_button("Đổi mật khẩu", type="primary"):
            if new != new2:
                st.error("⛔ Hai lần nhập mật khẩu mới chưa giống nhau. Nhập lại.")
            elif ui.guard(dm.change_password, ss["user"], old, new, keep_token=ss.get("token"),
                          ok="Đã đổi mật khẩu. Các nơi khác đang đăng nhập tài khoản này đã bị đăng xuất."):
                st.rerun()
    st.caption("Bản dùng thử: tài khoản demo dùng chung mật khẩu “demo”. Đổi mật khẩu trước buổi thử nếu dùng chung máy.")
    with st.container(border=True):
        st.subheader("Đăng xuất khỏi các nơi khác")
        st.caption("Dùng khi bạn đã đăng nhập ở máy hoặc trình duyệt khác và quên đăng xuất. Phiên đang dùng ở đây vẫn giữ.")
        if st.button("Đăng xuất các nơi khác"):
            n = dm.revoke_sessions(ss["user"], except_token=ss.get("token"))
            ui.flash("ok", f"Đã đăng xuất {n} nơi khác." if n else "Không có nơi nào khác đang đăng nhập.")
            st.rerun()
