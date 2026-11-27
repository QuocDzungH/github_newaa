#!/usr/bin/env bash
# Chạy bộ kiểm thử pytest (khoảng vài phút vì có bài kiểm tra chạy bộ giải thật).
#
#   ./demo_for_linux/run_tests.sh                    chạy tất cả
#   ./demo_for_linux/run_tests.sh tests/test_store.py     chỉ một file
#   ./demo_for_linux/run_tests.sh -k validator -x    mọi tham số được chuyển cho pytest
set -euo pipefail
# shellcheck source=common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

require_venv
cd "$ROOT"
exec "$VPY" -m pytest -q "$@"
