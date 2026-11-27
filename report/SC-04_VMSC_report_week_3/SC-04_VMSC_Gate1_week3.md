**\[Báo cáo Gate 1\] Bài toán thực tế và MVP sơ bộ** · *Bản nháp 20/11/2026*

**Chương trình:** Vinmec AI Exploration Sprint 6 Tuần (VinUni x Vinmec)
Mã nhóm: SC-04 (VMSC) · Trưởng nhóm: \[CẦN ĐIỀN: Họ tên – Mã HV\]
Thành viên: Hoàng Quốc Dũng (dựng bản thử) · Phạm Đình Bảo Khôi (Git, hồ sơ) · Lê Thị Duyên (điều kiện khoa, đo) · \[Link danh sách Mã HV\]

Tên dự án: Trợ lý xếp lịch trực
Mô tả bài toán: Cần **tự xếp và tự kiểm tra lịch trực theo quy định khoa** cho **Trưởng khoa, Điều dưỡng trưởng** nhằm **giảm 120 phút lập lịch mỗi tháng và đưa lỗi vi phạm quy tắc về 0**.

*Quy ước:* **\[Đo\]** đã đo thật · **\[GL\]** chạy trên dữ liệu giả lập · **\[MT\]** mục tiêu · **\[CXT\]** chưa xác thực.

| Nội dung | Nhóm điền báo cáo |
| :---- | :---- |
| **1 Bài toán thực tế** | **Vướng mắc:** Trưởng khoa hoặc Điều dưỡng trưởng xếp lịch bằng Excel mỗi tháng, chỉnh 2–3 lần/tuần. File không kiểm tra giờ, trùng ca, độ đều, nên phải soát tay sau khi điền. **Chỉ số:** **\[Đo\]** Khoa Sản, 11/11, 3 lần đo: 120 phút/lịch (90–180), 15 phút/lần đổi ca. **\[MT\]** Giảm 75 phút phân ca và kiểm tra, 0 lỗi trước khi phát hành. **\[CXT\]** Thời gian xếp lịch điều dưỡng theo ghi nhận: Khoa Sản 2–3 ngày, Khoa Nhi 5 ngày. |
| **2 Bằng chứng và xác nhận** | **Nhật ký:** tuần 1 có 3 buổi quan sát, 5 phỏng vấn \[Link\]. Tuần 2 đo thời gian, tìm nguyên nhân gốc \[Link\]. 17/11 khoa xác nhận 5 quy tắc. 19/11 phỏng vấn liên khoa, nhân sự và nhận góp ý của người dùng. **Phát hiện mới:** định mức theo tháng (200–216 giờ), không theo tuần. Giờ thừa/thiếu cộng dồn sang tháng sau. Lịch được gửi KHTH để đưa lên SAP. **Xác nhận:** Trưởng Phòng KHTH, email 19/11/2026 \[Link\]. |
| **3 Giải pháp và phạm vi MVP** | **Hướng chọn:** thuật toán tối ưu có ràng buộc (OR-Tools), không dùng LLM. Quy tắc rõ, kiểm chứng được, chạy offline, 0 USD. **Luồng:** Excel mẫu của khoa → máy xếp ca → bộ kiểm tra độc lập rà 8 quy tắc → người dùng sửa ô hoặc đổi ca, máy kiểm tra lại → xuất Excel cùng mẫu. **Đã làm:** lịch điều dưỡng nội trú Khoa Sản. **Chưa làm:** lịch bác sĩ, ngoại trú, dược sĩ, cộng dồn giờ, file xuất cho SAP. **Công nghệ:** Python, OR-Tools, Streamlit chạy trên máy cá nhân \[Link sơ đồ\]. **Người duyệt:** \[CẦN ĐIỀN\]. Họ kiểm tra lịch có đúng quy định không và có dùng được ngay không. |
| **4 Kết quả bước đầu** | **MVP:** trọn luồng, trên dữ liệu giả lập. **\[GL\]** Lịch 30 ngày cho 16 điều dưỡng: đạt 8/8 quy tắc trong khoảng 20 giây. Khi thiếu người, máy báo đúng ngày và lý do. Lịch xếp tay có cài 4 lỗi: máy bắt đủ 4/4. 25/25 kiểm thử tự động đạt. **Người dùng:** \[CẦN ĐIỀN số lượt và nhận xét, hoặc ghi "chưa thử"\]. **Giới hạn:** chưa đo với người dùng thật, một số thông số khoa chưa xác nhận. **Liên kết:** \[Video demo\] · \[Mã nguồn\] |
| **5 Dữ liệu và an toàn** | **Dữ liệu:** 100% giả lập, dựng theo cấu trúc file mẫu của khoa. Tên nhân sự là mã vai trò. Không có dữ liệu người bệnh. **Lưu trữ:** máy cá nhân và GitHub private, chỉ 3 thành viên truy cập. Không gọi cloud hay AI bên ngoài. **Rủi ro:** lịch sai dẫn đến thiếu người trực. Kiểm soát: kiểm tra độc lập, người xếp lịch duyệt trước khi phát hành (Khôi). Một số tài liệu nhóm nhận từ khoa đã được loại khỏi Git, chờ mentor cho ý kiến. |
| **6 Kế hoạch và đề nghị** | **Việc 1:** thử với 3–5 người dùng, đo thời gian và số lỗi trước/sau – Duyên – 26/11. **Việc 2:** bổ sung định mức tháng, cộng dồn giờ, AD Chủ nhật, rồi xin khoa xác nhận – Dũng, Khôi – 25/11. **Đề nghị:** đi tiếp. Cần KHTH cung cấp định dạng file SAP, khoa cung cấp cấu trúc lịch bác sĩ, mentor cho ý kiến về tài liệu nhạy cảm – 24/11. |

Hồ sơ Gate 1: \[Link thư mục Drive\], gồm báo cáo, video demo, email xác nhận, báo cáo tuần 1–2.
