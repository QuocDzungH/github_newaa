# Mẫu dự án

Mẫu khởi đầu chung cho các dự án demo và MVP. Mẫu không yêu cầu công nghệ cụ thể.

## Thông tin dự án

- Mã nhóm: `<MÃ-NHÓM>`
- Mô tả demo: `<Mô tả chức năng bằng thông tin được phép chia sẻ>`
- Trạng thái: `Khởi tạo`
- Phiên bản template: `1.1`

Chỉ dùng mã nhóm và mô tả chung. Danh sách thành viên, tên đơn vị, tài liệu nội bộ và bảng đối chiếu dự án được quản lý riêng ngoài repository.

## Bắt đầu

1. Owner tạo repository **Private** từ template theo quy tắc đặt tên bên dưới.
2. Owner cấp quyền **Write** cho đúng nhóm. Template không tự cấp quyền truy cập.
3. Nhóm bổ sung mã nguồn đã được kiểm tra và cập nhật hướng dẫn bên dưới theo công nghệ thực tế.
4. Nếu ứng dụng cần biến môi trường, sao chép `.env.example` thành `.env` trên máy cá nhân và thay giá trị tại đó. File mẫu chỉ là ví dụ, chưa cấu hình một ứng dụng chạy được.
5. Hoàn thành [checklist trước khi đưa code lên](PRE_PUSH_CHECKLIST.md) cho mỗi lần tải nội dung lên GitHub.

Không đưa nguyên lịch sử Git từ repository cũ lên khi chưa rà soát. Khi đã có code, bổ sung các file hướng dẫn cần thiết mà không ghi đè công việc của nhóm.

## Quy tắc đặt tên repo

**Mỗi đề tài một repo.** Tên repo theo mẫu `<MÃ-NHÓM>-P<SỐ-ĐỀ-TÀI>`, viết hoa, dùng dấu `-`; số đề tài bắt đầu từ `01`.

| Ví dụ | Tên repo |
| --- | --- |
| Đề tài 1 của nhóm CP-03 | `CP-03-P01` |
| Đề tài 2 của nhóm CP-03 | `CP-03-P02` |
| Đề tài 3 của nhóm CP-03 | `CP-03-P03` |

- Không dùng tên đề tài thật, tên đơn vị hoặc tên thành viên trong tên repo. Bảng đối chiếu mã với đề tài thật được lưu riêng trên kênh nội bộ được phép.
- Các phiên bản demo/MVP của cùng một đề tài dùng chung repo; không tạo repo mới cho mỗi lần cập nhật.
- Owner tạo repo **Private** từ template và cấp **Write** cho đúng thành viên phụ trách đề tài. Nhóm gửi yêu cầu tạo repo qua kênh nội bộ, không tự tạo bản sao trên tài khoản cá nhân.
- Repo hiện chỉ mang mã nhóm (ví dụ `CP-03`) giữ nguyên tên cho đến khi Owner thống nhất việc đổi thành `CP-03-P01` hoặc tạo repo đề tài riêng. Không gom nhiều đề tài độc lập vào repo này.

## Lưu ý bảo mật

**Private không có nghĩa là được phép đưa mọi nội dung lên GitHub.** Chỉ đưa nội dung đã được phép chia sẻ; đổi tên trong code không tự làm cho mã nguồn, logic nghiệp vụ hoặc thiết kế nội bộ trở thành nội dung được phép chia sẻ.

### Những nội dung không được đưa lên

- **Thông tin nhận diện tổ chức:** tên, tên viết tắt, logo, tên dự án thật, email công việc, tên miền, IP, đường dẫn và địa chỉ hệ thống nội bộ.
- **Dữ liệu thật và tài liệu nội bộ:** dữ liệu cá nhân, bản xuất cơ sở dữ liệu, tài liệu nghiệp vụ, ảnh chụp màn hình hoặc log từ hệ thống thật. Chỉ dùng dữ liệu giả được tạo mới; xóa tên khỏi dữ liệu thật chưa đủ.
- **Thông tin đăng nhập:** mật khẩu, API key, token, khóa riêng, chuỗi kết nối và file `.env`. `.env.example` chỉ chứa giá trị giả, như `REPLACE_WITH_LOCAL_VALUE` hoặc `https://example.invalid`.

Kiểm tra cả tên file/thư mục, biến/hàm, comment, prompt (kể cả system prompt), README, ảnh, PDF, notebook output, log và lịch sử Git. Quy tắc cũng áp dụng cho tên nhánh, tag, thông tin commit, issue, pull request, bình luận và file đính kèm.

### Trước mỗi lần push hoặc tải file lên

1. Kiểm tra đúng repo nhận code. Với Git, xem `git remote -v`, `git status`, `git diff` và `git diff --cached`; mở kiểm tra cả file mới và các commit chưa push. Các lệnh này không thay thế việc rà soát toàn bộ nội dung.
2. Hoàn thành [checklist trước khi đưa code lên](PRE_PUSH_CHECKLIST.md). Với lần đưa code đầu tiên hoặc nội dung chưa rõ, nhờ người phụ trách rà soát qua kênh nội bộ trước khi tải lên.
3. Chưa chắc nội dung có được phép chia sẻ hay không thì **dừng tải lên và hỏi người phụ trách**. Không dán nội dung đang nghi ngờ vào issue hoặc bình luận để hỏi.

Luôn giữ repo **Private**. Không sao chép code sang repo cá nhân và không chia sẻ tài khoản. Chỉ kết nối ứng dụng/dịch vụ bên ngoài sau khi được Owner chấp thuận. Việc cấp hoặc thay đổi quyền truy cập do Owner xử lý.

### Nếu đã lỡ đưa thông tin nhạy cảm lên

Dừng tải thêm và báo ngay cho Owner qua kênh nội bộ. Nếu lộ mật khẩu, token hoặc khóa, nhờ người có quyền thu hồi/thay ngay. Owner phối hợp xử lý lịch sử Git, file đính kèm và các bản sao liên quan; **chỉ xóa file ở bản hiện tại là chưa đủ**. Không chép lại thông tin nhạy cảm vào thông báo trên GitHub.

Checklist này là hướng dẫn kiểm tra thủ công, không tự động quét hoặc chặn push và không bảo đảm an toàn tuyệt đối.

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
