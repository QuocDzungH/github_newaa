#!/usr/bin/env bash
# Cài đặt demo xếp lịch trên Linux (làm một lần, chạy lại được nhiều lần).
# Việc làm: tìm Python 3.11+, tạo .venv, cài thư viện, sinh 3 file dữ liệu giả lập.
#
#   ./demo_for_linux/setup.sh              cài đầy đủ
#   ./demo_for_linux/setup.sh --recreate   xóa .venv cũ rồi cài lại từ đầu
#   ./demo_for_linux/setup.sh --skip-data  không sinh lại file Excel giả lập
set -euo pipefail
# shellcheck source=common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

RECREATE=0; SKIP_DATA=0
for arg in "$@"; do
  case "$arg" in
    --recreate)  RECREATE=1 ;;
    --skip-data) SKIP_DATA=1 ;;
    -h|--help)   sed -n '2,8p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "Tham số không hợp lệ: $arg (xem --help)" ;;
  esac
done

cd "$ROOT"
info "[1/4] Thư mục dự án: $ROOT"

info "[2/4] Tìm Python 3.$MIN_MINOR trở lên..."
PY="$(find_python)" || die "Không tìm thấy Python 3.$MIN_MINOR+. Ubuntu/Debian: sudo apt install python3 python3-venv python3-pip"
info "      Dùng $("$PY" --version) ($PY)"

info "[3/4] Tạo môi trường .venv và cài thư viện (lần đầu mất vài phút)..."
if [ "$RECREATE" -eq 1 ] && [ -d "$VENV" ]; then
  info "      --recreate: xóa .venv cũ."
  rm -rf "$VENV"
fi
if [ -x "$VPY" ] && ! "$VPY" -c "import sys" 2>/dev/null; then
  warn ".venv cũ bị hỏng (ví dụ Python gốc đã bị gỡ), tạo lại."
  rm -rf "$VENV"
fi
if [ ! -x "$VPY" ]; then
  "$PY" -m venv "$VENV" \
    || die "Không tạo được .venv. Ubuntu/Debian: sudo apt install python3-venv (hoặc python3.X-venv)"
fi
"$VPY" -m pip install --quiet --upgrade pip
"$VPY" -m pip install --quiet -r requirements.txt \
  || die "pip install thất bại. Kiểm tra mạng, hoặc phiên bản Python có hỗ trợ ortools/pandas hay không."
ok "Đã cài thư viện từ requirements.txt"

if [ "$SKIP_DATA" -eq 1 ]; then
  info "[4/4] Bỏ qua sinh dữ liệu (--skip-data)."
else
  info "[4/4] Sinh file dữ liệu giả lập vào data/synthetic/ ..."
  mkdir -p data/synthetic
  for s in binh_thuong thieu_nguoi lich_tu_xep; do
    "$VPY" -m synthetic.generator --scenario "$s" -o "data/synthetic/vao_${s}.xlsx"
  done
fi

echo
ok "XONG."
info "Mở màn hình web:   ./demo_for_linux/run_app.sh   (rồi vào http://127.0.0.1:8501)"
info "Chạy 3 kịch bản:   ./demo_for_linux/run_cli.sh"
info "Chạy kiểm thử:     ./demo_for_linux/run_tests.sh"
