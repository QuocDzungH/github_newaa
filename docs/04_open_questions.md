# CÂU HỎI CẦN LÀM RÕ VỚI KHOA (XẾP LỊCH TRỰC)

- **Cập nhật:** 17/11/2026
- **Nguồn:** [README.md §8](../README.md) và bảng điều kiện R1–R15 ở [02_clinical_constraints.md §8](02_clinical_constraints.md)
- **Hỏi ai:** Trưởng khoa Sản (Thái Bằng), Điều dưỡng trưởng Khoa Sản, Trưởng Phòng KHTH (Chu Thanh Sơn)
- **Hạn:** trước 12:00 Thứ Năm 19/11/2026, kịp đưa vào hồ sơ sàng lọc đợt 1

> **Khi ghi câu trả lời:** chỉ ghi quy tắc và cấu trúc, như tên trường, kiểu dữ liệu, ai nhập, lưu ở hệ thống nào, bao lâu một lần. Không ghi tên thật, lịch thật hay giá trị thật. Không chụp ảnh, không ghi âm. Hỏi theo sự việc đã xảy ra, ví dụ "Lần gần nhất chị xếp lịch tháng…", không hỏi ý kiến hay gợi ý giải pháp.

---

## Q1. Định mức 140 giờ/tháng và mức 44 giờ hành chính/tuần quan hệ thế nào?

- **Bối cảnh:** báo cáo tuần 2 ghi "140 giờ/người/tháng" (R10). Nhóm mới xác nhận thêm R1: tối đa 44 giờ hành chính/tuần, chưa tính giờ trực. 44 giờ/tuần tương đương khoảng 190 giờ/tháng, nên hai con số không khớp nhau.
- **Cần biết:**
  - 140 giờ là giờ trực, giờ hành chính hay tổng cả hai?
  - Đây là mức tối thiểu, mức tối đa hay mức cần tiệm cận?
  - Có tính theo kỳ khác (tuần, tháng, quý) không?
- **Ảnh hưởng:** quyết định R10 là ràng buộc cứng hay ràng buộc mềm.
- **Trả lời:**
- **Người trả lời / ngày:**

## Q2. Lịch công tác được lưu ở đâu, ở dạng nào?

- **Bối cảnh:** R4 yêu cầu không xếp trực trùng lịch công tác, nên bộ giải cần dữ liệu đầu vào này.
- **Cần biết:**
  - Lịch được lưu ở Excel, Outlook, phần mềm nội bộ hay giấy?
  - Ai nhập lịch, và nhập trước bao lâu?
  - Lịch có những trường nào (người, ngày bắt đầu, ngày kết thúc, nửa ngày hay cả ngày)?
- **Ảnh hưởng:** thiết kế file đầu vào và các trường dữ liệu giả lập.
- **Trả lời:**
- **Người trả lời / ngày:**

## Q3. Ca trực có được chồng lên giờ hành chính không?

- **Bối cảnh:** R1 chỉ tính giờ hành chính (44 giờ/tuần), chưa tính giờ trực.
- **Cần biết:**
  - Ca trực có thể bắt đầu trong giờ hành chính không, ví dụ trực 24h bắt đầu lúc 7h30?
  - Sau ca trực, người đó có được nghỉ giờ hành chính hôm sau không?
  - Bộ giải có cần biết lịch làm hành chính của từng người không?
- **Ảnh hưởng:** có cần thêm lịch hành chính làm đầu vào và thêm ràng buộc chồng giờ hay không. Câu này liên quan R11.
- **Trả lời:**
- **Người trả lời / ngày:**

## Q4. Lịch trực bác sĩ và lịch trực điều dưỡng khác nhau ở điểm nào?

- **Bối cảnh:** hai loại lịch "có thể khác nhau một chút". Nhóm sẽ bổ sung sau (ghi nhận 17/11).
- **Cần biết:**
  - Hai loại lịch khác nhau ở độ dài ca, số người mỗi ca, định mức giờ hay quy tắc cuối tuần?
  - Ai xếp lịch nào? (Trưởng khoa xếp lịch bác sĩ, Điều dưỡng trưởng xếp lịch điều dưỡng?)
  - Hai lịch nằm chung một file hay tách riêng?
- **Ảnh hưởng:** dùng một mô hình chung có cấu hình theo loại nhân sự, hay làm hai mô hình riêng.
- **Thêm việc:** chưa đo thời gian xếp lịch của Điều dưỡng trưởng. Bấm giờ ít nhất 1 lần.
- **Trả lời:**
- **Người trả lời / ngày:**

## Q5. Các ràng buộc R11–R14 có đúng với thực tế không? Ngoại lệ khi đổi ca (R15) là gì?

- **Bối cảnh:** bốn ràng buộc dưới đây là giả định của nhóm và đang có trong code và docs, nhưng khoa chưa xác nhận.

| Mã | Ràng buộc | Đúng / Sai / Sửa thành |
| :-- | :-- | :-- |
| R11 | Sau ca 24h hoặc ca đêm phải nghỉ ít nhất 24 giờ | |
| R12 | Mỗi ca có ít nhất 1 bác sĩ trực chính có thẩm quyền ký (ví dụ 1 trực chính + 1 trực phụ) | |
| R13 | Hai ca đêm của cùng một người cách nhau tối thiểu 3–4 ngày | |
| R14 | Tổng giờ trong tháng lệch không quá ±5% so với định mức | |

- **R15, ngoại lệ khi đổi ca:**
  - Ai được duyệt đổi ca?
  - Hai người đổi cho nhau thì có phải cùng vai trò không?
  - Đổi ca sát giờ có được không?
- **Ảnh hưởng:** ràng buộc nào sai thì sửa `rulesets/khoa_san_dieu_duong.json` và `docs/02_clinical_constraints.md`.
- **Trả lời:**
- **Người trả lời / ngày:**

## Q6. Ở Khoa Sản, ca trực dài bao nhiêu giờ, mỗi ca cần bao nhiêu người, gồm những vai trò nào?

- **Bối cảnh:** R3 cho biết độ dài ca linh động (8, 12, 14, 16 hoặc 24 giờ) tùy khoa. Bản thử vòng 1 làm cho Khoa Sản trước.
- **Cần biết:**
  - Khoa Sản dùng những loại ca nào? Mỗi loại bắt đầu và kết thúc lúc mấy giờ?
  - Mỗi ca cần bao nhiêu người, gồm vai trò nào (trực chính, trực phụ, điều dưỡng)?
  - Cuối tuần và ngày lễ có khác ngày thường không?
- **Ảnh hưởng:** cấu hình ca và nhu cầu nhân sự trong dữ liệu giả lập (R7, R12).
- **Trả lời:**
- **Người trả lời / ngày:**

## Q7. Con số 3–6 tiếng lập lịch là của khoa nào?

- **Bối cảnh:** một khoa khác kể việc lập lịch mất 3–6 tiếng. Biên bản họp 17/11 ghi 3–5 tiếng, bản README trước ghi 5–6 tiếng. Chưa ghi tên khoa.
- **Cần biết:** đó là khoa nào? Ai đã kể? Có thể bấm giờ trực tiếp 1 lần ở khoa đó không?
- **Ảnh hưởng:** bằng chứng cho tiêu chí A1 (mức độ nghiêm trọng, quy mô) khi mở rộng ra nhiều khoa. Nếu chưa đo được, trong hồ sơ phải ghi "(theo lời kể)".
- **Trả lời:**
- **Người trả lời / ngày:**

## Q8. Ngày lễ tính giờ thế nào? (khoa hẹn trả lời, góp ý 18/11/2026)

- **Bối cảnh:** khoa góp ý 18/11. Máy đã đọc ngày lễ từ cột tô tím hồng và bắt buộc tối thiểu 1 AD nội trú, đủ 4D 4N, 1 CN. Cách tính giờ thì chờ khoa; hiện ngày lễ không tính vào định mức.
- **Cần biết:**
  - Làm ca 12 giờ thì tính 1 công và dư 4 giờ?
  - Làm ngày lễ thì 1 công được dư 8 giờ?
  - Sau khi làm ngày lễ được nghỉ 24 giờ?
  - Nhịp "DDN" khoa nhắc là nhịp được phép hay nhịp nên dùng?
- **Ảnh hưởng:** cách tính định mức và giờ dư (sheet "Ghi nợ" sau này), quy tắc nghỉ sau ngày lễ.
- **Trả lời:**
- **Người trả lời / ngày:**

---

## Sau khi có câu trả lời

1. Cập nhật trạng thái trong [02_clinical_constraints.md](02_clinical_constraints.md) (mục 4, 5, 8) và ruleset JSON, rồi xóa câu đã trả lời khỏi README §8.
2. Nếu thêm hoặc bỏ quy tắc: sửa `roster_core/constraints.py` hoặc `objective.py`, `validator.py` và test (xem 02 mục 7).
