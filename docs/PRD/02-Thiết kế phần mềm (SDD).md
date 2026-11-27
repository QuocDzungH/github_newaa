# PHẦN II. THIẾT KẾ PHẦN MỀM (SDD)

## 1. Mục tiêu và lựa chọn thiết kế

SC-04 là nguyên mẫu hỗ trợ lập, kiểm tra và điều chỉnh lịch trực theo bộ quy tắc của từng đơn vị lịch. Nguyên mẫu có hai điểm vào là giao diện web Streamlit và công cụ dòng lệnh Python. Cả hai dùng chung cấu trúc bài toán, bộ giải OR-Tools CP-SAT, bộ kiểm tra độc lập và trình nhập, xuất bảng tính. Bản mô tả đối chiếu với mã nguồn trong thư mục làm việc SC-04 tại ngày 27/11/2026, gồm các thay đổi cục bộ trên commit 334ba9c.

| Quyết định thiết kế | Cách thực hiện |
| --- | --- |
| Tách tối ưu với kiểm tra | CP-SAT tạo phương án. Validator duyệt lại mã ca, định biên, ca kề nhau và các điều kiện khác bằng mã Python độc lập với mô hình CP-SAT. |
| Dữ liệu làm việc lưu cục bộ | Ứng dụng web lưu lịch, tài khoản thử và nghiệp vụ trong SQLite. CLI nhận, xuất file theo đường dẫn và dùng bộ quy tắc JSON được chỉ định. |
| Bảo toàn định dạng mẫu Excel | Giữ workbook nền và ánh xạ dòng, cột khi cập nhật lịch. Dữ liệu kỳ trên web lưu tách khỏi các ô trong workbook nền. |
| Kiểm soát công bố | Người xếp lịch lưu và chốt kỳ. Trang dành cho nhân viên chọn kỳ đã chốt. Điều chỉnh lịch chốt có quy trình riêng. |
| Cấu hình theo đơn vị lịch | Đơn vị là một cặp khoa và chức danh. Bộ quy tắc hiệu lực được ghép từ file gốc và dữ liệu điều chỉnh của đơn vị. |

Phạm vi áp dụng là bản thử nghiệm trên dữ liệu giả lập. Tình trạng xác nhận quy tắc được đọc từ hồ sơ của từng bộ quy tắc. Bộ Khoa Sản v2 mô tả việc xác nhận một phần. Các giá trị còn ghi giả định, các bộ mẫu và các bộ giả lập cần tiếp tục được đối chiếu với đơn vị nghiệp vụ.

## 2. Thành phần và ranh giới triển khai

### 2.1. Trách nhiệm thành phần

| Thành phần | Mô-đun chính | Trách nhiệm |
| --- | --- | --- |
| Giao diện web | app/streamlit_app.py, app/pages_xep.py, app/pages_xem.py, app/pages_admin.py, app/pages_account.py | Đăng nhập, điều hướng theo vai trò, hiển thị biểu mẫu, bảng lịch, kết quả kiểm tra, đổi mật khẩu và tải tệp. |
| Lưới lịch | app/grid/__init__.py, app/grid/roster_grid.js, app/grid/roster_grid.css | Nhận trạng thái bảng, hiển thị thay đổi ngay trên trình duyệt, gửi lại phần sửa cho Streamlit. |
| Nghiệp vụ máy chủ | app/domain.py | Kiểm tra quyền, xử lý trạng thái kỳ, yêu cầu nghỉ và đổi ca, thông báo, phiên bản và lịch sử sửa. |
| Điều phối tài liệu lịch | app/service.py | Mở bảng tính, chuẩn hóa thao tác sửa, dựng bài toán kiểm tra hoặc bài toán xếp, gọi bộ giải, chuẩn bị dữ liệu xuất. |
| Mô hình và bộ giải | roster_core/models.py, data_builder.py, optimizer.py, constraints.py, objective.py, explain.py | Định nghĩa bài toán, biến quyết định, ràng buộc, mục tiêu và giải thích khi không xếp được. |
| Kiểm tra và thống kê | roster_core/validator.py, fairness.py, preferences.py, period.py | Kiểm tra lịch, tính giờ và phân bố ca, đánh giá nguyện vọng và xác định kỳ. |
| Lưu trữ web | app/store.py | Lược đồ SQLite, chuyển đổi JSON, kết nối, giao dịch, sao lưu và khôi phục. |
| Excel và CLI | io_excel/reader.py, template.py, writer.py, cli/xep_lich.py | Đọc và tạo workbook theo mẫu, ghi kết quả và cung cấp điểm vào dòng lệnh. |
| Cấu hình và dữ liệu thử | rulesets/*.json, synthetic/generator.py, data/synthetic/ | Bộ quy tắc gốc, bộ sinh và các bảng tính giả lập để chạy demo. |

### 2.2. Ranh giới thực thi và phụ thuộc

Trình duyệt hiển thị Streamlit và chạy thành phần lưới JavaScript. Nghiệp vụ, xếp lịch, kiểm tra, đọc ghi tệp và SQLite chạy trong tiến trình Python trên máy chủ. Ứng dụng web trao đổi dữ liệu với tiến trình Streamlit. CLI gọi trực tiếp các mô-đun Python và thao tác tệp trong hệ thống tệp.

Với Web, trang làm việc gọi hàm nghiệp vụ theo người dùng và đơn vị hiện hành. Các thao tác đọc và ghi SQLite đi qua app/store.py. Tính toán lịch nhận đối tượng Problem và trả Result, có thể dùng từ CLI mà không cần tải giao diện. Xử lý Excel dùng openpyxl. Kiểm tra lịch và phép tính thống kê dùng dữ liệu chuẩn hóa. Phần mềm hiện dùng bài toán tối ưu ràng buộc, không phụ thuộc vào mô hình AI, dịch vụ đám mây hoặc API tích hợp bệnh viện.

## 3. Thiết kế bộ xếp và kiểm tra lịch

### 3.1. Dựng bài toán và ràng buộc

Dữ liệu RawRoster được kiểm tra và ghép với Ruleset thành Problem. Mã nhân sự được phân loại theo biểu thức chính quy của bộ quy tắc. Với đơn vị áp dụng cọc, thứ tự dòng bên dưới Lead quyết định nhóm và cọc. Chỉ số ngày trong bài toán bắt đầu từ 0 và được ánh xạ ngược sang ngày thực tế và cột Excel.

| Thành phần mô hình | Thiết kế hiện tại |
| --- | --- |
| Biến ca | Biến nhị phân theo bộ ba mã người, chỉ số ngày, mã ca. Nội trú có D, N, AD và CN. Nhân sự dự phòng có D và N. Mỗi ô có tối đa một mã do máy gán. |
| Ô giữ nguyên và ô khóa trống | Phương án xếp giữ các ô đã ghim theo cấu hình, gồm các ô có sẵn khi nhập. Ô người dùng xóa và ghim rỗng được chuyển vào blocked. Giá trị dòng cố định được lấy từ đầu vào. |
| Định biên | Đếm số người D và N theo ngày, tối thiểu Lead và đúng số người CN. Ngày sự kiện có thể có nhu cầu D, N riêng. Người được gọi từ CN vào làm N vẫn tính vào CN và được loại khỏi quân số tua N. |
| Cọc kinh nghiệm | Khi bật, `add_tier_seats` tạo biến gán người vào từng chỗ cọc của tua D, N. Mô hình chính yêu cầu mỗi chỗ có đúng một người. Khi nhu cầu không vượt số chỗ cọc, mỗi người trong tua phải ngồi đúng một chỗ phù hợp. Khi nhu cầu vượt số chỗ, mỗi người ngồi tối đa một chỗ và người bổ sung có thể đứng ngoài các chỗ cọc. Chỗ đầu dành cho Lead hoặc người được phép thay. Ca CN được gọi vào N vẫn ở ngoài tua N. |
| Trình tự và hành chính | Nghỉ ban ngày sau N nếu quy tắc bật, kể cả ranh giới giữa hai kỳ. Có số người làm AD tối thiểu vào Chủ nhật và ngày lễ, và người nội trú làm AD bù khi nhân sự hành chính nghỉ nếu cấu hình bật. |
| Giờ tối thiểu | Có thể đặt giới hạn giờ tối thiểu mỗi kỳ thành ràng buộc cứng cho nội trú. Khoảng giờ kỳ và tuần cũng được dùng để tính cảnh báo và điểm mục tiêu. |

Căn cứ triển khai gồm roster_core/data_builder.py, roster_core/constraints.py và các bảng JSON tại rulesets/.

### 3.2. Mục tiêu và trạng thái bộ giải

CP-SAT cực tiểu hóa tổng điểm phạt. Các nhóm phạt gồm gọi dự phòng, lệch số người làm AD, CN không theo sau ca N, lệch nhóm với Lead, thay khác cọc, lệch mục tiêu giờ và khoảng giờ, chênh số ca giữa nhân sự, nguyện vọng chưa đạt. Trọng số lấy từ Ruleset. Nhịp D, N, nghỉ, nghỉ được đưa vào như gợi ý khởi tạo, có thể nối pha từ hai ngày cuối kỳ trước. Trình xử lý nút xếp truyền cả nguyện vọng lẫn mục tiêu giờ riêng theo số dư nghỉ bù khi cấu hình bật.

| Kết quả | Xử lý |
| --- | --- |
| OPTIMAL | Ghép ô cố định với ô bộ giải trả về. Theo CP-SAT, đã chứng minh tối ưu theo hàm mục tiêu. Kiểm tra lịch ghép bằng validator. |
| FEASIBLE | Ghép và kiểm tra lịch có nghiệm. Bộ giải chưa chứng minh được giá trị tối ưu. |
| INFEASIBLE | Giữ nguyên bảng đang sửa. Có thể nhận giải thích từ kiểm tra sơ bộ hoặc lượt giải chẩn đoán với biến thiếu người và thiếu giờ. |
| UNKNOWN | Chưa có kết luận khả thi trong lượt giải. Hiển thị trạng thái để người dùng rà dữ liệu hoặc thay đổi thời gian chạy. |
| MODEL_INVALID | Bài toán không hợp lệ. Lỗi đầu vào theo dòng, cột được báo từ data_builder hoặc reader. CLI dùng cùng nhãn khi nhận InputError. |

Kiểm tra sơ bộ tìm thiếu nhân sự, thiếu người đứng đầu, xung đột ô điền sẵn và bất khả thi về giờ tối thiểu. Khi bộ giải báo vô nghiệm, lượt chẩn đoán có thể chạy với giới hạn thời gian riêng bằng giới hạn đã dùng cho lượt chính. Thời gian cấu hình là ngân sách cho từng lượt giải. Giá trị wall_time được gán trước khi chạy chẩn đoán. Lịch nới ràng buộc dùng để diễn giải kết quả, còn dữ liệu ghi ra dưới dạng lịch đến từ nghiệm của mô hình chính.

### 3.3. Kiểm tra độc lập

Validator sử dụng Problem và lưới ca, trả danh sách Violation gồm mã quy tắc, mức độ, diễn giải, mã người và chỉ số ngày nếu có. Mã V1–V11 biểu thị kiểm tra bắt buộc có điều kiện kích hoạt theo bộ quy tắc. W1, W2, W5 và W6 là các cảnh báo về giờ, định biên AD, dự phòng và giờ tuần. Thống kê tại summary có thể lấy danh sách quy tắc hiệu lực từ Ruleset.

Sau khi xếp, validator so sánh cả dữ liệu điền sẵn, kể cả ô bị khóa trống và dòng cố định. Chế độ check_only kiểm lịch hiện tại hoặc lịch tự xếp mà không so với một lưới đầu vào khác. Kết quả kiểm là căn cứ hiển thị, cảnh báo và xác nhận riêng khi chốt. Giao diện không chặn lưu nháp chỉ vì lịch còn vi phạm.

## 4. Thiết kế xử lý và vòng đời

### 4.1. Tạo, sửa và chốt kỳ lịch

| Bước | Thực hiện và dữ liệu ghi |
| --- | --- |
| Tạo kỳ | Hàm nghiệp vụ kiểm quyền XEP_LICH, dựng RosterDoc từ Excel tải lên, kỳ kế tiếp hoặc nhân sự giả lập, rồi thêm bản ghi draft. Kiểm tra trùng khoảng ngày và thêm kỳ nằm cùng giao dịch. |
| Chuẩn bị kỳ kế tiếp | Lấy kỳ mới nhất của đơn vị. Kỳ mới bắt đầu ngay sau kỳ trước và dài một tháng theo quy ước lịch. Mặc định dùng kỳ 26–25 khi chưa có kỳ. Tiếp tục danh sách nhân sự và mẫu ca theo thứ của dòng cố định, mang tối đa hai ngày lịch sử sang Thang_truoc. |
| Sửa lưới | Trình duyệt gửi phần sửa, Python chuẩn hóa và kiểm tra lịch đang hiển thị. Lưu nháp ghi grid, pinned, blocked, fills và nhật ký các ô đổi. Kết quả xếp đề xuất nằm trên lưới cho đến khi người dùng lưu. Thời gian xếp có thể được ghi khi nhận phương án. |
| Chốt | Phải lưu phần sửa đang hiển thị trước khi chốt. Kiểm tra lại lịch lưu. Nếu có lỗi bắt buộc, giao diện yêu cầu xác nhận. Sau khi ghi trạng thái locked, kỳ xuất hiện với vai trò xem. |
| Mở lại chốt | Người xếp lịch nhập lý do. Trạng thái trở về draft, nhật ký có lý do. Kỳ này không xuất hiện trong danh sách lịch đã chốt. |

Nguồn chính gồm app/pages_xep.py, app/domain.py và roster_core/period.py. Kỳ tạo bằng dữ liệu giả lập có thể chọn khoảng 1–62 ngày. File nhập được kiểm tra ngày liền nhau và không đè vào kỳ hiện có của cùng đơn vị.

### 4.2. Phiên bản và giao dịch

Mỗi bản ghi kỳ có token version 12 ký tự hex. Các thao tác ghi lưới và ghi danh sách nhân sự thay token. Khi caller cung cấp base_version, hàm nghiệp vụ so nó với version hiện tại trong giao dịch và trả Conflict nếu khác. Màn hình truyền token khi lưu nháp, chốt và áp dụng các thay đổi sau chốt có bản xem trước, gồm duyệt đổi ca, điền ca trống, bổ sung sự kiện và ghi gọi vào N. Chốt và mở lại chốt cập nhật trạng thái. Một số thao tác nội bộ khác kiểm tra trạng thái và quyền mà không nhận base_version.

Nếu bản lưu đã đổi khi dựng lại lưới nháp, trình xử lý giao diện ghép phần đang sửa theo mã nhân sự sang số dòng mới. Hệ thống giữ phần sửa chưa lưu của người còn trong lịch, chỉ ra những ô hai bên cùng sửa và chờ người dùng xem lại trước khi lưu.

Giao dịch dùng lại kết nối của luồng hiện tại qua threading.local. RLock tuần tự hóa thao tác trong một tiến trình Python. Thao tác ghi nhiều bảng thực hiện trong cùng giao dịch ở các luồng như lưu nháp, duyệt nghỉ, áp dụng điều chỉnh hoặc ghi trạng thái yêu cầu đổi ca. SQLite commit khi khối chạy xong và rollback khi có lỗi. Thiết kế khóa ở cấp tiến trình không tương đương cơ chế điều phối giữa nhiều tiến trình.

### 4.3. Điều chỉnh lịch đã chốt

Điều chỉnh trực tiếp kiểm tra quyền XEP_LICH, trạng thái locked và chặn ngày đã qua. Hàm so tập lỗi bắt buộc trước và sau theo bộ ba mã quy tắc, mã người, ngày. Nếu xuất hiện lỗi mới, hàm trả NeedConfirm. Khi chấp nhận, giao dịch ghi bản lịch mới, tập ô adjusted, nhật ký và thông báo cho từng người liên quan.

Gợi ý người thay lấy ứng viên nội trú và dự phòng đang trống hoặc đang AD. Thứ tự ưu tiên lần lượt theo số lỗi mới, khoảng cách cọc, loại dự phòng và chênh giờ so với định mức. Gợi ý thay ca dùng bản xem trước, sau đó người xếp lịch quyết định áp dụng.

Hàm nghiệp vụ record_call_in thay CN bằng N cho ngày hôm nay hoặc đã qua của kỳ chốt, lưu cờ called_in và màu xanh. Người đó vẫn được tính là CN của ngày và được tính giờ làm N. Tab CN bị gọi vào trực cho xem lỗi mới, xác nhận, ghi, hủy và đếm số lần theo từng người. Tab Ngày sự kiện phát hiện ca thiếu so với số cần và cho xem trước việc bổ sung người.

### 4.4. Đề nghị nghỉ, nguyện vọng và đổi ca

| Quy trình | Điều kiện và chuyển trạng thái |
| --- | --- |
| Đề nghị nghỉ | Nhân viên có mã gán gửi yêu cầu pending. Yêu cầu sau hạn được gắn cờ late. Người gửi có thể rút khi còn chờ. Người xếp lịch duyệt hoặc từ chối. Kỳ nháp được điền mã nghỉ. Với kỳ đã chốt, duyệt cập nhật các ngày còn hiệu lực và tạo vacancy nếu làm trống ca D hoặc N. Nếu kỳ chưa tạo, hệ thống thông báo để người xếp lịch nhập ngày nghỉ khi tạo kỳ. |
| Điền ca trống | Người xếp lịch chọn người thay trên trang điều chỉnh. Hàm fill_vacancy áp dụng thay đổi lịch qua luồng sau chốt rồi cập nhật cờ filled. |
| Nguyện vọng ca | Mỗi mã người, mỗi đơn vị, mỗi ngày có một bản ghi. Gửi mới cùng ngày thay dữ liệu trước. Gửi từ ngày mai cho kỳ nháp và trong hạn mức của khoa. Máy chỉ dùng vào hàm phạt. |
| Nhường hoặc đổi ca | Nhân viên chọn ca D hoặc N trong kỳ đã chốt, cùng người nhận. Nếu nhận lại ca, ca nhận lại thuộc cùng kỳ. Yêu cầu bắt đầu wait_peer. Đồng nghiệp đồng ý thì chuyển wait_mgr, từ chối thì rejected. |
| Quyết định đổi ca | Người xếp lịch duyệt từ wait_mgr, áp dụng thay đổi trên lịch chốt và cập nhật approved. Từ chối chuyển rejected. Người đề nghị có thể rút khi ở một trong hai trạng thái chờ. Hai bên nhận thông báo khi lịch thay đổi hoặc khi người xếp lịch từ chối. |

Yêu cầu và việc áp dụng lịch được lưu trong cùng cơ sở dữ liệu. Ca trống được phân biệt với yêu cầu nghỉ đã duyệt. Phiếu đổi trực là tệp Excel có chỗ ký theo mẫu demo, không thực hiện ký điện tử.

### 4.5. Tính giờ thừa và nghỉ bù

Hàm overtime đọc các kỳ đã chốt theo ngày bắt đầu, có tùy chọn tính cả nháp trong tầng nghiệp vụ. Với mỗi người thuộc nhóm được máy xếp, hàm tính giờ theo mã ca, định mức theo ngày làm việc và giờ NB theo Ruleset. Chênh lệch kỳ bằng giờ tính trừ giờ nghỉ bù trừ định mức. Số dư cuối kỳ bằng số dư đầu kỳ cộng chênh lệch và điều chỉnh tay. Phần bù giờ dùng số dư cũ theo thứ tự năm và đánh dấu phần còn lại quá hạn theo tham số của đơn vị. Cách tính và hạn nghỉ bù mang tính giả định cho demo.

Trang Giờ thừa, nghỉ bù hiển thị bảng số dư, biểu đồ, cảnh báo quá hạn và chi tiết từng kỳ. Người xếp lịch có thể nhập số dư đầu, thêm hoặc xóa điều chỉnh tay theo kỳ đã chốt. Mỗi điều chỉnh cần ghi lý do. Có lựa chọn đưa kỳ nháp vào phần dự kiến, phân biệt với số dư đã chốt.

LedgerRow có trường đặt tên cho kỳ, giờ tính, giờ nghỉ bù, định mức, chênh lệch, điều chỉnh, số dư và tình trạng quá hạn. Lịch của tôi hiển thị số dư đầu và cuối kỳ nếu có, kèm các ngày trực CN được gọi vào N. Trang Giờ, phép của tôi tổng hợp giờ thừa kỳ chốt, số lần gọi trong năm, số giờ quá hạn và mức phép của tài khoản được gán mã nhân sự.

### 4.6. Quản lý nhân sự và năm vào làm

Trang Nhân sự cho xem danh sách theo kỳ và chỉ sửa danh sách ở kỳ nháp. Người xếp lịch có thể thêm hoặc bỏ mã người, đổi vị trí và sửa chức danh. Nghiệp vụ dựng lại workbook nền, giữ dữ liệu của mã người còn trong danh sách, đổi phiên bản và ghi nhật ký. Vị trí dòng có ảnh hưởng đến việc phân tua và cọc. Trước khi bỏ người, trang liệt kê hệ quả như ca đã điền hoặc liên kết với tài khoản. Việc gán vai trò cho mã mới thực hiện ở nhóm trang quản trị.

Trước khi dựng workbook, `add_staff` và `set_staff_title` gọi `_clean_title` để gộp khoảng trắng và bỏ khoảng trắng đầu, cuối. Hàm báo lỗi nghiệp vụ nếu chức danh dài hơn 30 ký tự hoặc ký tự đầu sau chuẩn hóa là `=`, `+`, `-` hoặc `@`. Khi thêm mới mà để trống, hệ thống có thể lấy chức danh của dòng ngay trước nếu cùng loại nhân sự.

Năm vào làm lưu theo cặp đơn vị và mã người, dùng cùng tham số phép cơ bản và bước thâm niên để tính số ngày phép. Ngày đã dùng được đếm theo ô P trên lịch và ngày trong đề nghị P đã duyệt nếu chưa có kỳ chứa ngày đó. Ngày P đang chờ được tính riêng sau khi loại ngày đã dùng. Số phép còn lại hiển thị ở mục Xin nghỉ và trang Giờ, phép của tôi. Quy tắc cộng phép và định mức là cấu hình của bản thử nghiệm.

## 5. Thiết kế giao diện người dùng

### 5.1. Danh mục trang và điều hướng

| Trang hoặc nhóm trang | Đường dẫn Streamlit | Vai trò và chức năng chính |
| --- | --- | --- |
| Đăng nhập và chọn khoa | dang-nhap, chon-khoa | Đăng nhập demo, nhóm các đơn vị theo khoa, chọn chức danh nếu có nhiều đơn vị. |
| Các kỳ lịch, Xếp / sửa lịch | ky-lich, xep-lich | XEP_LICH tạo và chọn kỳ, sửa lưới, xếp tự động, kiểm tra, lưu, chốt và mở lại chốt. |
| Điều chỉnh sau chốt, Yêu cầu nghỉ | dieu-chinh, duyet-nghi | XEP_LICH xem việc chờ, xem trước thay đổi và xử lý nghỉ, thay ca, đổi ca. |
| Giờ thừa, nghỉ bù, Nhập / xuất Excel, Điều kiện xếp lịch | gio-thua, excel, dieu-kien | XEP_LICH truy cập chức năng giờ, nhập xuất và tùy chỉnh tham số bộ quy tắc. |
| Nhân sự | nhan-su | XEP_LICH xem danh sách theo kỳ, sửa danh sách ở kỳ nháp và nhập năm vào làm. |
| Lịch của tôi, Yêu cầu của tôi | lich-cua-toi, yeu-cau | XEM tra lịch chốt, thông báo và yêu cầu cá nhân. Chức năng cá nhân cần mã nhân viên. |
| Lịch cả khoa, Giờ, phép của tôi | lich-ca-khoa, gio-cua-toi | XEM tra lịch đã chốt của đơn vị, giờ thừa, phép năm và số lần CN được gọi vào N. |
| Các khoa, Tài khoản, Gán vai trò, Sao lưu dữ liệu | khoa, tai-khoan, gan-vai-tro, du-lieu | Quản trị xem đơn vị lịch, đặt bộ quy tắc, quản lý tài khoản, gán vai trò và sao lưu. |
| Tài khoản của tôi | tai-khoan-cua-toi | Các vai trò đổi mật khẩu và thu hồi phiên ở nơi khác. |

Quản trị đi vào nhóm trang riêng. Với vai trò nghiệp vụ, giao diện tự chọn đơn vị nếu tài khoản chỉ có một phân công. Phân công và bộ quy tắc được đọc lại khi dựng lại trang. Người có nhiều đơn vị có nút Đổi khoa. Nhân viên được đưa đến kỳ chốt chứa ngày hiện tại, kỳ chốt sắp tới hoặc kỳ chốt mới nhất, theo thứ tự ưu tiên.

### 5.2. Bố cục và tương tác của lưới

Trang xếp lịch có thông tin kỳ và trạng thái, vùng thao tác, thiết lập thời gian giải, thống kê, lưới ca, quy tắc và nhật ký. Lưới có mã người, chức danh, cột ngày, dữ liệu kỳ trước khi có và tổng giờ. Lỗi bắt buộc được đánh dấu ở ô hoặc cột ngày. Người dùng có thể nhập mã, chọn vùng, kéo điền, sao chép, dán, hoàn tác và tô màu ghi chú. Giao diện đổi sang chế độ chỉ xem khi kỳ đã chốt.

Bảng lịch mới yêu cầu lưu nháp trước khi chốt nếu còn thay đổi mã ca. Nút tải trên trang xếp nháp có thể xuất dữ liệu đang hiển thị, trong khi trang Nhập / xuất Excel tải bản đang lưu. Trang điều chỉnh dùng bảng đối chiếu thay đổi trước và sau. Để áp dụng khi có lỗi mới, phải chọn xác nhận.

## 6. Thiết kế dữ liệu

### 6.1. Mô hình dữ liệu quan hệ

SQLite lưu 18 bảng nghiệp vụ, tổ chức quanh account, dept và period. Một tài khoản liên kết với nhiều đơn vị qua assignment. Một đơn vị có nhiều kỳ lịch, yêu cầu, thông báo và tham số. Một kỳ có nhiều dòng nhật ký, ca trống, yêu cầu đổi ca và điều chỉnh giờ. Mã nhân sự trong lịch nằm trong workbook nguồn và lưới. Cặp dept, staff dùng để liên kết dữ liệu cá nhân về mặt nghiệp vụ. Lược đồ hiện dùng khóa chính và một số ràng buộc UNIQUE. Các liên kết này được thực thi bằng nghiệp vụ và các câu truy vấn, vì DDL chưa khai báo khóa ngoại.

### 6.2. Danh mục bảng và dữ liệu chính

| Bảng | Khóa và trường chính | Ý nghĩa |
| --- | --- | --- |
| dept | id, name duy nhất, ruleset | Đơn vị lịch và mã bộ quy tắc gốc. |
| dept_group | dept, khoa, chuc_danh | Nhóm hiển thị theo khoa. Chức danh BS, DD hoặc DS. |
| account | username, display, pw_hash, salt, active, locked, fails, is_admin, locked_at | Tài khoản, băm mật khẩu và trạng thái truy cập. |
| session | token_hash, username, created, expires, dept | Phiên web được xác nhận ở máy chủ, có thể lưu đơn vị đang làm việc. |
| assignment | username + dept, role, staff | Vai trò XEP_LICH hoặc XEM và mã nhân viên liên kết. |
| period | id, dept, start, end, status, source, grid, version | Kỳ lịch với file nền, lưới hiện tại và trạng thái công bố. |
| leave_req | id, dept, staff, start, end, code, reason, created, status, late, note, decided_by, decided_at | Đề nghị nghỉ, lý do, trạng thái và quyết định. |
| swap_req | id, dept, period, kind, from_staff, to_staff, give_day, take_day, reason, created, status, note, decided_by, decided_at | Đổi hoặc nhường ca. take_day có thể rỗng với nhường ca. |
| vacancy | id, period, day, shift, left_staff, filled | Chỉ số ngày, ca do nghỉ để lại và trạng thái đã có người thay. |
| notice | id, dept, staff, text, created, seen | Thông báo trong ứng dụng và cờ đã đọc. |
| dept_rule | dept, data, updated, by | Điều kiện do đơn vị đặt, lưu JSON và thông tin người cập nhật. |
| dept_holiday | dept + day, name, updated, by | Ngày lễ bổ sung theo đơn vị. |
| event_day | dept + day, d_need, n_need, note, updated, by | Nhu cầu bổ sung ca D, N vào ngày sự kiện. |
| pref | id, dept, staff, day, kind, note, created | Nguyện vọng, duy nhất theo bộ dept, staff, day. |
| edit_log | id, period, at, by, staff, day, before, after, reason | Nhật ký thay đổi theo ô hoặc sự kiện nghiệp vụ. |
| staff_profile | dept + staff, start_year, note | Hồ sơ tối thiểu phục vụ tính thâm niên. |
| ot_opening | dept + staff, hours, note, updated, by | Số dư giờ đầu kỳ đầu tiên. |
| ot_adjust | id, dept, staff, period, hours, reason, at, by | Điều chỉnh giờ thủ công theo kỳ. |

Ngày nghiệp vụ lưu ISO YYYY-MM-DD. Trường thời gian sử dụng chuỗi thời gian cục bộ theo hàm ghi tương ứng. Nhiều bảng lấy id tự tăng. Trường staff là mã nghiệp vụ chứ không phải khóa chính toàn hệ thống.

### 6.3. Chi tiết bản ghi kỳ

| Trường | Kiểu lưu | Công dụng |
| --- | --- | --- |
| id, dept, start, end | INTEGER, TEXT | Mã kỳ, đơn vị sở hữu và khoảng ngày gồm hai đầu. |
| status, locked_by, locked_at | TEXT | draft hoặc locked, người và thời điểm chốt. |
| name, source | TEXT, BLOB | Tên file và nội dung workbook làm nền. |
| grid, fills | TEXT, JSON | Dãy bộ ba gồm mã người, chỉ số ngày, mã ca hoặc mã màu. |
| pinned, blocked, adjusted, called_in | TEXT, JSON | Các dãy cặp mã người và ngày. Tương ứng ô ghim, ô khóa trống, ô sửa sau chốt và ô CN gọi vào N. |
| origin, note | TEXT | Dấu vết nguồn và ghi chú ngắn của tài liệu lịch. |
| solve_sec | REAL | Thời gian giải đã ghi cho kỳ. |
| version, saved_at, saved_by | TEXT | Token phiên bản lưới, thời điểm và người lưu gần nhất. |

### 6.4. Bộ quy tắc, tương thích và lưu trữ

Ruleset JSON yêu cầu các nhóm shift_hours, leave_codes, leave_hours, staff_groups, coverage, hard_rules, ad_target, hours_target, weights và solver. Các nhóm tiers, preferences, leave_policy, ot_ledger và events được sử dụng khi có cấu hình hoặc khi nghiệp vụ cung cấp giá trị mặc định. Bộ gốc được lựa chọn theo mã file. Quy tắc hiệu lực hợp nhất dữ liệu override, danh sách ngày lễ và sự kiện của đơn vị. Do quy tắc được dựng lại khi mở kỳ, thay đổi tham số có thể tác động cả việc kiểm tra kỳ đã chốt. Bản ghi period không chụp lại toàn bộ quy tắc tại thời điểm chốt.

Trang Điều kiện xếp lịch hiển thị giá trị gốc và giá trị tùy chỉnh, cho phép lưu hoặc khôi phục tham số. Cùng trang tiếp nhận ngày lễ bổ sung và ngày sự kiện với nhu cầu riêng cho ca D và N. Ngày sự kiện của kỳ nháp đi vào lần xếp kế tiếp. Ngày sự kiện trên kỳ chốt có thể tạo mục cần bổ sung ở trang Điều chỉnh sau chốt.

Các tệp `khoa_san_dieu_duong.json` và `mau_dieu_duong_noi_tru.json` khai báo rõ những giá trị gốc sau. Các tham số phép năm và nghỉ bù được đánh dấu giả định. Nguồn giải thích nghiệp vụ và trạng thái xác nhận nằm tại `docs/02_clinical_constraints.md`.

| Cấu hình | Giá trị gốc và cách dùng |
| --- | --- |
| `hard_rules.min_hours_hard` | Tắt. Khi bật, mức tối thiểu lấy từ `hours_target.min_hours` và vi phạm được báo theo V11. |
| `leave_policy` | 12 ngày cơ bản theo năm dương lịch. Mặc định cộng 1 ngày sau mỗi 5 năm tính từ năm vào làm. Hạn gửi dùng ngày 10 của tháng bắt đầu kỳ. Phép tồn từ năm trước không được cộng sang. |
| `ot_ledger` | Tắt ưu tiên nghỉ bù khi tự xếp. Khi bật, mục tiêu giờ riêng có thể giảm tối đa 16 giờ so với định mức, dựa trên số dư trước kỳ và trong giới hạn giờ tối thiểu. Giờ thừa năm trước còn lại sau kỳ tháng 3 được báo quá hạn. |

Lược đồ hiện tại dùng PRAGMA user_version = 2. Khi mở bản cũ, ứng dụng tạo bảng còn thiếu nếu cần, thêm locked_at của account cùng saved_at, saved_by và called_in của period, rồi cập nhật phiên bản lược đồ. Dữ liệu JSON chuyển trở lại tập cặp hoặc ánh xạ khi đọc. Dữ liệu gốc và file backup trên đĩa chứa toàn bộ thông tin demo.

## 7. Thiết kế giao diện và định dạng tệp

### 7.1. Giao diện nội bộ

| Điểm vào | Đầu vào và đầu ra chính |
| --- | --- |
| svc.open_roster | Tên và nội dung tệp, bộ quy tắc, điều chỉnh. Trả RosterDoc với RawRoster, SheetLayout, lưới, ô ghim, màu và cờ gọi vào N. |
| svc.with_edits | RosterDoc và phần sửa. Trả lịch đã áp dụng các chỉ số ô, mã ca, giá trị ghim và màu hợp lệ. |
| svc.problem_of | Lịch đang mở và chế độ dựng bài toán. Dùng toàn bộ lưới khi kiểm tra hoặc chỉ giữ dòng cố định và ô đã ghim khi xếp. |
| solve và validate | solve nhận Problem và thời gian tùy chọn, trả Result. validate nhận Problem và lưới, trả danh sách Violation. |
| svc.solve_doc và svc.check | Chuyển gọi từ màn hình sang bộ giải hoặc validator. SolveOutcome có phương án mới nếu thành công, trạng thái và lỗi kiểm tra. |
| dm.save_draft, dm.lock, dm.apply_after_lock | Nhận người thao tác, mã kỳ, dữ liệu sửa hoặc cờ xác nhận. Có điểm nhận phiên bản gốc tùy chọn. Ném lỗi khi trạng thái, quyền hoặc xác nhận không phù hợp. |
| svc.export_doc, svc.export_csv, dm.ics | Tạo nội dung nhị phân XLSX, CSV hoặc ICS. Các trang liên quan cung cấp các nút tải tương ứng. |

Giao diện thành phần lưới nhận doc_id, ngày, dòng, mã ca, giờ, toàn bộ ô, ghim, màu, định biên, cờ called và dấu lỗi. Dữ liệu trả về chia thành cells và fills. Khóa ô ghép chỉ số dòng và chỉ số ngày bằng dấu gạch đứng. cells mang cặp mã ca và cờ ghim. fills mang mã RRGGBB hoặc chuỗi trống để xóa màu. Máy chủ kiểm chỉ số trong biên, mã thuộc bộ quy tắc và màu đúng dạng trước khi nhập vào RosterDoc.

### 7.2. Giao diện dòng lệnh

Điểm chạy là python -m cli.xep_lich. Đối số bắt buộc là đường dẫn XLSX. Tùy chọn -o hoặc --out chỉ đường dẫn xuất. Nếu bỏ qua, chương trình dùng hậu tố _ket_qua.xlsx cạnh tệp nguồn. --ruleset chỉ file JSON, mặc định bộ khoa_san_dieu_duong.json. --time-limit chỉ ngân sách giải tính theo giây. --kiem-tra kiểm lịch có sẵn và bỏ qua bước tối ưu.

| Mã thoát | Ý nghĩa |
| --- | --- |
| 0 | OPTIMAL, FEASIBLE hoặc KIEM_TRA_DAT. Hai trạng thái đầu phản ánh trạng thái bộ giải, còn lỗi kiểm tra chi tiết vẫn được in nếu có. |
| 1 | Có trạng thái kết quả khác, bao gồm KIEM_TRA_LOI, INFEASIBLE, UNKNOWN hoặc MODEL_INVALID từ bộ giải. |
| 2 | InputError có danh sách lỗi dữ liệu hoặc lỗi cú pháp tham số do argparse xử lý. |

CLI in trạng thái, thời gian và giải thích, kèm kết quả kiểm tra và thống kê khi có lưới. File được ghi nếu có lưới hoặc có giải thích. Khi vô nghiệm, workbook báo cáo vẫn có thể hiện số quy tắc đạt dựa trên danh sách vi phạm rỗng vì chưa có lưới để kiểm tra. Đọc trạng thái INFEASIBLE và phần giải thích để xác định kết quả lượt chạy. Với lỗi I/O hoặc lỗi phân tích tệp ngoài InputError, CLI hiện chưa ánh xạ mọi ngoại lệ thành một mã ứng dụng riêng.

### 7.3. Hợp đồng Excel đầu vào

| Thành phần | Định dạng xử lý |
| --- | --- |
| Tệp chính | XLSX tối đa 5 MiB. Đọc worksheet đầu tiên. Giao diện web chỉ nhận tệp .xlsx theo bộ lọc tương ứng. |
| Tiêu đề và ngày | Tìm TT ở cột A trong 29 dòng đầu. Ngày nằm ngay dưới tiêu đề, đọc từ cột E đến cột trống đầu tiên. Nhận ô ngày, số ngày Excel hoặc công thức DATE. Công thức ngày kế tiếp chưa có cache có thể suy từ ngày trước. |
| Dòng nhân sự | Cột B là khối, C là mã người, D là chức danh, từ E là mã ca từng ngày. Dừng ở dòng tổng hợp nhận dạng qua cột A. Mã người phải duy nhất và ngày phải liền nhau. |
| Lịch sử | Worksheet Thang_truoc tùy chọn chứa ngày và mã ca kỳ trước, dùng cho kiểm tra ca đêm qua ranh giới. |
| Màu có ý nghĩa | Cột tím hồng được nhận dạng là ngày lễ. Ô N màu xanh được nhận dạng CN gọi vào làm N rồi lọc khi chuẩn hóa. Màu ghi chú được xử lý tách khỏi mã ca. |

### 7.4. Hợp đồng tệp đầu ra

| Tệp | Cấu trúc |
| --- | --- |
| XLSX lịch | Sao chép workbook nền, cập nhật ô thay đổi, giữ các công thức hiện có. Ghi lại Thang_truoc khi có lịch sử, tạo Kiem_tra và Thong_ke. Luồng xuất qua export_period ở Web có thể thêm Ghi_no khi có dữ liệu sổ giờ. |
| CSV | UTF-8 có BOM, mỗi dòng là một người và một ngày. Các cột là don_vi, ky, ma_nv, chuc_danh, khoi, loai_nhan_su, ngay, thu, ma_ca, gio, nghi, ngay_le và ghi_chu. Trang Nhập / xuất Excel có nút tải CSV. Chưa có định dạng nhập SAP đã xác nhận. |
| ICS | Sự kiện ca D, N, AD từ hôm nay trở đi của các kỳ đã chốt. Giờ kết thúc ca N thuộc ngày kế tiếp. Tệp hiện dùng giờ địa phương dạng không gắn múi giờ. |
| XLSX phiếu đổi hoặc nhường ca | Tên người đề nghị, người nhận, ngày, lý do, trạng thái, người duyệt, thời điểm và ô ký. |
| DB sao lưu | Bản sao cơ sở dữ liệu SQLite, gồm dữ liệu nghiệp vụ, thông tin tài khoản thử, file nền và phiên lưu trong cơ sở dữ liệu nếu có. Chức năng thuộc tầng quản trị nghiệp vụ. |

## 8. Kiểm soát truy cập, xử lý lỗi và phục hồi

### 8.1. Kiểm soát truy cập

Web dùng st.session_state kết hợp phiên SQLite với hạn 8 giờ. Khi đăng nhập, máy chủ tạo token ngẫu nhiên, lưu băm SHA-256 của token và đưa token vào cookie sc04_session để khôi phục khi tải lại trang. Cookie có SameSite=Strict, cùng hạn với phiên và được đặt bằng JavaScript, nên chưa có HttpOnly. Mỗi lần kiểm phiên, ứng dụng kiểm tra thời hạn, sự tồn tại của phiên máy chủ và trạng thái active, locked của tài khoản.

Xác thực mật khẩu dùng PBKDF2-HMAC-SHA256 với salt 16 byte, 200.000 vòng và so sánh digest. Sai 5 lần dẫn tới khóa trong 15 phút hoặc đến khi quản trị mở. Đổi mật khẩu giữ phiên hiện tại và thu hồi các phiên khác. Quản trị đặt lại mật khẩu hoặc tắt tài khoản làm mất hiệu lực các phiên liên quan. Khi phiên hết hạn trong lần làm việc trên web, giao diện giữ phần sửa nháp trong trạng thái đang dùng để chính tài khoản đó đăng nhập lại. Các nhóm thao tác ghi sử dụng kiểm quyền theo vai trò của đơn vị, quyền quản trị hoặc đối chiếu mã người thực hiện. SSO bệnh viện nằm ngoài bản hiện tại.

### 8.2. Trạng thái lỗi

| Lỗi hoặc tình huống | Cách xử lý của mã hiện tại |
| --- | --- |
| InputError | Trả danh sách nguyên nhân đọc/chuẩn hóa, có dòng hoặc cột Excel nếu xác định được. Trang tải tệp chuyển thành thông báo nhập sai mẫu. |
| Denied | Chặn thao tác thiếu quyền nghiệp vụ. |
| UserError | Báo điều kiện thao tác, ví dụ kỳ trùng, sai trạng thái, ngày đã qua hoặc dữ liệu thiếu. |
| Conflict | Cảnh báo phiên bản thay đổi nếu caller có chuyển bản đang xem vào hàm nghiệp vụ. |
| NeedConfirm | Hiển thị lỗi bắt buộc khi chốt hoặc lỗi mới khi điều chỉnh để người có quyền xác nhận. |
| Lỗi trong giao dịch | Rollback các cập nhật thuộc giao dịch, sau đó báo lỗi cho lớp gọi. |

### 8.3. Sao lưu, khôi phục và truy vết

Trang Sao lưu dữ liệu cho quản trị tải bản sao, khôi phục tệp .db, đặt lại demo và tải các bản tự sao lưu trước đó. SQLite backup API dùng để chụp cơ sở dữ liệu. Tệp phục hồi được kiểm tra đầu SQLite, PRAGMA integrity_check, nhóm bảng tối thiểu và sự tồn tại của tài khoản quản trị hoạt động. Trước khi phục hồi hoặc đặt lại demo, ứng dụng tạo bản sao tự động và giữ tối đa 10 bản mới nhất. Phục hồi thay toàn bộ dữ liệu, chạy chuẩn bị lược đồ khi cần và xóa các phiên đang lưu. Giao diện yêu cầu xác nhận trước khi thay dữ liệu và đưa quản trị trở lại màn đăng nhập sau thành công.

Nhật ký edit_log lưu vết theo kỳ với thời điểm, tên hiển thị, mã người, ngày, mã trước và sau, lý do. Thông tin quyết định có trường riêng trong yêu cầu nghỉ hoặc đổi ca. Lịch sử này hỗ trợ xem thay đổi trong nghiệp vụ lịch. Nó không phải một cơ chế hoàn nguyên toàn bộ dữ liệu bằng cách phát lại nhật ký.

## 9. Cấu hình và vận hành tham chiếu

| Thành phần | Giá trị theo mã nguồn |
| --- | --- |
| Môi trường | Repo hướng dẫn tạo .venv và cài requirements.txt. Dockerfile dùng Python 3.14 slim, chạy tiến trình bằng người dùng không phải root. |
| Thư viện đóng gói | OR-Tools 9.15.6755, openpyxl 3.1.5, Streamlit 1.67.0, pandas 3.1.1, pytest 9.2.0 trong requirements.txt. |
| Chạy trên máy | app/run.bat hoặc app/run.sh khởi động ở 127.0.0.1, cổng mặc định 8501, có thể đổi qua PORT. |
| Chạy Docker | Compose ánh xạ cổng của máy chủ về 127.0.0.1 và lưu dữ liệu tại volume sc04-data. Tệp Compose LAN là tùy chọn thử nghiệm cho các máy trong mạng nội bộ. |
| SQLite | Mặc định data/local/sc04.db hoặc đường dẫn SC04_DB. Thư mục tự sao lưu nằm cạnh DB trong backups/. |
| Đồng hồ nghiệp vụ và demo | SC04_TODAY có thể cố định ngày nghiệp vụ cho kịch bản. Ngày giờ xác thực vẫn dựa trên thời gian của tiến trình. CSDL trống được tạo dữ liệu giả lập khi chạy web lần đầu. |
| Tùy chọn đăng nhập demo | SC04_HIDE_DEMO_LOGIN=1 ẩn danh sách tài khoản và nút đăng nhập nhanh. Tùy chọn chỉ thay đổi giao diện đăng nhập. |
| Dữ liệu và sức khỏe | Giới hạn tải lên 5 MiB, bật bảo vệ XSRF, tắt thống kê sử dụng Streamlit. Docker kiểm trạng thái cổng dịch vụ qua /_stcore/health. |
| Ngân sách CP-SAT | Ruleset Khoa Sản mặc định 20 giây, 8 worker, seed 1. Web cho chọn 5–60 giây, mặc định 20. Cùng ngân sách thời gian không bảo đảm tái tạo cùng một nghiệm khi chạy song song. |

## 10. Liên kết yêu cầu với thiết kế

| Yêu cầu | Điểm thiết kế và căn cứ kiểm tra |
| --- | --- |
| FR-01, FR-02, FR-03 | Mục 5.1 và 8.1. streamlit_app.py, pages_admin.py, pages_account.py, session_cookie.py và phần tài khoản trong domain.py. |
| FR-04 | Mục 8.3. pages_admin.py, backup_db, restore_db và reset_demo trong domain.py, lưu trữ trong store.py. |
| FR-05, FR-06 | Mục 4.1, 4.2, 4.6, 5.2 và 7.3. service.py, domain.py, pages_xep.py và lưới. |
| FR-07, FR-08 | Mục 3.1–3.3. data_builder.py, optimizer.py, constraints.py, objective.py, explain.py và validator.py. |
| FR-09, FR-10 | Mục 4.1–4.3. Trình xử lý giao diện và các hàm lock, unlock, apply_after_lock, fill_vacancy và record_call_in. |
| FR-11 | Mục 5.1 và 7.4. pages_xem.py, locked_periods, notices, mark_seen và ics. |
| FR-12, FR-13, FR-14 | Mục 4.4. pages_xem.py, pages_xep.py, các hàm đề nghị, xét duyệt và swap_slip trong domain.py. |
| FR-15, FR-16 | Mục 4.5, 4.6 và 6.4. Điều kiện xếp lịch, dữ liệu ngày lễ/sự kiện, overtime, số dư đầu, điều chỉnh tay và mức phép. |
| FR-17, FR-18 | Mục 7.2–7.4. writer.py, service.py, pages_xep.py và cli/xep_lich.py. |
| NFR-01, NFR-02 | Mục 8.1 và 9. Cấu hình cục bộ, script chạy, Docker và quản lý tài khoản. |
| NFR-03, NFR-06 | Mục 4.2, 6.4 và 8.3. Giao dịch, phiên bản, sao lưu và lịch sử sửa. |
| NFR-04, NFR-05, NFR-07 | Mục 3, 7 và 9. Hợp đồng XLSX, trạng thái và giới hạn bộ giải, kiểm tra độc lập. |

## 11. Tham khảo và phạm vi kiểm chứng

| Nguồn SC-04 | Nội dung đối chiếu |
| --- | --- |
| README.md, docs/02_clinical_constraints.md, docs/06_huong_dan_chay_demo.md | Bối cảnh, quy tắc nghiệp vụ, thao tác demo và tình trạng xác nhận. |
| app/, roster_core/, io_excel/, cli/ | Điểm vào hiện tại, các mô-đun, quy trình, dữ liệu lưu và các giao diện được gọi thực tế. |
| rulesets/, synthetic/, data/synthetic/ | Bộ quy tắc hiện có và dữ liệu thử. |
| tests/test_roster.py, tests/test_service.py, tests/test_domain.py, tests/test_app.py | Nguồn kiểm chứng bộ giải, nhập xuất, tầng nghiệp vụ và một số luồng giao diện của nguyên mẫu. |
| requirements.txt, Dockerfile, docker-compose.yml, docker-compose.lan.yml, .streamlit/config.toml | Môi trường chạy và cấu hình triển khai. |

Việc mô tả chức năng trong SDD căn cứ vào mã nguồn, cấu hình và các đường gọi hiện có. Kết quả kiểm thử tự động, bằng chứng thao tác trên giao diện và xác nhận của đơn vị nghiệp vụ là các căn cứ kiểm chứng riêng.
