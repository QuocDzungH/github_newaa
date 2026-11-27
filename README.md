# SC-04: hỗ trợ xếp lịch trực

Công cụ chạy offline giúp người xếp lịch lập và kiểm tra lịch trực điều dưỡng theo các quy tắc của khoa. Công cụ đọc và ghi file Excel theo mẫu lịch đang dùng. Bộ giải là OR-Tools CP-SAT, chạy theo quy tắc, không dùng AI. **Toàn bộ dữ liệu trong repo là dữ liệu giả lập.**

## Thông tin dự án

- Mã nhóm: `SC-04`
- Mô tả demo: xếp lịch trực điều dưỡng nội trú trên dữ liệu giả lập. Có màn hình sửa lịch như Excel, bộ kiểm tra quy tắc độc lập, và xuất file Excel.
- Trạng thái: `Prototype`

### Thành viên và người hướng dẫn

| Thành viên | Vai trò |
| :-- | :-- |
| **Phạm Đình Bảo Khôi** | Tech Lead: Git repo, quản lý tiến độ. Đầu mối KHTH: ràng buộc phía KHTH. Kiểm tra bản thử. Hồ sơ đề xuất, báo cáo tuần, sign-off, checkpoint mentor. |
| **Hoàng Quốc Dũng** | Đầu mối Kế toán: làm bản thử (solver OR-Tools, đọc/ghi Excel) và dữ liệu giả lập. |
| **Lê Thị Duyên** | Đầu mối Khoa Sản: khảo sát quy trình, làm rõ ràng buộc, kiểm tra bản thử, đo trước/sau. |

- **Người hướng dẫn tại khoa:** Phạm Thị Thu Trang (Trưởng Phòng Kế toán), Chu Thanh Sơn (Trưởng Phòng KHTH), Thái Bằng (Trưởng Khoa Sản).
- **Mentor VinUni:** Nguyễn Vũ Linh (CECS). **Lead cơ sở:** Phạm Văn Thành.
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

Cần Python 3.11 trở lên. Chạy các lệnh dưới đây ở thư mục gốc của repo. Ứng dụng không cần biến môi trường, nên không cần file `.env`.

| Hệ điều hành | Cài đặt (một lần) |
| :-- | :-- |
| Windows | bấm đúp `app\setup.bat` (tạo `.venv`, cài thư viện, sinh dữ liệu giả lập) |
| Ubuntu / macOS | xem các lệnh bên dưới |

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
for s in binh_thuong thieu_nguoi lich_tu_xep; do
  .venv/bin/python -m synthetic.generator --scenario $s -o data/synthetic/vao_$s.xlsx
done
```

## Chạy demo

- **Màn hình web:** chạy `./app/run.sh` (Windows: `app\run.bat`), rồi mở `http://127.0.0.1:8501`. Màn hình chỉ mở trên máy này và không gửi thống kê sử dụng. Đăng nhập bằng tài khoản giả lập (mật khẩu `demo`; khung "Dùng thử bản demo" có 2 vai trò Xếp lịch và Nhân viên y tế), chọn khoa, chọn lịch Điều dưỡng hoặc Bác sĩ, mở kỳ Nháp, bấm **Xếp lịch giúp tôi**, rồi **Tải file Excel**. Lần mở đầu tiên app tạo dữ liệu giả lập, mất khoảng 20–30 giây.
- **Dùng thử với khoa** (dữ liệu giả lập, trên máy này): tải lại trang (F5) không bị đăng xuất; đặt biến môi trường `SC04_HIDE_DEMO_LOGIN=1` trước khi chạy để ẩn nút đăng nhập nhanh; người dùng đổi mật khẩu ở **Tài khoản của tôi**; quản trị tải file sao lưu ở **Sao lưu dữ liệu** trước và sau buổi thử.
- **Dòng lệnh:**

```bash
.venv/bin/python -m cli.xep_lich data/synthetic/vao_binh_thuong.xlsx -o data/synthetic/ket_qua_binh_thuong.xlsx
.venv/bin/python -m cli.xep_lich data/synthetic/vao_thieu_nguoi.xlsx -o data/synthetic/ket_qua_thieu_nguoi.xlsx
.venv/bin/python -m cli.xep_lich data/synthetic/vao_lich_tu_xep.xlsx --kiem-tra -o data/synthetic/ket_qua_kiem_tra.xlsx
```

Ba kịch bản cho kết quả sau:

| Kịch bản | Kết quả |
| :-- | :-- |
| Bình thường | Xếp được lịch trong khoảng 20 giây, đạt 11/11 quy tắc bắt buộc (gồm tối thiểu 44 giờ mỗi tuần) |
| Thiếu người | Báo không xếp được, nêu ngày và lý do |
| Lịch xếp tay | Chế độ kiểm tra, tìm ra 4 lỗi đã cài sẵn |

Từng bước chi tiết và cách xử lý lỗi: [docs/06_huong_dan_chay_demo.md](docs/06_huong_dan_chay_demo.md).

### Chức năng của màn hình web

| Vai trò | Chức năng |
| :-- | :-- |
| Người xếp lịch (Trưởng khoa, Điều dưỡng trưởng) | Kỳ lịch Nháp / Đã chốt; xếp và sửa lịch như Excel; điều chỉnh sau chốt (đổi ca, nghỉ đột xuất, ca trống, bổ sung người ngày sự kiện, ghi nhận CN bị gọi vào trực N); duyệt nghỉ (kèm phép năm còn lại); sổ giờ thừa và nghỉ bù (số dư đầu, điều chỉnh tay, báo quá hạn); danh sách nhân sự (thêm, bỏ, đổi thứ tự trong tua, năm vào làm); điều kiện xếp lịch của khoa (số người, giờ, giờ tối thiểu bắt buộc, phép năm, ngày lễ, ngày sự kiện); xuất Excel đúng mẫu (thêm sheet Kiem_tra, Thong_ke, Ghi_no) và CSV dạng bảng dài |
| Nhân viên | Lịch của tôi (.ics cho điện thoại); xin nghỉ, đổi ca, nguyện vọng ca; lịch cả khoa; giờ thừa, phép năm, số lần CN bị gọi |
| Quản trị | Các khoa và bộ quy tắc; tài khoản; gán vai trò; sao lưu, khôi phục, đặt lại dữ liệu demo |
| Mọi người | Đổi mật khẩu; đăng xuất khỏi các nơi khác |

Hai người cùng sửa một kỳ: người lưu trước được giữ; người lưu sau được báo, bảng tải bản mới và giữ các ô họ đang sửa để lưu lại. Các quy tắc khoa chưa xác nhận đều có nhãn "giả định" và nhiều quy tắc mặc định tắt. Danh sách: [docs/02_clinical_constraints.md](docs/02_clinical_constraints.md) mục 4b.

Chưa làm (cần thông tin hoặc phê duyệt): file nhập SAP đúng định dạng (KHTH chưa gửi định dạng; hiện có CSV dạng bảng dài), thông báo qua email/Zalo, đăng nhập SSO, lịch ngoại trú và lịch bác sĩ theo cấu trúc thật, mở app ra mạng.

## Kiểm tra

```bash
.venv/bin/python -m pytest -q
```

Kết quả đúng là 98 test pass, mất khoảng 4–5 phút. Nếu Windows báo `PermissionError`, thêm `--basetemp .pytest_tmp`.

## Cấu trúc thư mục

```text
roster_core/      Lõi xếp lịch: ràng buộc CP-SAT, mục tiêu, giải thích khi vô nghiệm,
                  validator độc lập (không import code solver), thống kê, kỳ lịch
io_excel/         Đọc và ghi file Excel theo mẫu lịch, giữ công thức và màu
cli/xep_lich.py   Chạy bằng dòng lệnh (--kiem-tra để kiểm tra lịch có sẵn)
app/              Màn hình Streamlit, bảng sửa như Excel (grid/), setup.bat, run.bat, run.sh
                  store.py = CSDL SQLite (giao dịch, tự nâng cấp CSDL cũ, sao lưu);
                  domain.py = nghiệp vụ và quyền (kiểm tra ở máy chủ); service.py = nối với lõi và Excel
rulesets/         Quy tắc và trọng số, mỗi khoa một file: khoa_san_dieu_duong.json (đã khảo sát),
                  khoa_*_gia_lap.json (5 khoa giả lập, nhóm tự đặt, chưa khoa nào xác nhận),
                  bac_si_gia_lap.json, duoc_si_gia_lap.json (lịch Bác sĩ, Dược sĩ giả lập),
                  mau_dieu_duong_noi_tru.json (bộ mẫu để sao chép cho khoa mới).
                  Người xếp lịch chỉnh thêm điều kiện của khoa trên màn hình (lưu trong CSDL, không sửa file)
synthetic/        Sinh dữ liệu giả lập
data/synthetic/   File giả lập do generator sinh ra
tests/            Test tự động
docs/             02 = đặc tả quy tắc, 04 = câu hỏi mở, 06 = hướng dẫn cài và kiểm thử
report/           Báo cáo tuần 1–3, câu hỏi còn mở cho khoa, đối chiếu tài liệu với ruleset
```

## Dữ liệu và cấu hình

- Chỉ dùng dữ liệu giả được tạo mới cho ví dụ và demo.
- Không commit mật khẩu, token, khóa, dữ liệu thật, địa chỉ hệ thống nội bộ hoặc thông tin nhận diện đơn vị.
- `.gitignore` hỗ trợ bỏ qua file chưa được theo dõi; không xóa file đã commit hoặc làm sạch lịch sử Git.
- Repo Private vẫn cần kiểm tra nội dung trước khi tải lên. Checklist không tự động chặn thao tác push.

## Cập nhật template

Repo được tạo từ template là repo độc lập. Các thay đổi của template về sau cần được rà soát và bổ sung riêng vào từng repo.
