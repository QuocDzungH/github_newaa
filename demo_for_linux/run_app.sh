#!/usr/bin/env bash
# Mở màn hình web xếp lịch (Streamlit). Mặc định chỉ nghe ở 127.0.0.1, nền trắng, không gửi thống kê.
#
#   ./demo_for_linux/run_app.sh                 http://127.0.0.1:8501
#   PORT=9000 ./demo_for_linux/run_app.sh       đổi cổng
#   HOST=0.0.0.0 ./demo_for_linux/run_app.sh    mở cho máy khác trong mạng nội bộ (xem cảnh báo)
#   SC04_HIDE_DEMO_LOGIN=1 ./demo_for_linux/run_app.sh   ẩn nút đăng nhập nhanh (buổi thử với người dùng)
#   SC04_DB=/đường/dẫn/khác.db ./demo_for_linux/run_app.sh   dùng file dữ liệu SQLite khác
#
# Tắt: Ctrl + C. Dữ liệu demo lưu ở data/local/sc04.db; xóa file này để app tạo lại dữ liệu giả lập.
# Tham số thừa được chuyển thẳng cho `streamlit run`.
set -euo pipefail
# shellcheck source=common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

require_venv
cd "$ROOT"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8501}"

case "$HOST" in
  127.0.0.1|localhost|::1) ;;
  *) warn "HOST=$HOST: máy khác trong mạng truy cập được. Tài khoản demo dùng mật khẩu dễ đoán;"
     warn "chỉ bật trên mạng tin cậy, tắt ngay sau buổi thử, không nhập dữ liệu thật." ;;
esac

if command -v ss >/dev/null 2>&1 && ss -ltn "sport = :$PORT" 2>/dev/null | grep -q LISTEN; then
  die "Cổng $PORT đang được dùng. Chạy lại với cổng khác, ví dụ: PORT=8502 $0"
fi

info "Mở trình duyệt tại http://$([ "$HOST" = "0.0.0.0" ] && echo 127.0.0.1 || echo "$HOST"):$PORT  (Ctrl+C để tắt)"
exec "$VENV/bin/streamlit" run app/streamlit_app.py \
  --server.address "$HOST" \
  --server.port "$PORT" \
  --server.headless true \
  --server.maxUploadSize 5 \
  --server.enableXsrfProtection true \
  --browser.gatherUsageStats false \
  --theme.base light \
  "$@"
