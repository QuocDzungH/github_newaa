# Điều kiện xếp lịch cần khoa cung cấp thêm

- **Phạm vi:** lịch điều dưỡng Khoa Sản. Các khoa khác sẽ phỏng vấn trong tuần 23–27/11/2026.
- **Nguồn:** góp ý của đại diện khoa làm nhiệm vụ xếp lịch trực, ngày 18/11/2026 ([bản ghi](góp%20ý%20về%20các%20điều%20kiện.txt)). Nhóm đã hỏi lại và làm rõ một phần vào ngày 21/11/2026.
- **Các quy tắc đã rõ** được ghi trong [`plan_A/docs/02_clinical_constraints.md`](../docs/02_clinical_constraints.md) (mục 4b, mã K1–K12) và trong `plan_A/rulesets/khoa_san_dieu_duong.json` (version 2).
- **Cách dùng file này:** gửi các câu dưới đây cho khoa, ghi câu trả lời vào ô "Trả lời", rồi cập nhật hai file trên.

## 1. Giờ làm trong tháng

| # | Câu hỏi | Vì sao cần hỏi | Trả lời |
| :-- | :-- | :-- | :-- |
| 1.1 | Tháng có 5 Chủ nhật thì "căn chỉnh cho phù hợp" là chỉnh cái gì, chỉnh bao nhiêu giờ? Khoảng 200–216 giờ có đổi không? | Kỳ có 5 Chủ nhật chỉ có 25 ngày làm việc. Cách tính hiện tại cho ra 192–208 giờ, không khớp với 200–216 giờ. | |
| 1.2 | Mức tối thiểu 200 giờ là bắt buộc (lịch thiếu giờ thì không được dùng), hay chỉ cần cảnh báo cho người xếp lịch? | Quyết định máy được phép trả về lịch có người dưới 200 giờ hay không. | |
| 1.3 | Mức tối đa 216 giờ có được vượt không, ví dụ khi có sự kiện phát sinh? Nếu được thì phần giờ vượt có vào quỹ nghỉ bù không? | Khoa nói giờ thừa được ghi nợ sang tháng sau, nhưng lại cũng có mức trần 216 giờ. | |
| 1.4 | Giờ nghỉ bù và ngày phép có được tính vào 200 giờ tối thiểu không? Mỗi ngày nghỉ tính bao nhiêu giờ? | Mã `P` hiện tính 8 giờ. Các mã nghỉ khác (M, L, B, KH, TL, O) chưa rõ nghĩa và đang tính 0 giờ. | |

## 2. Quỹ nghỉ bù ("ghi nợ")

| # | Câu hỏi | Vì sao cần hỏi | Trả lời |
| :-- | :-- | :-- | :-- |
| 2.1 | Ngày nghỉ bù ghi bằng mã nào trên lịch? Có phải mã khác với nghỉ phép không? | Phải tách quỹ nghỉ bù với ngày phép, nên cần biết mã riêng. | |
| 2.2 | Người thừa giờ tháng trước "được ưu tiên nghỉ bù": tháng sau phải trả bao nhiêu giờ? Trả hết hay trả một phần? | Máy cần biết số giờ nghỉ bù phải xếp cho mỗi người. | |
| 2.3 | Đến tháng 3 năm X+1 mà giờ nợ của năm X vẫn chưa trả hết thì xử lý thế nào: mất, quy ra tiền, hay chuyển tiếp? | Quyết định sheet "ghi nợ" làm gì khi tới hạn. | |
| 2.4 | Sau ca N được nghỉ toàn bộ sáng và chiều "cho đến lúc mặt trời lặn": khoảng nghỉ này có ghi vào quỹ nghỉ bù không? Nếu có thì bao nhiêu giờ? | "Mặt trời lặn" không phải một giờ cố định, máy không tính được. | |
| 2.5 | Ca N 8 giờ và ca D 8 giờ bắt đầu, kết thúc lúc mấy giờ? Lịch điều dưỡng Khoa Sản có dùng hai loại ca này không, và nếu có thì ghi bằng mã nào? | Lịch mẫu của khoa chỉ có D và N 12 giờ. | |

## 3. Ca trực và nghỉ sau ca

| # | Câu hỏi | Vì sao cần hỏi | Trả lời |
| :-- | :-- | :-- | :-- |
| 3.1 | Lịch điều dưỡng Khoa Sản có ca 24 giờ không? Nếu có thì ghi bằng mã nào? | Quy tắc "trực 24 giờ nghỉ 16 giờ" chưa áp dụng được vì lịch mẫu không có mã ca 24 giờ. | |
| 3.2 | D-D-N được phép. Vậy D-D-D (3 ca ngày liên tiếp) có được không? Một người được trực tối đa bao nhiêu ca liên tiếp? | Chưa có giới hạn số ca liên tiếp. | |
| 3.3 | 2 ca N liên tiếp được phép. Có giới hạn số ca N liên tiếp không (ví dụ N-N-N)? | Chưa có giới hạn. | |

## 4. Số người mỗi ngày và sự kiện phát sinh

| # | Câu hỏi | Vì sao cần hỏi | Trả lời |
| :-- | :-- | :-- | :-- |
| 4.1 | Ngày thường cần bao nhiêu người ca D và bao nhiêu người ca N? | Ngày có sự kiện cần tối thiểu 4D + 4N. Prototype đang xếp đúng 4D + 4N cho mọi ngày, nên không rõ "bổ sung thêm người" là so với con số nào. | |
| 4.2 | Khi có sự kiện, ưu tiên gọi thêm ai: người đang nghỉ, người dự phòng (OUT), hay người trực CN? | Máy cần biết thứ tự chọn người khi sửa lịch giữa tháng. | |
| 4.3 | Sửa lịch vì sự kiện có được đổi các ca đã công bố của người khác không, hay chỉ được thêm người? | Quyết định phạm vi máy được phép sửa. | |

## 5. Chủ nhật, CN (call night), ngày lễ

| # | Câu hỏi | Vì sao cần hỏi | Trả lời |
| :-- | :-- | :-- | :-- |
| 5.1 | "Cuối tuần chủ nhật phải có AD": thứ Bảy có phải có AD không? | Bản ghi viết "cuối tuần chủ nhật". | |
| 5.2 | Người AD Chủ nhật lấy từ khối nào: nội trú hay hành chính, phòng khám? Người có mã nghỉ có được tính vào AD đó không? | Hiện tại máy không xếp AD Chủ nhật cho nội trú, và không đổi các dòng hành chính. | |
| 5.3 | "CN chia đều": chia theo số lần CN mỗi người trong tháng? Lead có tham gia chia đều như mọi người không? | Hiện CN đang dồn vào Lead. | |
| 5.4 | Có còn ưu tiên xếp CN cho người vừa trực N đêm trước không? | Đây là quy tắc nhóm lấy từ phỏng vấn, chưa được khoa xác nhận lại. | |
| 5.5 | Màu BLUE cho ô CN chuyển thành N: có cần đúng một mã màu nào không? Tô trên Excel, trên web hay cả hai? | | |
| 5.6 | Ngày lễ "tối thiểu 4D và 4N, tính theo tháng" nghĩa là gì: tổng số ca D và ca N vào các ngày lễ trong tháng, của cả khoa hay của mỗi người? | Chưa hiểu logic khi "4D, 4N" được tính theo tháng chứ không theo ngày. | |
| 5.7 | Câu "đi làm lễ, dc …" trong bản ghi còn thiếu phần sau là gì? | Câu bị cụt. | |
| 5.8 | Danh sách ngày lễ trong kỳ lịch lấy ở đâu? | Ruleset hiện chưa khai báo ngày lễ nào. | |

## 6. Nghỉ phép

| # | Câu hỏi | Vì sao cần hỏi | Trả lời |
| :-- | :-- | :-- | :-- |
| 6.1 | Từ năm thứ 5 được cộng thêm 1 ngày phép: chỉ cộng một lần, hay cứ mỗi 5 năm lại cộng thêm 1 ngày? | | |
| 6.2 | Ngày 10 hằng tháng là hạn chót xếp lịch. Kỳ lịch chạy từ ngày 26 đến ngày 25, vậy ngày 10 tính theo tháng nào? Hạn gửi đơn xin nghỉ là ngày nào? | | |
| 6.3 | Khi duyệt nghỉ phải "kiểm tra số giờ cho phép": số giờ cho phép là gì, ví dụ người đó còn đủ 200 giờ tối thiểu sau khi nghỉ? | Bản ghi chỉ viết "số giờ cho phép". | |
| 6.4 | Số ngày phép còn lại của mỗi người lấy từ đâu: phòng nhân sự hay khoa tự theo dõi? | Máy cần số dư phép đầu kỳ. | |

## 7. Chờ phòng nhân sự trả lời (khoa sẽ hỏi lại)

| # | Câu hỏi | Trả lời |
| :-- | :-- | :-- |
| 7.1 | 1 công bằng bao nhiêu giờ? | |
| 7.2 | Đi làm ca 12 giờ thì tính 1 công, dư 4 tiếng? | |
| 7.3 | Đi làm ngày lễ thì tính 1 công, dư 8 tiếng? | |
| 7.4 | Sau khi đi làm ngày lễ được nghỉ 24 giờ? | |
