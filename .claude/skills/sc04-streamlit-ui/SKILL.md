---
name: sc04-streamlit-ui
description: Conventions and limits for changing the SC-04 Streamlit front-end (layout, navigation, wording, CSS, roster grid). Use before editing app/streamlit_app.py, app/pages_*.py, app/ui.py, app/views.py or app/grid/*.
---

# SC-04 Streamlit UI conventions

## Scope
- The UI lives in `app/streamlit_app.py`, which handles login, choosing a department, navigation and the sidebar, plus these files:
  - `app/pages_xep.py`: scheduler pages
  - `app/pages_xem.py`: staff pages
  - `app/pages_admin.py`: admin pages
  - `app/pages_account.py`
  - `app/ui.py`: shared helpers and CSS
  - `app/views.py`: solve message, metrics and checks
  - `app/grid/`: the JS roster grid
- Do not change `roster_core/`, `app/domain.py`, `app/service.py` or `app/store.py` for a UI change. If a UI change seems to need them, stop and ask.
- Stay inside Streamlit 1.67. Do not add a new front-end framework.

## Reuse before writing new code
- `app/ui.py` provides these helpers:
  - `pill`, `status_pill`, `kpis`, `legend`, `html`
  - `flash` / `show_flash` for messages after `st.rerun()`
  - `guard` to run a domain call and show its error
  - `confirm_box` to confirm a change that creates new rule errors
  - `date_label`, `next_days`, `days_between`
  - `inject_css()` for global CSS
  - `ui.PAGES` for `st.switch_page` targets
- Navigation is built with `st.navigation` in `main()`. Pending-work counts are added to page titles as ` (n)`.
- Dialogs use `@st.dialog`.

## Wording
- All UI text is Vietnamese with full diacritics. Address the user as "bạn". Keep sentences short.
- Messages start with ✅ for success, ⚠️ for a warning and ⛔ for an error. They say what happened and what to do next.
- Use the domain terms consistently:
  - kỳ lịch
  - Nháp / Đã chốt
  - chốt / mở lại chốt
  - Lưu nháp
  - Xếp lịch giúp tôi
  - Điều chỉnh sau chốt
  - mã ca (shift codes D, N, AD, CN, P, NB…)
- Demo-only text is hidden when `SC04_HIDE_DEMO_LOGIN=1`, through `SHOW_DEMO`. Keep that behaviour.

## Design rules
- One primary button per screen area (`type="primary"`). Other actions are secondary or tertiary.
- Show the state of a period (Nháp / Đã chốt, unsaved cells) next to its title.
- Prefer disabling a button with a `help=` reason over showing a warning after the click.
- The roster grid is wide and meant for desktop. Mobile pages, mainly the staff pages, must still work at 390px.
- Colours must pass axe contrast checks. The shift-code colours come from `io_excel.template.CF_COLORS`, so do not invent new ones.

## Tests
After each change:
1. Run `./demo_for_linux/run_tests.sh tests/test_app.py`. It finds elements by title and button label, so update it when labels change.
2. Run `./demo_for_linux/run_e2e.sh` for the real-browser flows and the axe checks.
3. Update `docs/07_thiet_ke_giao_dien.html` when the structure of a screen changes.
