#!/usr/bin/env bash
# Chạy 3 kịch bản dòng lệnh trên dữ liệu giả lập và đối chiếu với kết quả mong đợi.
#   a) binh_thuong : xếp lịch bình thường  -> phải ra [OPTIMAL] hoặc [FEASIBLE], đạt 11/11 quy tắc
#   b) thieu_nguoi : thiếu người           -> phải ra [INFEASIBLE] kèm lý do
#   c) lich_tu_xep : kiểm tra lịch xếp tay -> phải ra [KIEM_TRA_LOI] (cài sẵn 4 loại lỗi)
#
#   ./demo_for_linux/run_cli.sh              chạy cả 3 (khoảng 20–30 giây cho kịch bản a)
#   ./demo_for_linux/run_cli.sh a            chỉ chạy kịch bản a (hoặc b, c; có thể ghi nhiều: a c)
# File kết quả .xlsx ghi vào data/local/demo_out/ (không đụng tới file đã commit).
# Thoát 0 nếu cả 3 đúng mong đợi, 1 nếu có kịch bản lệch.
set -uo pipefail
# shellcheck source=common.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"

[ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ] && { sed -n '2,10p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0; }

require_venv
cd "$ROOT"
mkdir -p "$OUT_DIR"

SELECT=("$@"); [ ${#SELECT[@]} -eq 0 ] && SELECT=(a b c)
FAILED=0

# run_case <tên> <file vào> <file ra> <regex dòng đầu mong đợi> [tham số CLI thêm...]
run_case() {
  local name="$1" input="$2" output="$3" expect="$4"; shift 4
  local in_path="data/synthetic/${input}"
  if [ ! -f "$in_path" ]; then
    local scenario="${input#vao_}"; scenario="${scenario%.xlsx}"
    info "      (chưa có $in_path, sinh lại)"
    "$VPY" -m synthetic.generator --scenario "$scenario" -o "$in_path" >/dev/null || return 1
  fi
  info "${C_DIM}\$ python -m cli.xep_lich $in_path -o ${OUT_DIR#"$ROOT"/}/$output $*${C_OFF}"
  local log; log="$("$VPY" -m cli.xep_lich "$in_path" -o "$OUT_DIR/$output" "$@" 2>&1)"
  printf '%s\n' "$log"
  if printf '%s\n' "$log" | head -n 3 | grep -Eq "$expect"; then
    ok "$name: đúng mong đợi ($expect)"
  else
    printf '%s[SAI]%s %s: dòng đầu không khớp mong đợi (%s)\n' "$C_ERR" "$C_OFF" "$name" "$expect" >&2
    FAILED=1
  fi
  echo
}

for k in "${SELECT[@]}"; do
  case "$k" in
    a) info "=== a) Xếp lịch bình thường ==="
       run_case "a" vao_binh_thuong.xlsx ket_qua_binh_thuong.xlsx '^\[(OPTIMAL|FEASIBLE)\]' ;;
    b) info "=== b) Thiếu người ==="
       run_case "b" vao_thieu_nguoi.xlsx ket_qua_thieu_nguoi.xlsx '^\[INFEASIBLE\]' ;;
    c) info "=== c) Kiểm tra lịch đã xếp tay ==="
       run_case "c" vao_lich_tu_xep.xlsx ket_qua_kiem_tra.xlsx '^\[KIEM_TRA_LOI\]' --kiem-tra ;;
    *) die "Kịch bản không hợp lệ: $k (chọn a, b hoặc c)" ;;
  esac
done

info "File kết quả: ${OUT_DIR#"$ROOT"/}/"
[ "$FAILED" -eq 0 ] && ok "Tất cả kịch bản đúng mong đợi." || die "Có kịch bản lệch mong đợi (xem phần [SAI] ở trên)."
