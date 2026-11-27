# ĐẶC TẢ YÊU CẦU PHẦN MỀM (SRS)

## 1. Mục đích, phạm vi và căn cứ

### 1.1. Mục đích

SC-04 hỗ trợ lập, rà soát và chia sẻ lịch trực theo từng khoa và chức danh. Người xếp lịch đưa dữ liệu vào từ tệp Excel đúng mẫu, chỉnh sửa bảng, chạy bộ xếp lịch CP-SAT và xem kết quả của bộ kiểm tra độc lập trước khi quyết định chốt. Nhân viên được phân quyền xem lịch đã chốt và gửi yêu cầu liên quan đến ca trực theo quy trình của ứng dụng.

### 1.2. Phạm vi phiên bản hiện tại

| Phạm vi | Nội dung |
| --- | --- |
| Bản mẫu thử | Bảng lịch và phân quyền trên Streamlit, dữ liệu SQLite cục bộ, bộ tối ưu theo quy tắc và kiểm tra độc lập, công cụ dòng lệnh cho Excel. |
| Đơn vị lịch | Một khoa có thể có lịch riêng theo chức danh Điều dưỡng, Bác sĩ hoặc Dược sĩ. Bộ quy tắc Điều dưỡng Khoa Sản đã được khảo sát và còn hạng mục chờ xác nhận. Các bộ gắn nhãn giả lập hoặc mẫu phục vụ thử nghiệm. |
| Dữ liệu | Tài khoản, tệp lịch và tình huống minh họa sử dụng dữ liệu giả lập. Quy tắc ca, giờ công và chỉ tiêu ca lấy từ cấu hình đang áp dụng. |
| Tích hợp dự kiến | SSO bệnh viện và định dạng trao đổi SAP nằm ngoài phạm vi triển khai hiện tại. Bản mẫu chưa có cổng gửi thông báo ngoài ứng dụng. |

### 1.3. Căn cứ và nguyên tắc đối chiếu

Nội dung phản ánh bản chụp cây mã nguồn SC-04 tại thời điểm lập tài liệu, nền commit `334ba9c` và các thay đổi đang có. Nhãn “Web” xác định chức năng có điểm vào trên Streamlit. “CLI” xác định chức năng có điểm vào dòng lệnh.

Thứ tự dùng căn cứ khi mô tả hành vi thực thi là điểm vào trong mã, bộ quy tắc hiện hành, kiểm thử hiện có và hồ sơ nghiệp vụ. Tài liệu nghiệp vụ có thể ghi yêu cầu khảo sát chưa triển khai hoặc các tham số còn chờ xác nhận. Các tiêu chí chấp nhận dưới đây xác định kỳ vọng kiểm tra khi bàn giao, kết quả thực chạy cần có bằng chứng riêng.

### 1.4. Đối tượng đọc và hướng dẫn sử dụng

- Người phụ trách nghiệp vụ đối chiếu phạm vi, luồng và các tham số đang dùng ở Mục 1, 4 và 5.
- Nhóm phát triển dùng mã FR và NFR để liên kết yêu cầu với các thành phần ở SDD.
- Nhóm kiểm thử dùng mã AC, điều kiện đầu vào và thông báo ở Mục 7, 8 để lập tình huống kiểm tra.

### 1.5. Mô hình yêu cầu mức tổng thể

| Giai đoạn | Thao tác chính | Kết quả |
| --- | --- | --- |
| Chuẩn bị | Đăng nhập, xác định đơn vị lịch, chọn kỳ; nhập tệp, tạo kỳ tiếp theo hoặc sinh kỳ giả lập. | Kỳ ở trạng thái Nháp và có bộ quy tắc áp dụng. |
| Lập và rà soát | Cập nhật bảng, tiếp nhận nghỉ và nguyện vọng, chạy CP-SAT, kiểm tra lỗi và lưu nháp. | Lịch đề xuất, lỗi/cảnh báo, thống kê và bản đã lưu. |
| Chốt và sử dụng | Người xếp lịch chốt, nhân viên xem lịch đã chốt và gửi yêu cầu đổi hoặc nghỉ khi cần. | Lịch hiển thị trong đúng đơn vị và các yêu cầu được theo dõi theo trạng thái. |
| Duy trì | Người xếp lịch xét yêu cầu, xem trước điều chỉnh, phân công ca trống và xuất lịch. | Bảng lịch cập nhật, nhật ký thay đổi và thông báo liên quan. |

## 2. Thuật ngữ và tác nhân

### 2.1. Thuật ngữ

| Thuật ngữ | Giải thích |
| --- | --- |
| Đơn vị lịch | Phạm vi dữ liệu và quyền ứng với một khoa và một chức danh. |
| Kỳ lịch | Khoảng ngày liên tục, gồm các ngày đầu và cuối. Kỳ theo tháng mặc định từ ngày 26 đến ngày 25 tháng tiếp theo, gọi tên theo tháng kết thúc. |
| Tua, Lead, cọc | Tua là nhóm làm ca D hoặc N. Lead là người đủ điều kiện đứng đầu. Cọc là vị trí theo thứ tự dòng của người trong tua, được xét khi bộ quy tắc bật thay người theo cọc. |
| D, N, AD, CN | Ca ngày, ca đêm, ca hành chính và trực chờ. CN nằm trong bảng mã ca. Chủ nhật trong văn bản luôn viết đầy đủ. |
| P, NB và mã nghỉ | P là phép năm, NB là nghỉ bù. Bộ mã nghỉ của giao diện gồm P, NB, M, L, B, KH, TL, O. |
| Ô ghim, ô chặn | Ô ghim có nội dung phải giữ ở lần xếp lại. Ô chặn được người dùng chủ động xóa và phải để trống ở lần xếp lại. |
| Bộ quy tắc | Cấu hình JSON về mã ca, nhóm nhân sự, nhu cầu ca, quy tắc bắt buộc, trọng số và thông số bộ giải, có thể kết hợp điều kiện bổ sung của đơn vị. |
| Kiểm tra độc lập | Soát lịch bằng `roster_core/validator.py` dựa trên dữ liệu lịch và quy tắc, tách khỏi mô hình CP-SAT. |
| Giờ thừa | Số giờ thừa, thiếu và số dư theo công thức đang cài đặt trong bản thử. Cách tính và hạn nghỉ bù của sổ giờ là giả định chưa được xác nhận. |

### 2.2. Tác nhân và quyền

- Quản trị hệ thống có quyền quản lý tài khoản, đơn vị lịch, bộ quy tắc gốc và gán quyền theo đơn vị. Giao diện quản trị mở bộ trang riêng.
- Người xếp lịch mang vai trò `XEP_LICH` trong đơn vị được gán. Người này tạo, sửa, chốt lịch, xử lý yêu cầu và điều chỉnh điều kiện xếp lịch tại đơn vị.
- Nhân viên mang vai trò `XEM`. Phân vai có thể gắn mã lịch của nhân viên. Các thao tác cá nhân kiểm tra mã được gán, còn màn hình lịch cả khoa hiển thị lịch đã chốt trong đơn vị.
- Người chạy dòng lệnh cung cấp tệp và tham số cho CLI. Phạm vi của CLI là tác vụ trên tệp, quyền thao tác tệp thuộc môi trường thực thi.

### 2.3. Ma trận quyền theo chức năng

| Chức năng | Quản trị | XEP_LICH | XEM | CLI |
| --- | --- | --- | --- | --- |
| Chọn đơn vị theo phân công | Trang riêng | Theo phân vai | Theo phân vai | — |
| Tạo đơn vị, đổi bộ quy tắc gốc, quản lý tài khoản và phân vai | Có | — | — | — |
| Lập kỳ, sửa nháp, xếp lịch, chốt và mở lại | — | Cùng đơn vị | — | Xếp trên tệp |
| Kiểm tra và xử lý lỗi lịch | — | Cùng đơn vị | — | Theo tệp |
| Duyệt nghỉ, đổi ca và điều chỉnh ca | — | Cùng đơn vị | — | — |
| Xem lịch cá nhân, gửi yêu cầu hoặc trả lời đổi ca | — | — | Theo mã được gán | — |
| Xem lịch cả khoa đã chốt | — | Xem lịch của đơn vị | Chỉ đọc cùng đơn vị | — |
| Tải lịch XLSX, CSV | — | Kỳ của đơn vị | — | Sinh XLSX |
| Tải lịch cá nhân ICS hoặc phiếu đổi trực | — | Phiếu đổi trực | Theo dữ liệu được phép | — |
| Sao lưu, khôi phục, đặt lại | Có | — | — | — |

Vai trò được xác định theo từng đơn vị. Gán quyền xếp lịch ở một nơi và quyền xem ở nơi khác tạo hai phạm vi thao tác riêng. Mô-đun nghiệp vụ kiểm tra quyền tại các thao tác ghi, ngoài việc giao diện chỉ đăng ký các trang phù hợp. Căn cứ `app/domain.py` (`_need`, `_need_staff`, `_need_admin`) và `app/streamlit_app.py` (`main`).

## 3. Đặc tả yêu cầu

### 3.1. Yêu cầu chức năng

| Mã | Yêu cầu | Phạm vi và căn cứ |
| --- | --- | --- |
| FR-01 | Cho phép đăng nhập, đăng xuất, tự đổi mật khẩu và kết thúc các phiên khác. Kiểm tra trạng thái tài khoản, hạn phiên và khóa tạm khi sai liên tiếp. | Web. Mã phiên có hạn 8 giờ, tra từ SQLite để khôi phục khi tải lại. `app/streamlit_app.py`, `app/pages_account.py`, `app/session_cookie.py`. |
| FR-02 | Hiển thị danh sách khoa và chức danh được gán, đưa vào thẳng đơn vị nếu chỉ có một lựa chọn, cho phép đổi đơn vị và nhớ phạm vi được chọn khi tải lại. | Web. `page_choose`, `main`, `assignments`. |
| FR-03 | Quản trị tạo đơn vị lịch, chọn hoặc đổi bộ quy tắc gốc, tạo/bật/tắt tài khoản, mở khóa, đặt lại mật khẩu cho tài khoản thường và gán/gỡ vai trò. | Web. `app/pages_admin.py`; mật khẩu mới hiển thị một lần trong hộp sau thao tác. |
| FR-04 | Quản trị tải bản sao, chọn tệp khôi phục hoặc đặt lại dữ liệu demo. Kiểm tra tệp, xác nhận và tạo bản sao trước khi thay dữ liệu. | Web. `page_data`, `backup_db`, `auto_backups`, `restore_db`, `reset_demo`. |
| FR-05 | Tạo kỳ Nháp từ tệp Excel, kỳ tiếp nối hoặc khoảng ngày giả lập. Kiểm tra mẫu và ngăn các kỳ trùng ngày trong cùng đơn vị. | Web. `page_periods`, `page_excel`, `_insert_period`. Khoảng ngày tự chọn tối đa 62 ngày. |
| FR-06 | Sửa lưới bằng mã ca, xóa ô, giữ thao tác chưa lưu trong phiên, bỏ thay đổi hoặc lưu nháp. Thêm, bỏ, đổi vị trí hoặc sửa chức danh tại kỳ Nháp. Nhập hoặc xóa năm vào làm trong hồ sơ đơn vị. Chức danh do người dùng nhập được chuẩn hóa khoảng trắng, dài tối đa 30 ký tự và bị từ chối nếu bắt đầu bằng ký tự Excel có thể diễn giải là công thức. | Web. `page_edit`, `page_staff`, `app/grid/`, `save_draft`, `set_start_year`, `add_staff`, `remove_staff`, `move_staff`, `set_staff_title`, `_clean_title`. |
| FR-07 | Kiểm tra lịch đang xem hoặc lịch vừa giải, hiển thị lỗi và cảnh báo theo quy tắc, người và ngày khi xác định được. | Web và CLI. `app/service.py`, `roster_core/validator.py`, `app/views.py`. |
| FR-08 | Xếp tự động các ô được phép, giữ các ô ghim/chặn và lịch cố định, cân nhắc nguyện vọng đã gửi. Trả trạng thái và thông tin chẩn đoán khi có. | Web và CLI. Trang xếp lịch truyền nguyện vọng và mục tiêu giờ riêng khi bật; CLI lấy dữ liệu từ tệp nhập và tham số. `solve_doc`, `solve`, `precheck`, `diagnose`. |
| FR-09 | Chốt lịch đã lưu, yêu cầu xác nhận khi còn lỗi và ghi người/thời điểm chốt. Mở lại chốt phải có lý do. | Web. Các thao tác lưu nháp, chốt và xác nhận điều chỉnh chính truyền `base_version` để phát hiện bản thay đổi. `lock`, `unlock`, `_check_version`. |
| FR-10 | Điều chỉnh kỳ đã chốt qua xem trước, gợi ý người thay hoặc điền ca trống. Áp dụng từ hôm nay trở đi, xác nhận nếu phát sinh lỗi mới, ghi nhật ký và gửi thông báo trong ứng dụng. | Web. Có bổ sung người ngày sự kiện và ghi/hủy CN được gọi vào làm N. `page_adjust`, `apply_after_lock`, `fill_vacancy`, `record_call_in`. |
| FR-11 | Xem lịch cá nhân và cả khoa đã chốt, nhận dấu hiệu thay đổi và thông báo cá nhân, tải lịch cá nhân ICS. | Web. `page_my_schedule`, `page_team`, `ics`. |
| FR-12 | Nhân viên gửi/rút yêu cầu nghỉ. Người xếp lịch xem cảnh báo, duyệt hoặc từ chối. Khi duyệt, ghi mã vào lịch đã có và tạo ca trống D/N phù hợp nếu kỳ đã chốt. | Web. `page_requests`, `page_leaves`, `submit_leave`, `decide_leave`. Nếu kỳ chưa có, quyết định được lưu và ứng dụng nhắc nhập ngày nghỉ khi tạo kỳ. |
| FR-13 | Nhân viên gửi, thay thế hoặc rút nguyện vọng ca của kỳ Nháp. Người xếp lịch xem mức đáp ứng và chạy bộ giải có cân nhắc nguyện vọng. | Web. `submit_pref`, `withdraw_pref`, `pref_map`, `render_prefs`. |
| FR-14 | Nhân viên đề nghị đổi hoặc nhờ nhận ca D/N. Đồng nghiệp trả lời trước, người xếp lịch xét sau. Khi duyệt, ghi lịch và cho tải phiếu đổi trực. | Web. `submit_swap`, `answer_swap`, `decide_swap`, `swap_slip`. |
| FR-15 | Chỉnh tham số xếp lịch của đơn vị, khôi phục về bộ gốc và cập nhật danh mục ngày lễ, sự kiện. Bộ giải và kiểm tra dùng nhu cầu ca theo ngày và áp dụng ngưỡng giờ tối thiểu bắt buộc khi bật. Phép năm và nghỉ bù dùng cấu hình của từng đơn vị. | Web. `page_rules`, `_rules_holidays`, `_rules_events`, `dept_rules`, `Problem.need`, `hard_rules.min_hours_hard`, `leave_policy`, `ot_ledger`. |
| FR-16 | Tính số dư giờ theo kỳ, số giờ NB, số dư nhập đầu, điều chỉnh và lượng giờ quá hạn. Người xếp lịch có thể xem kỳ Nháp dưới dạng dự kiến. Nhân viên xem giờ, phép năm và số lần CN bị gọi trong phạm vi cá nhân. | Web. `page_overtime`, `_ot_forms`, `page_my_hours`, `LedgerRow`. Nút xếp truyền mục tiêu giờ theo số dư khi bật ưu tiên nghỉ bù. |
| FR-17 | Tải Excel của lịch đang xem, kèm kết quả kiểm tra và thống kê. Người xếp lịch tải Excel có sổ `Ghi_no` và CSV mỗi người mỗi ngày. | Web và CLI; CSV và sổ giờ là đầu ra của Web. `export_doc`, `export_period`, `export_period_csv`, `write_roster`. |
| FR-18 | Xếp hoặc kiểm tra tệp lịch bằng lệnh `python -m cli.xep_lich`, nhận đường dẫn, tùy chọn cấu hình, giới hạn giải, chế độ kiểm tra và nơi ghi kết quả. | CLI. `cli/xep_lich.py`. |

### 3.2. Yêu cầu phi chức năng

| Mã | Yêu cầu | Phạm vi hiện tại |
| --- | --- | --- |
| NFR-01 | Vận hành cục bộ sau khi cài thư viện, dùng trình duyệt với Streamlit hoặc chạy CLI. | Cấu hình mặc định lắng nghe cục bộ và tắt thống kê sử dụng. Docker có cấu hình mở LAN cho buổi thử dữ liệu giả lập. |
| NFR-02 | Phân quyền tại điểm vào theo đơn vị, kiểm tra quyền khi ghi và lưu mật khẩu ở dạng băm có muối. | PBKDF2-HMAC-SHA256, 200.000 vòng. Sau 5 lần sai, khóa 15 phút hoặc quản trị mở sớm. Web kiểm tra tài khoản và phiên. Trình duyệt giữ cookie `SameSite=Strict` do JavaScript quản lý; SQLite chỉ giữ mã băm phiên. |
| NFR-03 | Ghi các thay đổi liên quan trong một giao dịch ở các luồng dùng `store.transaction()` và lưu nhật ký thay đổi lịch. | SQLite hoàn tác khi giao dịch lỗi. Các điểm vào lưu, chốt và điều chỉnh chính truyền phiên bản đã đọc. Trang sửa lịch cố gắng giữ phần chỉnh sửa chưa lưu khi nạp bản mới. |
| NFR-04 | Đọc mẫu XLSX trong giới hạn dung lượng, giữ bố cục nền, công thức ngoài ô lịch được thay đổi và xử lý màu theo mã ca khi xuất. | Đầu vào Web và bộ đọc giới hạn 5 MB. Tệp XLSX phải có mã và cấu trúc đúng mẫu. |
| NFR-05 | Báo trạng thái tìm nghiệm có phân biệt nghiệm khả thi, tối ưu, vô nghiệm, chưa kết luận và mô hình không hợp lệ. Cho cấu hình thời gian giải. | Web cho chọn 5–60 giây, mặc định 20 giây. Thời gian thao tác còn phụ thuộc đọc/kiểm tra/chẩn đoán và kích thước lịch. |
| NFR-06 | Bảo toàn dữ liệu đã lưu theo cơ chế SQLite và hỗ trợ tạo bản sao trước thao tác thay thế dữ liệu trong mô-đun. | Tệp mặc định `data/local/sc04.db`, có thể đặt `SC04_DB`; bản sao tự tạo trước khôi phục/đặt lại, giữ tối đa 10 bản tự sao lưu. |
| NFR-07 | Cho phép kiểm tra lịch độc lập với bộ giải và đọc được nguyên nhân ở mức quy tắc/ngày/người phù hợp. | Mã V dùng mức lỗi và mã W dùng mức cảnh báo; số quy tắc bắt buộc hiển thị cần đối chiếu bộ quy tắc đang dùng. |

### 3.3. Điều kiện kiểm chứng yêu cầu chất lượng

| Nội dung | Điều kiện và cách kiểm tra |
| --- | --- |
| Triển khai cục bộ | Chạy trên Python 3.11 trở lên với thư viện trong `requirements.txt`. Với chế độ mặc định, kiểm tra ứng dụng dùng địa chỉ vòng lặp và dữ liệu ở tệp SQLite của môi trường thử. |
| Quyền và phiên | Thử tài khoản chỉ xem sửa lịch, tài khoản chưa gán đơn vị và đăng nhập sai liên tiếp. Thử đăng xuất và hết hạn phiên. Kiểm tra nhánh chức danh ở khoa có nhiều lịch. |
| Nhất quán | Dùng dữ liệu thử, cố tạo hai kỳ trùng ngày. Thử thay đổi sau chốt tạo lỗi mới, kiểm tra trạng thái và lịch trước/sau. Truyền phiên bản cũ trực tiếp vào hàm nghiệp vụ để kiểm tra nhánh xung đột. |
| Excel | Kiểm chứng tệp vào sai mã ca, trùng mã nhân sự, ngày không liên tục hoặc thiếu cột. Tải lại tệp xuất và đối chiếu giá trị, màu ngày lễ, công thức mẫu và các bảng bổ sung. |
| Kết quả giải | Ghi trạng thái, thời gian cấu hình và thời gian thực tế trên dữ liệu giả lập. Xác minh lịch khả thi bằng bộ kiểm tra độc lập. Tách trường hợp đầu vào vô nghiệm và trường hợp hết thời gian chưa tìm được lịch. |
| Sao lưu | Dùng trang quản trị với bản sao SQLite thử. Kiểm tra tệp sai bị từ chối, bản sao trước khi thay dữ liệu, dữ liệu sau khôi phục và phiên cũ bị kết thúc. |

### 3.4. Danh mục đầu vào và đầu ra

| Mã | Đầu vào | Đầu ra |
| --- | --- | --- |
| IO-01 | Tên đăng nhập, mật khẩu, phân quyền và mã nhân viên. | Trạng thái đăng nhập, phạm vi đơn vị, trang theo vai trò. |
| IO-02 | Tệp XLSX đúng mẫu hoặc khoảng ngày và nguồn tạo kỳ. | Kỳ Nháp, bảng lịch, định dạng nền và lịch sử kỳ trước nếu có. |
| IO-03 | Bộ quy tắc JSON, điều kiện theo đơn vị, ngày lễ và sự kiện. | Các ràng buộc và thông số áp dụng cho kiểm tra, giải và thống kê. |
| IO-04 | Lịch đang sửa, giá trị ghim/chặn, thời gian giải và nguyện vọng nếu có. | Lịch đề xuất hoặc trạng thái không tạo lịch, lỗi/cảnh báo và thống kê. |
| IO-05 | Yêu cầu nghỉ, nguyện vọng hoặc đề nghị đổi/nhờ trực. | Trạng thái yêu cầu, lịch thay đổi khi phù hợp, danh sách ca trống, thông báo hoặc phiếu đổi trực. |
| IO-06 | Kỳ đã lưu, lịch hiện trên màn hình hoặc lịch cá nhân. | XLSX, XLSX có sổ giờ, CSV, ICS và phiếu XLSX theo quyền và trạng thái. |
| IO-07 | Tệp sao lưu SQLite và tài khoản quản trị. | Kết quả kiểm tra dữ liệu, bản sao và cơ sở dữ liệu phục hồi trong luồng quản trị. |

## 4. Đặc tả các luồng sử dụng

### Bảng ngữ cảnh use case

| Mã | Luồng | Tác nhân chính | Yêu cầu |
| --- | --- | --- | --- |
| UC-01 | Đăng nhập và chọn phạm vi | Người dùng Web | FR-01, FR-02 |
| UC-02 | Quản trị hệ thống | Quản trị | FR-03, FR-04 |
| UC-03 | Tạo kỳ lịch | Người xếp lịch | FR-05 |
| UC-04 | Xếp, sửa và kiểm tra lịch | Người xếp lịch | FR-06, FR-07, FR-08 |
| UC-05 | Chốt hoặc mở lại kỳ | Người xếp lịch | FR-09 |
| UC-06 | Điều chỉnh sau chốt | Người xếp lịch | FR-10 |
| UC-07 | Gửi và duyệt nghỉ | Nhân viên, người xếp lịch | FR-12 |
| UC-08 | Gửi nguyện vọng | Nhân viên, người xếp lịch | FR-13 |
| UC-09 | Đổi ca hoặc nhờ trực | Hai nhân viên, người xếp lịch | FR-14 |
| UC-10 | Xem và tải lịch | Nhân viên, người xếp lịch | FR-11, FR-17 |
| UC-11 | Điều kiện xếp lịch và giờ thừa | Người xếp lịch, nhân viên | FR-15, FR-16 |
| UC-12 | Xếp và kiểm tra bằng CLI | Người chạy CLI | FR-07, FR-08, FR-17, FR-18 |

### UC-01. Đăng nhập và chọn phạm vi

Điều kiện đầu vào là ứng dụng đã khởi tạo dữ liệu và có tài khoản. Người dùng nhập thông tin đăng nhập. Sau khi xác thực, hệ thống đưa quản trị đến khu vực quản trị, đưa tài khoản có một phân vai đến đơn vị tương ứng hoặc hiển thị lựa chọn khoa và chức danh khi có nhiều phân vai.

Sai thông tin, tài khoản tắt hoặc bị khóa sẽ có thông báo. Tài khoản hợp lệ chưa được gán đơn vị ở màn hình chọn và được hướng dẫn liên hệ quản trị. Tải lại trình duyệt khôi phục phiên từ cookie còn hiệu lực và thử vào lại đơn vị đã chọn. Tại trang Tài khoản của tôi, người dùng có thể đổi mật khẩu hoặc kết thúc phiên khác. Đăng xuất, hết hạn hoặc thu hồi phiên đưa người dùng về màn hình đăng nhập.

### UC-02. Quản trị hệ thống

Quản trị xem tổng quan, tạo đơn vị theo chức danh, chọn bộ quy tắc, tạo tài khoản và gán vai trò cùng mã nhân sự khi cần. Khi đổi hoặc gỡ phân vai đã có, giao diện yêu cầu xác nhận. Tài khoản được cấp mật khẩu từ hộp hiển thị sau khi tạo hoặc đặt lại.

Ở trang Sao lưu dữ liệu, quản trị có thể tải bản sao SQLite hoặc xem và tải các bản sao tự tạo. Khôi phục yêu cầu chọn tệp và xác nhận thay thế dữ liệu. Đặt lại yêu cầu nhập từ xác nhận. Hệ thống kiểm tra tệp trước khi khôi phục và sao lưu trước khi thay dữ liệu. Sau khôi phục hoặc đặt lại, ứng dụng yêu cầu đăng nhập lại.

### UC-03. Tạo kỳ lịch

Người xếp lịch chọn tạo kỳ tiếp theo, nhập tệp hoặc tạo từ nhân sự giả lập. Khi có kỳ trước, tạo kỳ tiếp mang theo danh sách nhân sự, lịch cố định theo mẫu tuần khi xác định được và phần cuối lịch để kiểm tra qua ranh giới kỳ. Nếu nhập tệp, hệ thống đọc mẫu rồi chuẩn hóa ngày và mã.

Kỳ hợp lệ, không trùng khoảng ngày với kỳ khác cùng đơn vị, được lưu dưới dạng Nháp. Mẫu sai hoặc kỳ trùng ngày được báo để người dùng chọn lại.

### UC-04. Xếp, sửa và kiểm tra lịch

Người xếp lịch mở kỳ Nháp và chỉnh ô hoặc chạy bộ giải. Tại trang Nhân sự, có thể điều chỉnh danh sách của kỳ Nháp; thứ tự dòng xác định tua và cọc. Nếu có dữ liệu năm vào làm, ứng dụng dùng khi tính phép thâm niên. Bộ giải nhận ô ghim, ô đã để trống chủ động, dữ liệu lịch trước, nguyện vọng và mục tiêu giờ theo số dư khi được cấu hình. Nếu có nghiệm, giao diện cập nhật bảng đề xuất; người dùng xem lỗi/cảnh báo rồi bấm lưu nháp. Nếu vô nghiệm, hệ thống giữ lưới hiện tại và hiển thị các nguyên nhân tìm được.

Bộ kiểm tra quét lịch đang hiển thị. Kiểm tra lịch đã có đánh giá các quy tắc nội tại; kiểm tra đối chiếu đầu vào của lần xếp còn xét V4/V5. Lịch ghi xuống kho khi người dùng lưu nháp. Nút xếp có thể ghi thời gian giải vào thông tin kỳ trước khi lưu lưới.

### UC-05. Chốt hoặc mở lại kỳ

Người xếp lịch lưu hết các ô đang sửa và bấm chốt. Hệ thống kiểm tra lại lịch đã lưu. Nếu còn lỗi, người xếp lịch xem lỗi và xác nhận rõ để tiếp tục. Kỳ chuyển sang Đã chốt và người có quyền xem trong đơn vị thấy lịch.

Người xếp lịch có thể mở lại chốt bằng lý do bắt buộc. Kỳ trở về Nháp, ghi sự kiện vào nhật ký và rời danh sách kỳ đã chốt của nhân viên.

### UC-06. Điều chỉnh sau chốt

Người xếp lịch chọn kỳ đã chốt còn ngày cần xử lý. Các thao tác gồm sửa ô, chọn người thay, điền ca trống, lập phương án nghỉ nhiều ngày, bổ sung người ngày sự kiện và ghi nhận CN được gọi lên làm N. Hệ thống trình bày các ô cũ/mới và các lỗi mới. Khi người dùng xác nhận, hệ thống cập nhật lịch, đánh dấu ô điều chỉnh, ghi nhật ký và thông báo cho người bị ảnh hưởng. Yêu cầu sửa ngày đã qua bị từ chối.

### UC-07. Gửi và duyệt nghỉ

Nhân viên đã có mã lịch chọn loại nghỉ, khoảng ngày và lý do. Yêu cầu hợp lệ được ghi Chờ duyệt, có nhãn gửi muộn khi quá hạn. Nhân viên có thể rút trong trạng thái này. Người xếp lịch xem ca bị ảnh hưởng và cảnh báo trước khi duyệt hoặc từ chối.

Khi duyệt vào kỳ Nháp, hệ thống điền mã nghỉ. Khi duyệt vào kỳ đã chốt, hệ thống áp dụng những ngày chưa qua và tạo ca trống cho ô D/N bị thay. Khi chưa có kỳ, hệ thống lưu quyết định và nhắc người xếp lịch nhập nghỉ sau khi tạo kỳ. Quyết định từ chối lưu ghi chú và gửi thông báo.

### UC-08. Gửi nguyện vọng

Nhân viên chọn một ngày từ ngày mai thuộc kỳ Nháp, gửi một trong bốn loại “Muốn nghỉ”, “Muốn ca ngày (D)”, “Muốn ca đêm (N)” hoặc “Không muốn trực đêm”. Gửi lại cùng ngày thay nội dung đã gửi. Giới hạn mỗi người mỗi kỳ lấy từ bộ quy tắc. Người xếp lịch chạy máy và xem mức đáp ứng.

Nguyện vọng là ưu tiên mềm. Đơn nghỉ đã duyệt được nhập lịch theo luồng riêng. Kỳ đã chốt dừng nhận và rút nguyện vọng.

### UC-09. Đổi ca hoặc nhờ trực

Người gửi chọn ca D/N của mình trong kỳ đã chốt, chọn đồng nghiệp và ca D/N nhận lại trong cùng kỳ nếu là đổi hai chiều. Người nhận đồng ý thì yêu cầu sang Chờ người xếp lịch duyệt. Nếu người nhận từ chối, yêu cầu kết thúc ở Từ chối. Người gửi có thể rút khi yêu cầu còn chờ.

Người xếp lịch xem trước dựa trên lịch hiện tại và duyệt hoặc từ chối. Duyệt áp dụng các thay đổi qua quy trình điều chỉnh sau chốt. Yêu cầu đã duyệt có phiếu XLSX. Nội dung phiếu là thông tin đổi trực của bản thử và có chỗ xác nhận.

### UC-10. Xem và tải lịch

Nhân viên chọn kỳ đã chốt, xem lịch cá nhân hoặc lịch cả khoa và xem thông báo liên quan. Màn hình cá nhân hỗ trợ lịch ICS từ ca D/N/AD với khung giờ cấu hình trong mã. Người xếp lịch tải lịch của đơn vị dưới dạng Excel hoặc CSV, tệp nháp được phân biệt bằng tiền tố `NHAP_`. Tệp Excel từ các trang của người xếp lịch có bảng kiểm tra, thống kê và sổ giờ `Ghi_no`. Tệp CSV có một dòng cho mỗi người mỗi ngày.

### UC-11. Điều kiện xếp lịch và giờ thừa

Người xếp lịch có thể xem giá trị gốc, chỉnh tham số được phép, lưu hoặc khôi phục về bộ gốc. Cấu hình mới áp dụng khi kiểm tra lại lịch, kể cả kỳ đã chốt. Trang Điều kiện xếp lịch cho nhập ngày lễ và đặt nhu cầu người theo ca D/N trong ngày sự kiện. Đơn vị dùng các công cụ ở trang Điều chỉnh sau chốt nếu cần phân thêm người cho kỳ đã chốt.

Trang Giờ thừa, nghỉ bù hiển thị số dư của các kỳ đã chốt và cho bật kỳ Nháp dưới dạng dự kiến. Người xếp lịch nhập số dư đầu, thêm hoặc xóa điều chỉnh tay của kỳ đã chốt; thêm điều chỉnh phải có lý do. Trang Giờ, phép của tôi hiển thị sổ cá nhân, phép năm và số lần CN được gọi lên làm N, theo mã gắn với tài khoản.

### UC-12. Xếp và kiểm tra bằng CLI

Người dùng gọi `python -m cli.xep_lich` với đường dẫn XLSX. Có thể chọn `--ruleset`, `--time-limit`, `-o` hoặc `--out`. Chế độ `--kiem-tra` sử dụng lịch sẵn có để rà soát. Chế độ mặc định gọi bộ giải rồi chạy validator khi có lịch.

CLI in trạng thái và thông tin liên quan, sinh Excel nếu có lưới hoặc giải thích. Mã thoát 0 tương ứng lịch giải được hoặc kiểm tra đạt mức lỗi; 1 cho các trạng thái kết quả còn lại; 2 cho lỗi dữ liệu đầu vào được bắt dưới dạng `InputError`.

Nếu trạng thái là `INFEASIBLE`, tệp xuất có thể cung cấp chẩn đoán dù chưa có lịch đầu ra. Ô tổng hợp đạt quy tắc có thể hiện 10/10 do danh sách vi phạm rỗng ở nhánh này. Kết quả cần đọc theo trạng thái `INFEASIBLE` và phần giải thích.

## 5. Quy tắc nghiệp vụ và trạng thái

### 5.1. Các vòng đời chính

| Đối tượng | Trạng thái và chuyển trạng thái |
| --- | --- |
| Kỳ lịch | `draft` (Nháp) → `locked` (Đã chốt) khi chốt. Có thể trở về `draft` khi mở lại chốt có lý do. Điều chỉnh theo quy trình sau chốt giữ `locked`. |
| Yêu cầu nghỉ | `pending` (Chờ duyệt) → `approved`, `rejected` hoặc `withdrawn`. Chỉ chủ yêu cầu rút yêu cầu chờ. |
| Yêu cầu đổi/nhờ trực | `wait_peer` → `wait_mgr` nếu đồng nghiệp đồng ý; có thể `rejected` ở khâu đồng nghiệp hoặc người xếp lịch. `wait_mgr` → `approved` khi áp dụng thành công; chủ yêu cầu được rút trong hai trạng thái chờ. |
| Ca trống | Tạo với `filled=0` sau khi duyệt nghỉ làm trống ca D/N đã chốt. Điền thành công chuyển `filled=1`. |
| Nguyện vọng | Một bản ghi cho mỗi người và ngày trong đơn vị; cập nhật cùng khóa hoặc xóa khi rút và kỳ còn cho phép. |
| Thông báo | Tạo ở trạng thái chưa xem, chuyển sang đã xem khi nhân viên đánh dấu qua giao diện. |

### 5.2. Chống trùng và phiên bản

- Hai kỳ trong cùng đơn vị không được giao nhau, kể cả trùng ngày biên. Tạo kỳ kiểm tra và ghi trong cùng giao dịch. Mã nhân sự không được lặp trong tệp nhập và các ngày lịch phải liên tiếp.
- Một yêu cầu nghỉ đang chờ hoặc đã duyệt chặn khoảng nghỉ bị chồng của cùng người. Yêu cầu gửi phải bắt đầu từ ngày mai, ngày kết thúc không trước ngày bắt đầu. Nếu xác định được kỳ và khoảng nghỉ vượt ngày kết thúc kỳ, người gửi tách yêu cầu.
- Không tạo thêm đề nghị đổi/nhờ trực đang chờ trên cùng ca gửi của cùng người. Điều chỉnh ngày quá khứ bị từ chối, kể cả điều chỉnh khi duyệt đổi.
- Khi thay đổi lưới lưu trữ, mô-đun tạo lại `period.version` và cập nhật thông tin lưu. Các điểm vào lưu, chốt và điều chỉnh chính truyền `base_version` để phát hiện xung đột. Khi nạp bản mới, trang xếp/sửa thử giữ các ô chỉnh còn khớp theo mã nhân sự để người dùng xem lại trước khi lưu.

### 5.3. Quy tắc kiểm tra lịch

Bảng dưới đây ghi hành vi trong mã. Cấu hình Điều dưỡng Khoa Sản v2 làm ví dụ. Các bộ khác có thông số và quy tắc bật/tắt riêng.

| Mã | Điều kiện kiểm tra | Ví dụ đang dùng |
| --- | --- | --- |
| V1 | Số người D/N đúng nhu cầu ngày. Ngày sự kiện dùng mức ít nhất bằng ngày thường. | 4 người mỗi tua với ngày thường trong ruleset Khoa Sản. Ca N do CN được gọi thêm không tính vào tua N. |
| V2 | Tua có đủ người đủ điều kiện đứng đầu khi cấu hình yêu cầu. | Mỗi tua ít nhất 1 Lead hoặc người được phép thay Lead, trong Khoa Sản có NV10. |
| V3 | Sau N, hôm sau không nhận D hoặc AD khi bật quy tắc, kể cả ngày liền kề ở kỳ trước. | Được nhận N hoặc CN hôm sau nếu thỏa các quy tắc khác. |
| V4–V5 | Giữ mã nghỉ đầu vào, ô có sẵn, ô chặn và dòng cố định khi đối chiếu với đầu vào lần xếp. | Bộ soát lịch ở chế độ chỉ kiểm tra bỏ nhóm đối chiếu này. |
| V6 | Đúng số người CN của ngày. | 1 người nội trú. Nếu CN được gọi lên làm N, vẫn tính CN của ngày và giờ theo N. |
| V7 | Đủ người nội trú làm AD ngày Chủ nhật hoặc ngày lễ khi bật. | Khoa Sản cấu hình tối thiểu 1. |
| V8 | Mã ca có trong bộ quy tắc; người dự phòng chỉ nhận D/N trong các mã làm việc. | Mã nghỉ của người dự phòng được kiểm tra theo quy tắc mã. |
| V9 | Ngày làm việc, nội trú làm AD bù đủ số người hành chính nghỉ khi bật. | Khoa Sản bật trong cấu hình. Hồ sơ nghiệp vụ ghi còn điểm cần xác nhận. |
| V10 | Khi áp dụng quy tắc cọc, mỗi người được phân vào tua ngày thường giữ đúng một chỗ phù hợp. Ngày sự kiện cần nhiều người hơn số chỗ cọc, có thể bố trí người bổ sung ngoài các chỗ cọc. | Cọc 1 cần Lead hoặc người được phép thay. Theo bộ gốc Khoa Sản, dự phòng chỉ thay ở cọc 3 hoặc 4. |
| V11 | Giờ nội trú không dưới mức tối thiểu kỳ nếu bật bắt buộc. | `hard_rules.min_hours_hard` mặc định tắt trong bộ Khoa Sản và bộ mẫu điều dưỡng nội trú. Cảnh báo W1 vẫn dùng khoảng giờ cấu hình. |
| W1, W2, W5, W6 | Cảnh báo ngoài khoảng giờ kỳ; số AD ngoài mục tiêu; có dùng dự phòng; tuần trọn vẹn ngoài khoảng giờ nếu có cấu hình. | Khoảng giờ kỳ gốc Khoa Sản là 200–216 giờ. W6 chỉ xét tuần trọn từ Thứ hai đến Chủ nhật nằm trong kỳ. |

### 5.4. Mục tiêu mềm và các giả định

- Bộ giải ưu tiên giảm dùng dự phòng, giảm sai lệch số AD và mục tiêu giờ, giảm thay cọc, đáp ứng nguyện vọng, cân bằng ca đêm, CN và ngày Chủ nhật theo trọng số. Tính tối ưu phụ thuộc mô hình, dữ liệu và thời hạn giải.
- Ngày lễ nhận được từ cột tô tím hồng theo quy ước của mẫu XLSX, từ danh sách cấu hình và dữ liệu bổ sung theo khoa. Màu xanh của ô N có thể nhận dạng trường hợp CN được gọi lên làm.
- Hạn gửi nghỉ mặc định là ngày 10 của tháng chứa ngày bắt đầu kỳ theo quy tắc ngày 26 đến ngày 25. Gửi muộn tạo nhãn cảnh báo. Mức phép, cách tính thâm niên, giờ nghỉ bù, sổ giờ và một số chỉ tiêu AD/nguyện vọng có giá trị cấu hình cần đối chiếu nghiệp vụ.
- Sổ giờ nội trú tính chênh lệch kỳ bằng giờ tính trừ giờ NB và định mức. Số dư cuối là số dư đầu cộng chênh lệch và điều chỉnh. Việc gán số dư dương theo năm dùng nguyên tắc tiêu hao phần tích lũy cũ trước và cảnh báo phần quá hạn theo tháng cấu hình.

## 6. Yêu cầu giao diện ngoài và điều hướng

| Điểm vào | Giao diện / dữ liệu | Ghi chú |
| --- | --- | --- |
| Web chung | Đăng nhập, Chọn khoa; chọn chức danh khi một khoa có nhiều lịch được gán. | Tài khoản của tôi dùng chung sau khi vào phạm vi làm việc. |
| Web quản trị | Các khoa, Tài khoản, Gán vai trò, Sao lưu dữ liệu. | Tổng quan theo đơn vị, xác nhận thay đổi phân vai hoặc thay thế dữ liệu. |
| Web xếp lịch | Các kỳ lịch, Xếp / sửa lịch, Điều chỉnh sau chốt, Yêu cầu nghỉ chờ duyệt, Giờ thừa, nghỉ bù, Nhân sự, Nhập / xuất Excel, Điều kiện xếp lịch. | Lưới tương tác cho phép điền, xóa, sao chép/dán, hoàn tác và kéo điền. |
| Web xem lịch | Lịch của tôi, Yêu cầu của tôi, Lịch cả khoa, Giờ, phép của tôi. | Có thông báo, ICS và phiếu đổi trực theo điều kiện. |
| Excel | Sheet lịch là sheet đầu. Dòng nhận diện có ô “TT” ở cột A, dòng ngày ngay dưới, bắt đầu ở cột E; cột C là mã nhân sự, cột D là chức danh và `Thang_truoc` tùy chọn. | Cột ngày liên tiếp, mã theo bộ quy tắc. Các sheet `Kiem_tra`, `Thong_ke` và `Ghi_no` khi có sổ được tạo lại lúc xuất. |
| CLI | File nhập và file xuất trên hệ thống tệp, trạng thái qua văn bản và mã thoát. | Dùng bộ quy tắc Khoa Sản mặc định, cho phép chỉ định tệp JSON khác. |

## 7. Tiêu chí chấp nhận và đầu vào cho tài liệu kiểm thử

| Mã | Điều kiện và kết quả mong đợi | Đối chiếu |
| --- | --- | --- |
| AC-01 | Đăng nhập đúng đưa người dùng vào đơn vị phù hợp; sai liên tiếp đến ngưỡng dẫn đến khóa tạm; tài khoản chỉ xem bị từ chối khi gọi thao tác duyệt. Tải lại giữ phiên hợp lệ, đổi mật khẩu kết thúc các phiên khác. | FR-01, FR-02, NFR-02. `test_app.py`, `test_domain.py` và kịch bản phiên trình duyệt. |
| AC-02 | Quản trị tạo tài khoản, gán và gỡ quyền, đổi bộ quy tắc; tệp phục hồi sai bị từ chối và phục hồi hợp lệ kết thúc các phiên hiện tại. | FR-03, FR-04, NFR-06. `test_domain.py` và kịch bản bổ sung cho khôi phục. |
| AC-03 | Tệp đúng mẫu tạo Nháp; tệp sai cấu trúc báo vị trí lỗi nếu xác định được; khoảng kỳ trùng ngày bị từ chối. | FR-05, NFR-04. `test_domain.py`, `test_roster.py`. |
| AC-04 | Lịch giả lập đủ người có nghiệm, validator không báo lỗi bắt buộc. Tình huống đã cài thiếu người báo vô nghiệm kèm nguyên nhân phù hợp. Lưới không đổi khi Web không tạo được lịch mới. | FR-07, FR-08, NFR-05, NFR-07. `test_roster.py`, `test_app.py`. |
| AC-05 | Ô ghim, ô chủ động xóa và dòng cố định được giữ khi xếp lại. Lưu nháp ghi thay đổi và nhật ký. Sửa danh sách ở kỳ Nháp đồng bộ với lưới, từ chối mã trùng hoặc chức danh sai quy cách và yêu cầu xác nhận trước khi bỏ người. | FR-06, FR-07, NFR-03. `test_service.py`, `test_app.py`, `test_features.py` và kiểm tra đầu vào chức danh. |
| AC-06 | Kỳ có thay đổi chưa lưu yêu cầu lưu trước khi chốt. Kỳ có lỗi cần xác nhận. Mở lại chốt lưu lý do và chuyển về Nháp. Hàm có phiên bản cũ trả xung đột khi đã có bản mới. | FR-09, NFR-03. `test_domain.py` và kịch bản phiên bản với hàm nghiệp vụ. |
| AC-07 | Sửa sau chốt không áp dụng ngày đã qua; điều chỉnh làm phát sinh lỗi mới yêu cầu xác nhận; ô đã sửa có dấu và người bị ảnh hưởng nhận thông báo. | FR-10, FR-11. `test_domain.py`. |
| AC-08 | Yêu cầu nghỉ trùng khoảng ngày bị từ chối; khi duyệt nghỉ trong Nháp, mã nghỉ vào lịch; khi duyệt nghỉ thay D/N đã chốt, có ca trống phù hợp để bố trí. | FR-12. `test_domain.py` và kịch bản ca trống. |
| AC-09 | Nguyện vọng hợp lệ được lưu theo người/ngày, giới hạn được áp dụng; nút xếp nhận nguyện vọng; kỳ đã chốt dừng tiếp nhận. | FR-13. `test_domain.py`, `test_app.py`. |
| AC-10 | Đổi/nhờ trực chỉ vào hàng chờ quản lý sau đồng ý của đồng nghiệp; từ chối giữ lịch; duyệt hợp lệ cập nhật lịch và cho tải phiếu. | FR-14. `test_domain.py` và kịch bản phiếu trên Web. |
| AC-11 | Người xem chỉ chọn kỳ Đã chốt trong đơn vị. ICS tạo sự kiện D/N/AD đúng ngày và ca đêm kết thúc sang ngày sau. | FR-11. `test_app.py`, `test_domain.py`. |
| AC-12 | Sửa điều kiện cập nhật cấu hình áp dụng cho cả kỳ cũ. Đặt lại khôi phục giá trị gốc. Kiểm tra số chỗ cọc ngày thường, số người bổ sung ngày sự kiện, bật ngưỡng giờ bắt buộc, số dư giờ có NB và phép theo năm vào làm. | FR-15, FR-16. `test_domain.py`, `test_roster.py` và `test_features.py`. |
| AC-13 | Mở lại XLSX xuất kiểm tra lịch, công thức và màu theo mẫu, các sheet kiểm tra/thống kê/sổ giờ phù hợp với cửa vào. Đối chiếu đầu đề và một dòng cho mỗi cặp nhân sự/ngày của CSV. | FR-17, NFR-04. `test_service.py` và kịch bản xuất mở rộng. |
| AC-14 | Chạy CLI với ca bình thường, thiếu người, lịch xếp tay và dữ liệu đầu vào sai; đối chiếu trạng thái, mã thoát và bảng xuất có thể sinh. | FR-18, NFR-07. `tests/test_roster.py` và kịch bản CLI. |

Các hồ sơ kiểm chứng cần lưu dữ liệu đầu vào giả lập, bộ quy tắc áp dụng, phiên bản mã, lệnh hoặc thao tác, kết quả thực tế và tệp hoặc ảnh minh chứng khi phù hợp. Tình trạng chạy kiểm thử được ghi theo thực tế của phiên bàn giao.

## 8. Phụ lục và tài liệu tham khảo

### 8.1. Danh mục thông báo nghiệp vụ

| Tình huống | Thông tin cần hiển thị | Điểm kiểm tra |
| --- | --- | --- |
| Tài khoản tắt, sai mật khẩu hoặc bị khóa | Hướng dẫn thử lại theo thời hạn khóa hoặc liên hệ quản trị. | `login`, `session_ok`. |
| Mẫu Excel sai hoặc kỳ trùng ngày | Nêu giới hạn file, lỗi đọc mẫu hoặc tên và khoảng ngày của kỳ bị trùng. | `create_period_from_file`, `_insert_period`. |
| Vô nghiệm hoặc chưa tìm được lịch | Hiện trạng thái và nguyên nhân nếu bộ kiểm tra sơ bộ hoặc khâu chẩn đoán tìm thấy. | `CpSatOptimizer.solve`, `render_solve_message`. |
| Chốt khi còn lỗi, sửa phát sinh lỗi mới | Liệt kê lỗi để người xếp lịch đọc và xác nhận trước khi tiếp tục. | `_lock_dialog`, `_apply_block`, `NeedConfirm`. |
| Yêu cầu nghỉ gửi muộn hoặc bị trùng | Nhãn gửi muộn; từ chối yêu cầu có ngày không hợp lệ hoặc chồng khoảng đang xử lý. | `submit_leave`, `page_leaves`. |
| Lịch đổi sau chốt | Ngày, mã cũ/mới và thông báo trong ứng dụng cho người liên quan. | `apply_after_lock`, `notices`. |
| Bộ quy tắc giả lập hoặc mẫu | Dấu hiệu bộ quy tắc chưa xác nhận và các khác biệt nếu có. | `dept_ruleset`, `streamlit_app.main`. |

### 8.2. Nguồn tham khảo và đối chiếu

| Nguồn trong SC-04 | Mục đích |
| --- | --- |
| `README.md`, `docs/06_huong_dan_chay_demo.md` | Phạm vi bản thử, yêu cầu môi trường và kịch bản chạy thử. |
| `docs/02_clinical_constraints.md`, `report/report_Nov22_tai_lieu_lech_ruleset.md` | Bối cảnh khảo sát và các khác biệt lịch sử cần xác minh bằng mã hiện hành. |
| `rulesets/*.json` | Giá trị gốc, thông số thuật toán, nhãn giả định và giả lập. |
| `app/streamlit_app.py`, `app/pages_account.py`, `app/session_cookie.py`, `app/pages_admin.py`, `app/pages_xem.py`, `app/pages_xep.py`, `app/domain.py` | Các điểm vào giao diện, quyền, luồng nghiệp vụ và xử lý trạng thái. |
| `app/store.py`, `app/service.py`, `roster_core/`, `io_excel/`, `cli/xep_lich.py` | Lưu trữ, chuẩn hóa dữ liệu, tối ưu, kiểm tra và giao diện tệp. |
| `tests/test_app.py`, `tests/test_domain.py`, `tests/test_roster.py`, `tests/test_service.py` | Tình huống kiểm tra hiện có và giới hạn bao phủ. |

Mẫu tài liệu tham chiếu được dùng cho trình tự các mục và cách tổ chức đặc tả. Căn cứ xác lập yêu cầu và hành vi trong tài liệu này là hồ sơ và mã nguồn SC-04 nêu trên.
