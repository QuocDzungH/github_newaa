# KẾT QUẢ RÀ SOÁT TÀI LIỆU SC-04

Phiên bản tài liệu 1.1. Ngày rà soát 27/11/2026. Đối chiếu nội dung thư mục làm việc trên commit nền `334ba9c`. Bản kê lưu SHA-256 của 64 tệp, với mã đối chiếu `fd1763c25b81`. [Bản kê mã nguồn](source-baseline.json)

## 1. Rà soát nội dung

- SRS có 18 yêu cầu chức năng, 7 yêu cầu phi chức năng, 12 luồng sử dụng và 14 tiêu chí chấp nhận. SDD có bảng liên kết đủ 18 yêu cầu chức năng và 7 yêu cầu phi chức năng.
- Nội dung tập trung vào SC-04, gồm Streamlit, SQLite, bộ giải OR-Tools CP-SAT, bộ kiểm tra độc lập, giao diện CLI và các tệp đầu vào, đầu ra. Các sơ đồ và định dạng tệp được đối chiếu với những điểm gọi trong mã.
- Phiên bản 1.1 cập nhật kiểm tra chức danh khi ghi Excel, ràng buộc chỗ cọc ngày thường và ngày sự kiện, cùng cấu hình gốc về giờ tối thiểu, phép năm và nghỉ bù. Kiến trúc và định dạng đầu ra được đối chiếu lại. Bản Word giữ đủ mã tham chiếu yêu cầu và tiêu chí chấp nhận.

## 2. Rà soát trình bày và phân trang

Bản Word có 53 trang, 36 bảng và 10 sơ đồ. Văn bản dùng khổ A4, Times New Roman 13 pt, chữ đen, lề trái 30 mm, các lề còn lại 20 mm, số trang ở đầu trang và ẩn trên bìa. Các thông số trình bày tham khảo Phụ lục I của Nghị định số 30/2020/NĐ-CP. [Văn bản tham chiếu](https://vanban.chinhphu.vn/?docid=199378&pageid=27160)

Microsoft Word đã cập nhật mục lục và danh mục hình. Kiểm tra bản xuất PDF không phát hiện trang trắng, lỗi trường Word hay chữ vượt khổ giấy. Mỗi sơ đồ nằm cùng trang với chú thích và mô tả, có SVG nguyên vẹn và PNG dự phòng. [Thống kê kiểm tra](final-validation.json) · [PDF rà soát](SC-04-review.pdf)

## 3. Kiểm tra ứng dụng trên dữ liệu giả lập

Chạy `python -m pytest -q --tb=short -p no:cacheprovider --basetemp <thư_mục_tạm>` trên bản mã đối chiếu. Lượt chạy toàn bộ có **96/98 bài đạt** trong 197,37 giây. Hai bài `test_seed_has_periods_requests_and_notice` và `test_swap_flow_peer_then_manager` lỗi vì dữ liệu khởi tạo thiếu yêu cầu đổi ca ở trạng thái `wait_peer`.

Chạy lại riêng hai bài với cùng cấu hình khởi tạo mặc định. **Cả hai bài đạt** trong 14,30 giây. Dữ liệu đổi ca mẫu phụ thuộc lịch do bộ giải tạo khi khởi tạo. Kết quả chạy lại được ghi riêng với kết quả của lượt chạy toàn bộ.

Kiểm tra riêng chức danh xác nhận chuẩn hóa khoảng trắng, chấp nhận chuỗi 30 ký tự và từ chối chuỗi 31 ký tự hoặc ký tự đầu mà Excel có thể diễn giải là công thức. Hai bộ quy tắc JSON có giá trị gốc đúng như ghi tại mục 6.4 của SDD.

| Kịch bản CLI | Kết quả quan sát |
| --- | --- |
| `binh_thuong` | `FEASIBLE`, mã thoát 0. Bộ kiểm tra độc lập đạt 10/10 nhóm quy tắc đang bật, không có cảnh báo. |
| `thieu_nguoi` | `INFEASIBLE`, mã thoát 1. Có tệp báo cáo chẩn đoán. Dòng tổng hợp trong sheet `Kiem_tra` có thể hiện 10/10 do không có lưới để kiểm tra. Trạng thái vô nghiệm là kết quả của lượt chạy. |
| `lich_tu_xep` với `--kiem-tra` | `KIEM_TRA_LOI`, mã thoát 1. Đạt 6/10 nhóm quy tắc và có 16 cảnh báo. Các nhóm bị báo vi phạm gồm V1, V2, V3 và V7. |

Các lần chạy dùng dữ liệu giả lập. Việc kiểm tra nghiệp vụ trên dữ liệu vận hành và xác nhận của đơn vị phụ trách thuộc giai đoạn nghiệm thu.
