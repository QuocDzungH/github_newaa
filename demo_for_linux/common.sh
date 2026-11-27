#!/usr/bin/env bash
# Hàm dùng chung cho các script trong demo_for_linux (được `source`, không chạy trực tiếp).

DEMO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$DEMO_DIR/.." && pwd)"
VENV="$ROOT/.venv"
VPY="$VENV/bin/python"
OUT_DIR="$ROOT/data/local/demo_out"      # nằm trong .gitignore, không làm bẩn file đã commit
MIN_MINOR=11                             # cần Python >= 3.11

export PYTHONUTF8=1
export PYTHONDONTWRITEBYTECODE=1

if [ -t 1 ]; then
  C_OK=$'\033[32m'; C_ERR=$'\033[31m'; C_WARN=$'\033[33m'; C_DIM=$'\033[2m'; C_OFF=$'\033[0m'
else
  C_OK=""; C_ERR=""; C_WARN=""; C_DIM=""; C_OFF=""
fi

info() { printf '%s\n' "$*"; }
ok()   { printf '%s[OK]%s %s\n' "$C_OK" "$C_OFF" "$*"; }
warn() { printf '%s[CẢNH BÁO]%s %s\n' "$C_WARN" "$C_OFF" "$*" >&2; }
die()  { printf '%s[LỖI]%s %s\n' "$C_ERR" "$C_OFF" "$*" >&2; exit 1; }

# In ra lệnh Python >= 3.11 đầu tiên tìm được (mới nhất trước); trả về 1 nếu không có.
find_python() {
  local cand
  for cand in python3.14 python3.13 python3.12 python3.11 python3 python; do
    if command -v "$cand" >/dev/null 2>&1 \
       && "$cand" -c "import sys; sys.exit(0 if sys.version_info >= (3, $MIN_MINOR) else 1)" 2>/dev/null; then
      command -v "$cand"
      return 0
    fi
  done
  return 1
}

# Dừng với hướng dẫn rõ ràng nếu chưa chạy setup.sh.
require_venv() {
  [ -x "$VPY" ] || die "Chưa cài đặt (không thấy $VENV). Chạy trước: ./demo_for_linux/setup.sh"
  "$VPY" -c "import ortools, openpyxl, streamlit" 2>/dev/null \
    || die "Thiếu thư viện trong .venv. Chạy lại: ./demo_for_linux/setup.sh"
}
