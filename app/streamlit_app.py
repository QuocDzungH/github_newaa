"""Ứng dụng Xếp lịch trực cho mọi khoa: đăng nhập → chọn khoa → menu theo vai trò; mỗi khoa một bộ quy tắc.

- XEP_LICH (Trưởng khoa, Điều dưỡng trưởng): kỳ lịch, xếp / sửa, điều chỉnh sau chốt, duyệt nghỉ, giờ thừa,
  nhân sự, Excel, điều kiện xếp lịch (cả ngày lễ, ngày sự kiện).
- XEM (điều dưỡng, bác sĩ): lịch của tôi, yêu cầu của tôi, lịch cả khoa, giờ của tôi.
- Quản trị: tổng quan các khoa (bộ quy tắc, kỳ lịch, việc chờ), tài khoản, gán vai trò, sao lưu dữ liệu.
- Mọi người: tài khoản của tôi (đổi mật khẩu).

Chạy:  ./app/run.sh   hoặc   app\\run.bat
(chỉ mở trên máy này ở 127.0.0.1, nền trắng, không gửi thống kê sử dụng).
Đăng nhập chỉ ở mức demo; bản thật dùng SSO. Dữ liệu lưu ở data/local/sc04.db.
Tải lại trang (F5) không bị đăng xuất: xem app/session_cookie.py.
Đặt SC04_HIDE_DEMO_LOGIN=1 để ẩn nút đăng nhập nhanh và danh sách tài khoản demo (buổi thử với người dùng).
"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from app import domain as dm  # noqa: E402
from app import pages_account, pages_admin, pages_xem, pages_xep, ui  # noqa: E402
from app import session_cookie as cookie  # noqa: E402

SHOW_DEMO = os.environ.get("SC04_HIDE_DEMO_LOGIN", "").strip().lower() not in ("1", "true", "yes", "co", "có")

st.set_page_config(page_title="Xếp lịch trực", page_icon="🗓️", layout="wide")
ui.inject_css()

if dm.store.is_empty():
    with st.spinner("Đang tạo dữ liệu giả lập lần đầu (xếp 2 kỳ lịch, khoảng 20–30 giây)…"):
        dm.ensure_seeded()
else:
    dm.ensure_seeded()          # bổ sung khoa giả lập mới cho dữ liệu demo tạo từ bản cũ

ss = st.session_state
KEEP_PREFIX = "xep_"          # phần đang sửa trên bảng lịch (chưa lưu): giữ khi hết phiên


def logout(keep_edits: bool = False, msg: str | None = None, info: str | None = None) -> None:
    """Đăng xuất: xóa phiên trong CSDL và trạng thái màn hình.
    keep_edits: giữ các ô đang sửa chưa lưu, trả lại khi chính người đó đăng nhập lại (hết phiên giữa chừng)."""
    who = ss.get("user")
    kept = {k: v for k, v in ss.items() if keep_edits and str(k).startswith(KEEP_PREFIX)}
    dm.end_session(ss.get("token"))
    for k in list(ss.keys()):
        del ss[k]
    if kept:
        ss.update(kept)
        ss["_kept_for"] = who
    if msg:
        ss["login_msg"] = msg
    if info:
        ss["login_info"] = info


def start_session(acc: dict, token: str, expires: datetime, dept: str | None = None) -> None:
    if ss.get("_kept_for") not in (None, acc["username"]):       # ô đang sửa của người khác: bỏ
        for k in [k for k in ss.keys() if str(k).startswith(KEEP_PREFIX)]:
            del ss[k]
    ss.pop("_kept_for", None)
    ss["user"] = acc["username"]
    ss["token"] = token
    ss["expires"] = expires
    ss["admin"] = bool(acc["is_admin"])
    asg = dm.assignments(acc["username"])
    if dept and not acc["is_admin"] and dm.assignment(acc["username"], dept):
        ss["dept"] = dept
    elif not acc["is_admin"] and len(asg) == 1:
        ss["dept"] = asg[0]["dept"]


def restore_from_cookie() -> None:
    """Tải lại trang (F5): dùng lại phiên đăng nhập còn hiệu lực lưu trong cookie của trình duyệt."""
    if "user" in ss or ss.get("_no_restore"):
        return
    ss["_no_restore"] = True                 # chỉ thử một lần mỗi phiên trình duyệt
    token = cookie.read()
    info = dm.session_info(token)
    if info is not None:
        start_session(dm.account(info["username"]), token, info["expires"], info["dept"])


def session_ok() -> bool:
    if "user" not in ss:
        return False
    acc = dm.account(ss["user"])
    if acc is None or not acc["active"] or acc["locked"]:
        logout(msg="Tài khoản không còn dùng được. Nhờ quản trị kiểm tra.")
        return False
    if datetime.now() > ss["expires"]:
        logout(keep_edits=True, msg="Phiên đăng nhập đã hết. Đăng nhập lại; các ô bạn đang sửa (chưa lưu) vẫn còn.")
        return False
    if dm.session_info(ss.get("token")) is None:
        logout(msg="Bạn đã được đăng xuất: mật khẩu vừa đổi, đăng xuất ở nơi khác, hoặc dữ liệu vừa được khôi phục. "
                   "Đăng nhập lại.")
        return False
    return True


# ============================== Đăng nhập ==============================

def page_login() -> None:
    st.title("🗓️ Xếp lịch trực")
    st.caption("Đăng nhập để xem và xếp lịch của khoa.")
    st.info("Bản demo, chỉ dùng tài khoản giả lập. Bản thật đăng nhập bằng tài khoản bệnh viện (SSO).")
    if ss.get("login_info"):
        st.success("✅ " + ss["login_info"])
    if ss.get("login_msg"):
        st.error("⛔ " + ss["login_msg"])
    with st.form("login", border=True):
        u = st.text_input("Tên đăng nhập", placeholder="vd. nv3.demo", autocomplete="username")
        p = st.text_input("Mật khẩu", type="password", autocomplete="current-password")
        if st.form_submit_button("Đăng nhập", type="primary", width="stretch"):
            _do_login(u, p)
    if not SHOW_DEMO:
        return
    st.subheader("Dùng thử bản demo")
    st.caption("Chọn vai trò để vào nhanh, không cần gõ mật khẩu.")
    xep, nv = st.columns(2)
    with xep.container(border=True):
        st.markdown("#### 🗓️ Xếp lịch")
        st.caption("Tạo kỳ, cho máy xếp, sửa và chốt lịch. Bước sau: chọn khoa, rồi chọn lịch Điều dưỡng, "
                   "Bác sĩ (hoặc Dược sĩ với Khoa Dược).")
        if st.button("Vào với vai trò xếp lịch", key="q_xep", type="primary", width="stretch"):
            _do_login(dm.DEMO_SCHEDULER, dm.DEMO_PASSWORD)
    with nv.container(border=True):
        st.markdown("#### 🩺 Nhân viên y tế")
        st.caption("Xem lịch của tôi, xin nghỉ, đổi ca, gửi nguyện vọng. Chọn một người:")
        groups: dict[str, list[tuple[str, str]]] = {}
        for u, label, group in dm.DEMO_STAFF:
            groups.setdefault(group, []).append((u, label))
        for group, people in groups.items():
            st.caption(group)
            for col, (u, label) in zip(st.columns(4), people):
                if col.button(label, key=f"q_{u}", width="stretch"):
                    _do_login(u, dm.DEMO_PASSWORD)
    if st.button("Đăng nhập quản trị (demo)", key="q_admin.demo", type="tertiary"):
        _do_login("admin.demo", dm.DEMO_PASSWORD)
    with st.expander("Tài khoản demo khác (gõ tên ở trên, mật khẩu `demo`)"):
        st.caption("ddt.demo (Điều dưỡng trưởng: Khoa Sản, xem Khoa Nhi, Khoa Dược) · ddk.demo (Điều dưỡng trưởng "
                   "khối: Nội, Ngoại, Hồi sức tích cực, Cấp cứu, Khám bệnh) · tk.demo (Trưởng khoa Sản) · "
                   "bs.demo (Bác sĩ trưởng: Khoa Sản, Khoa Nội, Khoa Khám bệnh) · ds.demo (Trưởng khoa Dược).")


def _do_login(u: str, p: str) -> None:
    acc, err = dm.login(u, p)
    if err:
        ss["login_msg"] = err
        ss.pop("login_info", None)
        st.rerun()
    ss.pop("login_msg", None)
    ss.pop("login_info", None)
    token, expires = dm.new_session(acc["username"])
    start_session(acc, token, expires)
    st.rerun()


# ============================== Chọn khoa ==============================

ROLE_LABEL = {dm.XEP: "Xếp lịch", dm.XEM: "Xem"}


def _pending(dept_id: str) -> int:
    """Việc đang chờ người xếp lịch của một lịch: đổi ca chờ duyệt và yêu cầu nghỉ chờ duyệt."""
    return len(dm.swaps(dept_id, status="wait_mgr")) + len(dm.leaves(dept_id, status="pending"))


def _unit_card(col, a: dict, title: str, button: str) -> None:
    """Thẻ một đơn vị lịch (khoa + chức danh) mà người dùng có vai trò."""
    d = dm.dept(a["dept"])
    rs = dm.dept_ruleset(d["id"])
    with col.container(border=True):
        st.subheader(title)
        st.html(ui.pill(ROLE_LABEL.get(a["role"], a["role"]), "info" if a["role"] == dm.XEP else "draft")
                + (" " + ui.pill("Quy tắc mẫu" if rs["template"] else "Quy tắc giả lập", "wait")
                   if rs["unconfirmed"] else ""))
        st.caption(f"Mã trong lịch: **{a['staff'] or '–'}**")
        cur = dm.period_of_day(d["id"], dm.today())
        st.caption("Kỳ hiện tại: " + (f"**{cur.label}** · {'Đã chốt' if cur.locked else 'Nháp'}" if cur else "chưa có"))
        if a["role"] == dm.XEP and dm.periods(d["id"]):
            st.caption(f"{len(dm.swaps(d['id'], status='wait_mgr'))} đổi ca, "
                       f"{len(dm.leaves(d['id'], status='pending'))} yêu cầu nghỉ đang chờ bạn")
        if st.button(button, key=f"enter_{a['dept']}", type="primary" if a["role"] == dm.XEP else "secondary",
                     width="stretch"):
            ss["dept"] = a["dept"]
            st.rerun()


def _no_access_card(col, d: dict) -> None:
    """Thẻ lịch của khoa mà người dùng chưa được gán: hiện mờ, không vào được."""
    with col.container(border=True):
        st.subheader(d["cd_label"])
        st.html(ui.pill("Chưa có quyền", "draft"))
        st.caption("Bạn chưa được gán vào lịch này. Nhờ quản trị gán vai trò ở trang “Gán vai trò”.")
        st.button("Chưa có quyền", key=f"noaccess_{d['id']}", disabled=True, width="stretch")


def page_choose() -> None:
    """Bước 1: chọn khoa. Bước 2: chọn lịch theo chức danh (Điều dưỡng, Bác sĩ; Dược sĩ với Khoa Dược).
    Bước 2 luôn hiện mọi lịch của khoa; lịch chưa được gán thì hiện mờ."""
    asg = dm.assignments(ss["user"])
    if not asg:
        st.title("Chọn khoa để làm việc")
        st.info("Tài khoản chưa được gán vào khoa nào. Nhờ quản trị gán khoa và vai trò.")
        if st.button("Đăng xuất"):
            logout()
            st.rerun()
        return
    mine = {a["dept"]: a for a in asg}
    units_of: dict[str, list[dict]] = {}
    for a in asg:
        khoa = dm.dept(a["dept"])["khoa"]
        if khoa not in units_of:
            units_of[khoa] = dm.units_of_khoa(khoa)          # theo thứ tự Điều dưỡng, Bác sĩ, Dược sĩ
    pick = ss.get("khoa_pick")
    if pick in units_of:
        st.title(pick)
        st.caption("Bước 2/2 · Chọn lịch. Mỗi chức danh có lịch và quy tắc riêng.")
        units = units_of[pick]
        for col, d in zip(st.columns(max(2, len(units))), units):
            if d["id"] in mine:
                _unit_card(col, mine[d["id"]], d["cd_label"], f"Vào lịch {d['cd_label']}")
            else:
                _no_access_card(col, d)
        if st.button("← Chọn khoa khác", type="tertiary"):
            ss.pop("khoa_pick", None)
            st.rerun()
        return
    st.title("Chọn khoa để làm việc")
    st.caption(f"Bước 1/2 · Bạn có vai trò ở {len(units_of)} khoa. Chọn khoa, rồi chọn lịch Điều dưỡng, Bác sĩ "
               "(hoặc Dược sĩ với Khoa Dược) ở bước sau. Đổi khoa bất cứ lúc nào bằng nút “Đổi khoa” ở thanh bên.")

    def xep_in(khoa: str) -> list[dict]:
        return [d for d in units_of[khoa] if mine.get(d["id"], {}).get("role") == dm.XEP]

    # khoa bạn xếp lịch đứng trước, rồi khoa đã có kỳ lịch, rồi theo tên
    names = sorted(units_of, key=lambda k: (not xep_in(k), not any(dm.periods(d["id"]) for d in units_of[k]),
                                            k.lower()))
    if len(names) > 6:
        q = st.text_input("Tìm khoa", placeholder="Gõ một phần tên khoa", key="choose_q").strip().lower()
        names = [k for k in names if q in k.lower()]
        if not names:
            st.info("Không có khoa nào khớp. Xóa ô tìm kiếm để xem tất cả.")
    cols = st.columns(min(3, len(names)) or 1)
    for k, khoa in enumerate(names):
        units = units_of[khoa]
        with cols[k % len(cols)].container(border=True):
            st.subheader(khoa)
            pills = []
            for d in units:
                a = mine.get(d["id"])
                pills.append(ui.pill(f"{d['cd_label']} · {ROLE_LABEL.get(a['role'], a['role'])}",
                                     "info" if a["role"] == dm.XEP else "draft") if a
                             else ui.pill(f"{d['cd_label']} · chưa có quyền", "draft"))
            st.html(" ".join(pills))
            wait = sum(_pending(d["id"]) for d in xep_in(khoa) if dm.periods(d["id"]))
            st.caption(f"{len(units)} lịch theo chức danh" + (f" · **{wait} việc đang chờ bạn**" if wait else "."))
            if st.button("Chọn khoa", key=f"khoa_{khoa}", type="primary" if xep_in(khoa) else "secondary",
                         width="stretch"):
                ss["khoa_pick"] = khoa
                st.rerun()
    if st.button("Đăng xuất", type="tertiary"):
        logout()
        st.rerun()


# ============================== Thanh bên ==============================

def sidebar(role: str) -> None:
    with st.sidebar:
        acc = dm.account(ss["user"])
        st.markdown(f"**{acc['display']}**")
        if role == "ADMIN":
            st.caption("Quản trị hệ thống")
        else:
            a = dm.assignment(ss["user"], ss["dept"])
            d = dm.dept(ss["dept"])
            st.caption(f"{d['khoa']} · lịch {d['cd_label']} · {ROLE_LABEL.get(role, role)}"
                       + (f" · Mã: {a['staff']}" if a and a["staff"] else ""))
            rs = dm.dept_ruleset(ss["dept"])
            st.caption(f"Bộ quy tắc: {rs['name']} (v{rs['version']})"
                       + (f" · khoa chỉnh {rs['n_custom']} điều kiện" if rs["n_custom"] else ""))
            mine = dm.assignments(ss["user"])
            n_khoa = len({dm.dept(x["dept"])["khoa"] for x in mine})
            n_here = sum(1 for x in mine if dm.dept(x["dept"])["khoa"] == d["khoa"])
            if n_khoa > 1 or n_here > 1:
                s = st.columns(2)
                if n_here > 1 and s[0].button("Đổi lịch", width="stretch",
                                              help=f"Chọn lịch khác của {d['khoa']} (Điều dưỡng, Bác sĩ…)"):
                    ss.pop("dept", None)
                    ss["khoa_pick"] = d["khoa"]
                    st.rerun()
                if n_khoa > 1 and s[1].button("Đổi khoa", width="stretch"):
                    ss.pop("dept", None)
                    ss.pop("khoa_pick", None)
                    st.rerun()
        if st.button("Đăng xuất", width="stretch"):
            logout(info="Đã đăng xuất.")
            st.rerun()
        st.caption(f"Phiên hết hạn lúc {ss['expires']:%H:%M} · tải lại trang không bị đăng xuất")
        cookie.remember(ss["token"], ss["expires"])


# ============================== Điều hướng ==============================

def main() -> None:
    restore_from_cookie()
    if not session_ok():
        st.navigation([st.Page(page_login, title="Đăng nhập", url_path="dang-nhap", default=True)], position="hidden").run()
        cookie.forget()
        return
    me = st.Page(pages_account.page_me, title="Tài khoản của tôi", url_path="tai-khoan-cua-toi")
    if ss.get("admin"):
        role = "ADMIN"
        pages = {"Quản trị": [st.Page(pages_admin.page_depts, title="Các khoa", url_path="khoa", default=True),
                              st.Page(pages_admin.page_accounts, title="Tài khoản", url_path="tai-khoan"),
                              st.Page(pages_admin.page_roles, title="Gán vai trò", url_path="gan-vai-tro"),
                              st.Page(pages_admin.page_data, title="Sao lưu dữ liệu", url_path="du-lieu")],
                 "Tài khoản": [me]}
    else:
        if not ss.get("dept") or not dm.assignment(ss["user"], ss["dept"]):
            ss.pop("dept", None)
            st.navigation([st.Page(page_choose, title="Chọn khoa", url_path="chon-khoa", default=True)], position="hidden").run()
            return
        if ss.get("_sess_dept") != ss["dept"]:            # tải lại trang thì vào lại đúng khoa
            dm.set_session_dept(ss.get("token"), ss["dept"])
            ss["_sess_dept"] = ss["dept"]
        role = dm.role_of(ss["user"], ss["dept"])
        d = ss["dept"]
        if role == dm.XEP:
            n_adj = len(dm.swaps(d, status="wait_mgr")) + sum(len(dm.vacancies(p.id)) for p in dm.locked_periods(d))
            n_leave = len(dm.leaves(d, status="pending"))
            ui.PAGES.update(
                ky=st.Page(pages_xep.page_periods, title="Các kỳ lịch", url_path="ky-lich", default=True),
                xep=st.Page(pages_xep.page_edit, title="Xếp / sửa lịch", url_path="xep-lich"),
                sauchot=st.Page(pages_xep.page_adjust, title=f"Điều chỉnh sau chốt{f' ({n_adj})' if n_adj else ''}",
                                url_path="dieu-chinh"),
                nghi=st.Page(pages_xep.page_leaves, title=f"Yêu cầu nghỉ chờ duyệt{f' ({n_leave})' if n_leave else ''}",
                             url_path="duyet-nghi"),
                gio=st.Page(pages_xep.page_overtime, title="Giờ thừa, nghỉ bù", url_path="gio-thua"),
                nhansu=st.Page(pages_xep.page_staff, title="Nhân sự", url_path="nhan-su"),
                excel=st.Page(pages_xep.page_excel, title="Nhập / xuất Excel", url_path="excel"),
                dieukien=st.Page(pages_xep.page_rules, title="Điều kiện xếp lịch", url_path="dieu-kien"))
            pages = {"Xếp lịch": [ui.PAGES[k] for k in ("ky", "xep", "sauchot", "nghi", "gio", "nhansu", "excel",
                                                        "dieukien")],
                     "Tài khoản": [me]}
        else:
            a = dm.assignment(ss["user"], d)
            n_ask = len(dm.swaps(d, to_staff=a["staff"], status="wait_peer")) if a and a["staff"] else 0
            ui.PAGES.update(
                toi=st.Page(pages_xem.page_my_schedule, title="Lịch của tôi", url_path="lich-cua-toi", default=True),
                yeucau=st.Page(pages_xem.page_requests, title=f"Yêu cầu của tôi{f' ({n_ask})' if n_ask else ''}",
                               url_path="yeu-cau"),
                khoa=st.Page(pages_xem.page_team, title="Lịch cả khoa", url_path="lich-ca-khoa"),
                giotoi=st.Page(pages_xem.page_my_hours, title="Giờ, phép của tôi", url_path="gio-cua-toi"))
            pages = {"Lịch trực": [ui.PAGES[k] for k in ("toi", "yeucau", "khoa", "giotoi")], "Tài khoản": [me]}
    pg = st.navigation(pages)
    sidebar(role)
    ui.show_flash()
    rs_now = dm.dept_ruleset(ss["dept"]) if role != "ADMIN" else None
    if rs_now and rs_now["unconfirmed"]:
        kind = "bộ quy tắc mẫu** (sao chép từ Khoa Sản)" if rs_now["template"] else "bộ quy tắc giả lập** do nhóm tự đặt"
        diff = "".join(f"\n- {line}" for line in rs_now["diff"])
        st.warning(f"Khoa này đang dùng **{kind}, chưa được khoa xác nhận. Lịch máy xếp chỉ để thử."
                   + (f"\n\nKhác Khoa Sản:{diff}" if diff else ""))
    pg.run()


main()
