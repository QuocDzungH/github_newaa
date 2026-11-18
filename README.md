# Mẫu dự án

Mẫu khởi đầu chung cho các dự án demo và MVP. Mẫu không yêu cầu công nghệ cụ thể.

## Thông tin dự án

- Mã nhóm: `<MÃ-NHÓM>`
- Mô tả demo: `<Mô tả chức năng bằng thông tin được phép chia sẻ>`
- Trạng thái: `Khởi tạo`
- Phiên bản template: `1.0`

Chỉ dùng mã nhóm và mô tả chung. Danh sách thành viên, tên đơn vị, tài liệu nội bộ và bảng đối chiếu dự án được quản lý riêng ngoài repository.

## Bắt đầu

1. Owner tạo repository **Private** từ template và đặt tên bằng mã nhóm.
2. Owner cấp quyền **Write** cho đúng nhóm. Template không tự cấp quyền truy cập.
3. Nhóm bổ sung mã nguồn đã được kiểm tra và cập nhật hướng dẫn bên dưới theo công nghệ thực tế.
4. Nếu ứng dụng cần biến môi trường, sao chép `.env.example` thành `.env` trên máy cá nhân và thay giá trị tại đó. File mẫu chỉ là ví dụ, chưa cấu hình một ứng dụng chạy được.
5. Hoàn thành [checklist trước khi đưa code lên](PRE_PUSH_CHECKLIST.md) cho mỗi lần tải nội dung lên GitHub.

Không đưa nguyên lịch sử Git từ repository cũ lên khi chưa rà soát. Khi đã có code, bổ sung các file hướng dẫn cần thiết mà không ghi đè công việc của nhóm.

## Cài đặt

`<Ghi công nghệ, phiên bản cần thiết và lệnh cài đặt thực tế>`

## Chạy demo

`<Ghi lệnh chạy và cách sử dụng với dữ liệu giả>`

## Kiểm tra

`<Ghi lệnh kiểm thử hoặc các bước kiểm tra chức năng thực tế>`

## Cấu trúc thư mục

`<Mô tả các thư mục sau khi bổ sung mã nguồn>`

## Dữ liệu và cấu hình

- Chỉ dùng dữ liệu giả được tạo mới cho ví dụ và demo.
- Không commit mật khẩu, token, khóa, dữ liệu thật, địa chỉ hệ thống nội bộ hoặc thông tin nhận diện đơn vị.
- `.gitignore` hỗ trợ bỏ qua file chưa được theo dõi; không xóa file đã commit hoặc làm sạch lịch sử Git.
- Repo Private vẫn cần kiểm tra nội dung trước khi tải lên. Checklist không tự động chặn thao tác push.

## Cập nhật template

Repo được tạo từ template là repo độc lập. Các thay đổi của template về sau cần được rà soát và bổ sung riêng vào từng repo.
