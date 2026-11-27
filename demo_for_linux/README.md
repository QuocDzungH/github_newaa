# Demo xếp lịch trực trên Linux

Bộ script chạy demo SC-04 trên Linux (đã chạy thử Ubuntu, Python 3.14). Chạy từ bất kỳ thư mục nào; script tự tìm gốc repo. **Chỉ dùng dữ liệu giả lập.**

| Script | Việc làm |
| :-- | :-- |
| `setup.sh` | Làm một lần: tìm Python 3.11+, tạo `.venv`, cài `requirements.txt`, sinh 3 file Excel giả lập vào `data/synthetic/`. Tham số: `--recreate` (cài lại từ đầu), `--skip-data`. |
| `run_app.sh` | Mở màn hình web tại <http://127.0.0.1:8501>. Biến môi trường: `PORT`, `HOST`, `SC04_HIDE_DEMO_LOGIN`, `SC04_DB`. |
| `run_cli.sh` | Chạy 3 kịch bản dòng lệnh (`a` bình thường, `b` thiếu người, `c` kiểm tra lịch xếp tay), tự đối chiếu kết quả mong đợi. Kết quả `.xlsx` vào `data/local/demo_out/`. |
| `run_tests.sh` | Chạy `pytest`; mọi tham số được chuyển cho pytest. |
| `run_e2e.sh` | Kiểm thử giao diện trên trình duyệt thật (Playwright + Chrome): đăng nhập, chọn khoa, mọi trang theo vai trò, sửa / lưu / chốt lịch, kiểm tra truy cập (axe). CSDL tạm, ảnh chụp vào `data/local/ui_shots/`. Cài một lần: `.venv/bin/pip install -r requirements-dev.txt`. Thêm `--headed` để xem trình duyệt chạy. |
| `common.sh` | Hàm dùng chung (không chạy trực tiếp). |

## Bắt đầu nhanh

```bash
./demo_for_linux/setup.sh
./demo_for_linux/run_app.sh          # Ctrl+C để tắt
```

Lần mở đầu tiên app tự tạo dữ liệu giả lập (khoảng 20–30 giây) trong `data/local/sc04.db`. Xóa file này để tạo lại từ đầu.

Tài khoản giả lập (mật khẩu `demo`): `tk.demo` (Trưởng khoa), `ddt.demo` (Điều dưỡng trưởng), `nv3.demo` (điều dưỡng), `admin.demo` (quản trị). Danh sách đầy đủ: `DEMO_ACCOUNTS` trong `app/domain.py`.

## Ghi chú

- Cần `python3-venv` trên Ubuntu/Debian: `sudo apt install python3 python3-venv python3-pip`.
- `run_app.sh` mặc định chỉ nghe ở `127.0.0.1`. Đặt `HOST=0.0.0.0` chỉ khi cần cho máy khác trong mạng nội bộ tin cậy; tài khoản demo dùng mật khẩu dễ đoán.
- Kịch bản `a` mất khoảng 20 giây (bộ giải CP-SAT chạy hết giới hạn thời gian); đó là bình thường.
- `setup.sh` sinh lại 3 file trong `data/synthetic/`. Các file này đã commit, nên Git có thể báo "modified" do khác dấu thời gian trong `.xlsx`; hoàn nguyên bằng `git checkout -- data/synthetic`.
- Hướng dẫn kiểm thử đầy đủ (kịch bản, bảng thao tác trên màn hình): `docs/06_huong_dan_chay_demo.md`.
- Chạy bằng Docker thay thế: `docker compose up -d --build` ở gốc repo.
