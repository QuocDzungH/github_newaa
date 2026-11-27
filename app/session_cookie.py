"""Giữ đăng nhập khi tải lại trang (F5) mà không cần thêm thư viện.

Sau khi đăng nhập, trình duyệt giữ một mã phiên ngẫu nhiên trong cookie `sc04_session` (chỉ gửi về chính
trang này, SameSite=Strict, hết hạn cùng phiên). Khi tải lại trang, Streamlit đọc cookie đó (st.context.cookies)
và app tìm phiên trong CSDL (CSDL chỉ lưu mã băm). Đăng xuất, đổi mật khẩu, quản trị tắt tài khoản thì phiên bị
xóa trong CSDL nên cookie cũ không dùng lại được.

Cookie đặt bằng JavaScript (không đặt được HttpOnly). App chỉ chạy trên máy này và không hiện nội dung lạ,
nên chấp nhận được cho bản dùng thử; bản thật dùng SSO của bệnh viện.
"""
from __future__ import annotations

import re
from datetime import datetime

import streamlit as st

COOKIE = "sc04_session"
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]{20,100}$")
_JS = """
export default function ({ data }) {
  if (!data || !data.name) return;
  if (data.op === "set" && data.value) {
    const exp = new Date(data.expires_ms).toUTCString();
    document.cookie = `${data.name}=${data.value}; path=/; expires=${exp}; SameSite=Strict`;
  } else if (data.op === "clear") {
    document.cookie = `${data.name}=; path=/; max-age=0; SameSite=Strict`;
  }
}
"""
_component = st.components.v2.component("sc04_session_cookie", js=_JS, css=":host{display:none}")


def read() -> str | None:
    """Mã phiên trong cookie gửi lên khi mở trang (None nếu không có hoặc sai dạng)."""
    try:
        v = st.context.cookies.get(COOKIE)
    except Exception:                    # chạy ngoài trình duyệt (kiểm thử): không có cookie
        return None
    return v if isinstance(v, str) and _TOKEN_RE.match(v) else None


def remember(token: str, expires: datetime) -> None:
    """Đặt cookie (gọi ở mỗi lần vẽ trang khi đã đăng nhập; dữ liệu không đổi nên trình duyệt chỉ chạy một lần)."""
    _component(key="sc04_session_cookie", height="content",
               data={"op": "set", "name": COOKIE, "value": token, "expires_ms": int(expires.timestamp() * 1000)})


def forget() -> None:
    """Xóa cookie (trang đăng nhập)."""
    _component(key="sc04_session_cookie", height="content", data={"op": "clear", "name": COOKIE})
