#!/usr/bin/env bash
# Kiểm thử giao diện bằng trình duyệt thật (Playwright, tests/e2e). Mỗi file mở app trên cổng trống với CSDL tạm,
# không đụng data/local/sc04.db. Ảnh chụp màn hình: data/local/ui_shots/.
#
#   ./demo_for_linux/run_e2e.sh                       chạy tất cả (vài phút: có bước máy xếp lịch)
#   ./demo_for_linux/run_e2e.sh -k login              mọi tham số được chuyển cho pytest
#   ./demo_for_linux/run_e2e.sh --headed --slowmo 300 xem trình duyệt chạy
#   SC04_BROWSER_CHANNEL=chromium ./demo_for_linux/run_e2e.sh   dùng Chromium của Playwright thay cho Chrome
#
# Cài một lần:  .venv/bin/pip install -r requirements-dev.txt
set -euo pipefail
# shellcheck source=common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

require_venv
"$VPY" -c "import playwright, pytest_playwright, axe_playwright_python" 2>/dev/null \
  || die "Thiếu thư viện kiểm thử giao diện. Chạy: .venv/bin/pip install -r requirements-dev.txt"
cd "$ROOT"
export SC04_E2E=1
exec "$VPY" -m pytest -q tests/e2e "$@"
