---
name: sc04-run
description: How to start, log in to and drive the SC-04 Streamlit duty-roster demo (Xếp lịch trực) for manual checks, screenshots or browser tests. Use whenever you need the web app running, before /run, Playwright MCP or the e2e tests.
---

# Run the SC-04 web demo

## Start
- First time only: `./demo_for_linux/setup.sh` (creates `.venv`, installs `requirements.txt`).
- Do NOT use the user's `data/local/sc04.db` for experiments. Start on a throwaway DB and a free port:
  ```bash
  export SC04_DB="$(mktemp -d)/sc04.db" SC04_TODAY=2026-11-28 SC04_SEED_TIME=5
  PORT=8599 ./demo_for_linux/run_app.sh      # run in background; ready when GET /_stcore/health returns 200
  ```
  The first load seeds demo data (≈10–30 s). `SC04_TODAY` pins "today" so the seeded periods match the tests.
- Stop the server when done (kill the background job). Never set `HOST=0.0.0.0`.

## Log in
Password for every demo account is `demo`. The login page has a "Dùng thử bản demo" box with two roles:

| Button | Account | Lands on |
| :-- | :-- | :-- |
| Vào với vai trò xếp lịch | `xeplich.demo` (scheduler in every schedule) | Chọn khoa (step 1) → Chọn lịch Điều dưỡng / Bác sĩ (step 2) |
| NV3 · Điều dưỡng (also NV6, NV9, NV12, BS3 · Bác sĩ) | `nv3.demo` … | Lịch của tôi (viewer) |
| Đăng nhập quản trị (demo) | `admin.demo` | Các khoa trong bệnh viện |

Other accounts, typed into the form:
- `ddt.demo`: Khoa Sản as scheduler; viewer in Khoa Nhi and Khoa Dược.
- `ddk.demo`: Nội, Ngoại, Hồi sức tích cực, Cấp cứu and Khám bệnh.
- `tk.demo`
- `bs.demo`
- `ds.demo`

Step 2 always lists every schedule of the khoa. A schedule the user isn't assigned to shows a disabled "Chưa có quyền" button.

Full list: `DEMO_ACCOUNTS` / `DEMO_ASSIGN` in `app/domain.py`.

## Drive the page (Streamlit DOM)
- Wait for a rerun to finish: `[data-testid="stApp"]` attribute `data-test-script-state` is not `running`.
- Errors: `[data-testid="stException"]`. Sidebar links: `[data-testid="stSidebarNav"] a`. Dialogs: `[role="dialog"]`.
- Roster grid (custom JS component, `app/grid/roster_grid.js`): root `.rg`, cells `td.c[data-r][data-c]`,
  code buttons `.rg-toolbar button[data-code]`. Click a cell, then a code button; move the mouse off the grid
  so it syncs edits back to Streamlit, then the "💾 Lưu nháp (n)" button shows the count.
- Helpers already written: `tests/e2e/conftest.py` (`login`, `go`, `click`, `wait_idle`, `shoot`).

## Automated checks
- Logic-level UI tests (no browser): `./demo_for_linux/run_tests.sh tests/test_app.py`.
- Real-browser tests + screenshots in `data/local/ui_shots/`: `./demo_for_linux/run_e2e.sh` (add `--headed` to watch).
