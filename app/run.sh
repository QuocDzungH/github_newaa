#!/usr/bin/env bash
# Mở màn hình xếp lịch trên máy này. Chỉ nghe ở 127.0.0.1, nền trắng, không gửi thống kê sử dụng.
set -euo pipefail
cd "$(dirname "$0")/.."
exec .venv/bin/streamlit run app/streamlit_app.py \
  --server.address 127.0.0.1 \
  --server.port "${PORT:-8501}" \
  --server.maxUploadSize 5 \
  --server.enableXsrfProtection true \
  --browser.gatherUsageStats false \
  --theme.base light \
  "$@"
