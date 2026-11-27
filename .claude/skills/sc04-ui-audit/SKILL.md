---
name: sc04-ui-audit
description: Usability audit of the SC-04 Streamlit demo by walking real persona tasks in a browser, scoring them against heuristics and producing a findings report with screenshots. Use when asked to test, review, audit or critique the front-end / UX / workflow of the duty-roster app, or to compare before/after a redesign.
---

# SC-04 UI audit

Load `sc04-run` first to start the app on a throwaway DB. Drive it with Playwright MCP (`browser_*` tools) or
`tests/e2e` helpers. Never use real data.

## 1. Walk the persona tasks
For each task record: clicks/keystrokes to finish, pages visited, any moment you had to guess, error or dead end,
and a screenshot at 1440px and 390px wide. Stop a task after 2 wrong turns and log it as a failure.

| # | Persona (account) | Task |
| :-- | :-- | :-- |
| T1 | Head nurse (`ddt.demo`) | Log in, open Khoa Sản, open the current draft period. |
| T2 | Head nurse | Let the machine schedule the draft, fix one cell by hand, save the draft. |
| T3 | Head nurse | Lock (chốt) the period; then reopen it with a reason. |
| T4 | Head nurse | Approve one pending leave request; find where it shows on the roster. |
| T5 | Head nurse | Switch to Khoa Nhi (where they are only a viewer) and back. |
| T6 | Department head (`tk.demo`) | Open the Bác sĩ roster of Khoa Sản. |
| T7 | Nurse (`nv3.demo`) | Find own shifts next week; ask for a day off; request a shift swap. |
| T8 | Admin (`admin.demo`) | Give `nv6.demo` the viewer role in Khoa Nhi. |
| T9 | Anyone | Session expiry / F5 reload keeps you logged in; unsaved grid edits survive leaving the page. |

## 2. Score each screen
Use Nielsen's 10 heuristics. Pay special attention to:
- visibility of system status: Nháp vs Đã chốt, unsaved cells, solver running
- a clear next step: is the primary action obvious?
- recognition rather than recall
- error prevention: confirmations, disabled versus warned
- text load: how many captions you must read before acting

Also check the mobile width (390px), keyboard-only use, and the axe results from `tests/e2e/test_flows.py`.

## 3. Report
Each finding needs:
- **Where:** page and element, with a file reference, for example `app/pages_xep.py` `page_edit`.
- **Evidence:** a screenshot and the step that went wrong.
- **Severity:** 0–4 on Nielsen's scale.
- **Persona and task:** which persona and task it affects.
- **Fix:** a concrete suggestion that is possible inside Streamlit.

Sort the findings by severity. Add a summary table of tasks with columns: clicks, wrong turns, pass/fail.

Publish the report as an Artifact, and load `artifact-design` first. Keep the screenshots in `data/local/ui_shots/`, which is gitignored.

When re-auditing after a redesign, rerun the same tasks and show the before and after clicks and wrong turns side by side.
