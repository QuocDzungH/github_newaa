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
Password for every demo account is `demo`. The login page has quick-login buttons with these labels:

| Account | Quick-login label | Lands on |
| :-- | :-- | :-- |
| `ddt.demo` | Điều dưỡng trưởng | Chọn khoa (Khoa Sản = scheduler, Khoa Nhi = viewer) |
| `tk.demo` | Trưởng khoa Sản | Chọn khoa → step 2 (Điều dưỡng / Bác sĩ) |
| `ddk.demo` | ĐD trưởng khối | Chọn khoa (4 departments) |
| `nv3.demo` | Điều dưỡng NV3 | Lịch của tôi (viewer) |
| `admin.demo` | Quản trị | Các khoa trong bệnh viện |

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
