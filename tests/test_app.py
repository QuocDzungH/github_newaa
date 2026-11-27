"""Kiểm thử màn hình Streamlit (không cần trình duyệt): đăng nhập, chọn khoa, các trang theo vai trò."""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
APP = str(ROOT / "app" / "streamlit_app.py")

PAGE = '''
import streamlit as st
from app import ui, pages_xep, pages_xem, pages_admin, pages_account
ui.inject_css()
for k in ["ky", "xep", "sauchot", "nghi", "gio", "nhansu", "excel", "dieukien", "toi", "yeucau", "khoa", "giotoi"]:
    ui.PAGES.setdefault(k, None)
mod, fn = st.session_state["_pg"].split(".")
getattr({"x": pages_xep, "v": pages_xem, "a": pages_admin, "m": pages_account}[mod], fn)()
'''


def _page(user: str, dept: str, pg: str) -> AppTest:
    at = AppTest.from_string(PAGE, default_timeout=120)
    at.session_state["user"] = user
    at.session_state["dept"] = dept
    at.session_state["_pg"] = pg
    return at.run()


def _ok(at: AppTest) -> None:
    assert not at.exception, [e.value for e in at.exception]


def test_login_then_choose_dept(db):
    at = AppTest.from_file(APP, default_timeout=120).run()
    _ok(at)
    at.text_input[0].set_value("ddt.demo")
    at.text_input[1].set_value("sai")
    at.button[0].click()
    at.run()
    assert any("Sai tên đăng nhập" in e.value for e in at.error)
    at.text_input[1].set_value("demo")
    at.button[0].click()
    at.run()
    _ok(at)
    assert at.title[0].value == "Chọn khoa để làm việc"
    _click(at, "Chọn khoa")                                                   # khoa xếp lịch đứng đầu: Khoa Sản
    assert at.title[0].value == "Khoa Sản"
    _click(at, "Vào lịch Điều dưỡng")
    assert at.title[0].value == "Các kỳ lịch"


def _click(at: AppTest, label: str) -> None:
    next(b for b in at.button if b.label == label and not b.disabled).click()
    at.run()
    _ok(at)


def _login(at: AppTest, user: str) -> None:
    at.text_input[0].set_value(user)
    at.text_input[1].set_value("demo")
    _click(at, "Đăng nhập")


def test_staff_logs_in_straight_to_my_schedule(db):
    at = AppTest.from_file(APP, default_timeout=120).run()
    _click(at, "NV3 · Điều dưỡng")
    assert at.title[0].value == "Lịch của tôi"


def test_demo_scheduler_chooses_khoa_then_schedule(db):
    """Đăng nhập demo "Xếp lịch" → chọn khoa → chọn lịch Điều dưỡng / Bác sĩ; Khoa Dược chỉ có Dược sĩ."""
    at = AppTest.from_file(APP, default_timeout=120).run()
    _click(at, "Vào với vai trò xếp lịch")
    assert at.title[0].value == "Chọn khoa để làm việc"
    khoa = [s.value for s in at.subheader]
    assert {"Khoa Sản", "Khoa Khám bệnh", "Khoa Dược", "Khoa Cấp cứu"} <= set(khoa)
    assert not any("giả lập" in k for k in khoa)
    _click(at, "Chọn khoa")                                    # thứ tự theo tên: khoa đầu tiên
    labels = [b.label for b in at.button]
    assert labels.index("Vào lịch Điều dưỡng") < labels.index("Vào lịch Bác sĩ")
    _click(at, "← Chọn khoa khác")
    at.button(key="khoa_Khoa Dược").click()
    at.run()
    _ok(at)
    assert at.title[0].value == "Khoa Dược"
    assert [b.label for b in at.button if b.label.startswith("Vào lịch")] == ["Vào lịch Dược sĩ"]
    _click(at, "Vào lịch Dược sĩ")
    assert at.title[0].value == "Các kỳ lịch"


def test_step_two_shows_unassigned_schedule_disabled(db):
    at = AppTest.from_file(APP, default_timeout=120).run()
    _login(at, "ddk.demo")
    assert "Khoa Khám bệnh" in [s.value for s in at.subheader]
    at.button(key="khoa_Khoa Khám bệnh").click()
    at.run()
    _ok(at)
    assert at.title[0].value == "Khoa Khám bệnh"
    assert not at.button(key="enter_khambenh").disabled                     # Điều dưỡng: có quyền xếp lịch
    assert at.button(key="noaccess_khambenh_bs").disabled                    # Bác sĩ: chưa được gán


def test_all_manager_pages_render(db):
    for pg in ["page_periods", "page_edit", "page_adjust", "page_leaves", "page_overtime", "page_excel"]:
        _ok(_page("ddt.demo", "san", "x." + pg))


def test_all_staff_and_admin_pages_render(db):
    for pg in ["page_my_schedule", "page_requests", "page_team", "page_my_hours"]:
        _ok(_page("nv3.demo", "san", "v." + pg))
    for pg in ["page_depts", "page_accounts", "page_roles"]:
        _ok(_page("admin.demo", "", "a." + pg))


def test_solve_then_save_draft(db):
    at = _page("ddt.demo", "san", "x.page_edit")
    next(b for b in at.button if "Xếp lịch giúp tôi" in b.label).click()
    at.run()
    _ok(at)
    save = next(b for b in at.button if "Lưu nháp" in b.label)
    assert save.label != "💾 Lưu nháp (0)"
    save.click()
    at.run()
    _ok(at)
    assert next(b for b in at.button if "Lưu nháp" in b.label).label == "💾 Lưu nháp (0)"


def test_staff_cannot_approve_leave(db):
    at = _page("nv3.demo", "san", "x.page_leaves")
    next(b for b in at.button if b.label == "Duyệt").click()
    at.run()
    assert any("không có quyền" in e.value for e in at.error)


def test_pages_render_for_dept_without_periods(db):
    """Khoa mới (bộ quy tắc mẫu, chưa có kỳ nào): các trang xếp lịch vẫn mở được."""
    for pg in ["page_periods", "page_edit", "page_adjust", "page_leaves", "page_overtime", "page_excel"]:
        _ok(_page("ddk.demo", "hstc", "x." + pg))


def test_template_ruleset_warning_and_choose_many_depts(db):
    at = AppTest.from_file(APP, default_timeout=120).run()
    _login(at, "ddk.demo")
    assert at.title[0].value == "Chọn khoa để làm việc"
    _click(at, "Chọn khoa")
    _click(at, "Vào lịch Điều dưỡng")
    assert any("bộ quy tắc giả lập" in w.value and "Khác Khoa Sản" in w.value for w in at.warning)


def test_staff_sees_preferences_tab(db):
    at = _page("nv3.demo", "san", "v.page_requests")
    _ok(at)
    assert any(t.label == "Nguyện vọng ca" for t in at.tabs)
    assert any("Nguyện vọng" in s.value for s in at.subheader)


def test_choose_khoa_then_job_title(db):
    at = AppTest.from_file(APP, default_timeout=120).run()
    _login(at, "tk.demo")
    assert at.title[0].value == "Chọn khoa để làm việc"
    next(b for b in at.button if b.label == "Chọn khoa").click()
    at.run()
    _ok(at)
    assert at.title[0].value == "Khoa Sản"
    labels = [b.label for b in at.button]
    assert "Vào lịch Bác sĩ" in labels and "Vào lịch Điều dưỡng" in labels
    next(b for b in at.button if b.label == "Vào lịch Bác sĩ").click()
    at.run()
    _ok(at)
    assert at.title[0].value == "Các kỳ lịch"


def test_rules_and_adjust_pages_render(db):
    for dept in ("san", "san_bs", "duoc"):
        user = {"san": "ddt.demo", "san_bs": "bs.demo", "duoc": "ds.demo"}[dept]
        _ok(_page(user, dept, "x.page_rules"))
    at = _page("ddt.demo", "san", "x.page_adjust")
    _ok(at)
    assert any(t.label == "Nghỉ đột xuất / đổi trực" for t in at.tabs)


def test_new_pages_render(db):
    for pg in ["page_staff", "page_overtime", "page_rules"]:
        _ok(_page("ddt.demo", "san", "x." + pg))
    _ok(_page("ddk.demo", "hstc", "x.page_staff"))                 # khoa chưa có kỳ nào
    _ok(_page("admin.demo", "", "a.page_data"))
    _ok(_page("nv3.demo", "san", "m.page_me"))
    _ok(_page("nv3.demo", "san", "v.page_my_hours"))
    at = _page("ddt.demo", "san", "x.page_adjust")
    _ok(at)
    assert {"CN bị gọi vào trực", "Ngày sự kiện (0)"} <= {t.label for t in at.tabs}


def test_edit_page_keeps_my_cells_when_someone_else_saves(db):
    from app import domain as dm
    at = _page("ddt.demo", "san", "x.page_edit")
    at.session_state["time_limit"] = 5
    next(b for b in at.button if "Xếp lịch giúp tôi" in b.label).click()
    at.run()
    _ok(at)
    assert next(b for b in at.button if "Lưu nháp" in b.label).label != "💾 Lưu nháp (0)"
    p = next(x for x in dm.periods("san") if not x.locked)
    doc = dm.load_doc(p.id)                                      # Trưởng khoa lưu cùng kỳ, trước người đang sửa
    dm.save_draft("tk.demo", p.id, dm.apply_changes(doc, [("HC1", 3, doc.grid.get(("HC1", 3)), "P")]), "khác",
                  base_version=doc.version)
    at.run()
    _ok(at)
    assert any("vừa được" in w.value and "Trưởng khoa" in w.value for w in at.warning)
    save = next(b for b in at.button if "Lưu nháp" in b.label)
    assert save.label != "💾 Lưu nháp (0)"                       # các ô đang sửa vẫn còn
    save.click()
    at.run()
    _ok(at)
    assert dm.load_doc(p.id).grid.get(("HC1", 3)) == "P"           # thay đổi của người lưu trước vẫn giữ


def test_demo_login_buttons_can_be_hidden(db, monkeypatch):
    monkeypatch.setenv("SC04_HIDE_DEMO_LOGIN", "1")
    at = AppTest.from_file(APP, default_timeout=120).run()
    _ok(at)
    assert not any(b.label == "Điều dưỡng NV3" for b in at.button)
