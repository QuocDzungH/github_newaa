# Danh mục sơ đồ SC-04

| Hình | Tên sơ đồ | Nguồn đối chiếu |
| --- | --- | --- |
| 1 | [Quy trình lập và sử dụng lịch trực](01-luong-nghiep-vu.png) | `app/pages_xep.py, app/pages_xem.py, app/domain.py` |
| 2 | [Tác nhân và nhóm chức năng](02-use-case.png) | `app/streamlit_app.py, app/pages_admin.py, app/pages_account.py, app/pages_xep.py, app/pages_xem.py, cli/xep_lich.py` |
| 3 | [Vòng đời kỳ lịch trên giao diện web](03-trang-thai-ky-lich.png) | `app/domain.py, app/pages_xep.py, app/pages_xem.py` |
| 4 | [Kiến trúc ứng dụng SC-04](04-kien-truc-he-thong.png) | `app/streamlit_app.py, app/session_cookie.py, app/service.py, app/domain.py, app/store.py, cli/xep_lich.py, roster_core/, io_excel/` |
| 5 | [Luồng xếp lịch với OR-Tools CP-SAT](05-luong-giai-cpsat.png) | `roster_core/optimizer.py, roster_core/constraints.py, roster_core/objective.py, roster_core/explain.py, roster_core/validator.py, app/service.py, cli/xep_lich.py` |
| 6 | [Lưu nháp và chốt một kỳ lịch](06-luu-nhap-va-chot.png) | `app/pages_xep.py, app/domain.py, app/store.py` |
| 7 | [Trạng thái yêu cầu đổi hoặc nhường ca](07-luong-doi-ca.png) | `app/domain.py, app/pages_xem.py, app/pages_xep.py` |
| 8 | [Điều hướng theo tài khoản và vai trò](08-dieu-huong-web.png) | `app/streamlit_app.py, app/session_cookie.py, app/pages_account.py, app/pages_admin.py, app/pages_xem.py, app/pages_xep.py` |
| 9 | [Quan hệ logic giữa các bảng SQLite chính](09-du-lieu-sqlite.png) | `app/store.py, app/domain.py` |
| 10 | [Luồng đọc, xử lý và xuất Excel từ CLI](10-luong-excel-cli.png) | `cli/xep_lich.py, io_excel/reader.py, io_excel/writer.py, roster_core/data_builder.py` |

Mỗi hình có tệp nguồn PlantUML, bản PNG và bản SVG cùng tên. Tệp figure-manifest.json ghi vị trí chèn hình, mô tả, kích thước và mã kiểm tra SHA-256.
