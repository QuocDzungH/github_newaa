# ĐIỀU KIỆN XẾP LỊCH TRỰC

- **Cập nhật:** 27/11/2026 (thêm B12: tối thiểu 44 giờ mỗi tuần, đã chốt; thêm K5, K6, K8–K12 dạng tùy chọn có nhãn giả định; trước đó 22/11/2026)
- **Vai trò:** đây là file **duy nhất** mô tả các điều kiện xếp lịch trực bằng chữ. README và các tài liệu khác chỉ trỏ về đây.
- **Nguồn tham số:** [`rulesets/khoa_san_dieu_duong.json`](../rulesets/khoa_san_dieu_duong.json) (version 2). Mọi con số dưới đây lấy từ file này. Sửa JSON thì sửa file này trong cùng commit. Người xếp lịch còn chỉnh một số điều kiện trên màn hình **Điều kiện xếp lịch** (lưu trong CSDL, đè lên JSON cho riêng khoa đó, không sửa file).
- **Code dùng các điều kiện:** bộ xếp lịch [`roster_core/constraints.py`](../roster_core/constraints.py) (quy tắc bắt buộc) và [`roster_core/objective.py`](../roster_core/objective.py) (quy tắc nên có); bộ kiểm tra độc lập [`roster_core/validator.py`](../roster_core/validator.py) (mã V1–V12, cảnh báo W1, W2, W5, W6). Khi đếm "đạt x/y quy tắc bắt buộc", máy chỉ đếm quy tắc khoa đang bật (`active_rules`); quy tắc tắt hiện "Không áp dụng".

### Ký hiệu trạng thái

| Ký hiệu | Nghĩa |
| :-- | :-- |
| ✅ | Khoa đã xác nhận (17/11/2026) |
| 🏥 | Đại diện khoa làm nhiệm vụ xếp lịch góp ý (18/11/2026), nhóm hỏi lại và làm rõ (21/11/2026). Một số chỗ trong code ghi "góp ý 20/11": đây là cùng một buổi (Khôi xác nhận 22/11). Chưa có xác nhận bằng văn bản |
| 📄 | Theo file mẫu lịch của khoa và phỏng vấn điều dưỡng, chưa có xác nhận bằng văn bản |
| 📋 | Theo báo cáo tuần 2 |
| ⚠️ | Giả định của nhóm, đánh dấu `gia_dinh` trong JSON, cần khoa xác nhận |
| ⛔ | Chưa làm trong code |

Các câu chưa rõ logic gửi lại khoa nằm ở [`report/need_provide_more_constraint.md`](../report/need_provide_more_constraint.md).

---

## 1. Phạm vi

| Loại lịch | Trạng thái |
| :-- | :-- |
| Lịch điều dưỡng **nội trú** Khoa Sản | Đã có ruleset và code (mục 2–7). Góp ý 18/11 🏥 chỉ đúng cho điều dưỡng Khoa Sản |
| Lịch điều dưỡng ngoại trú, phòng khám | ⛔ Chỉ giữ nguyên các dòng hành chính như file đầu vào. Chưa có cấu trúc lịch ngoại trú |
| Lịch bác sĩ | ⛔ Chưa có cấu trúc file. Điều kiện chung ở mục 8 |
| Lịch dược sĩ, phía KHTH | ⛔ Chưa thu thập |
| Các khoa khác | ⛔ Quy tắc có thể khác một chút (độ dài ca, giới hạn giờ/tuần, ...). Nhóm phỏng vấn trong tuần 23–27/11/2026 |

Kỳ lịch theo file mẫu của khoa: từ ngày 26 tháng này đến ngày 25 tháng sau (ví dụ 26/11–25/12, 30 ngày).

**Ngày lễ** 🏥: khoa tô **tím hồng cả cột** ngày lễ trong file Excel. Máy đọc ngày lễ từ màu này: cột có ô thứ/ngày ở đầu cột tô tím hồng, hoặc từ 60% số ô nhân sự trong cột tô tím hồng. Máy nhận theo sắc màu (tím đến hồng), nên vài ô tô tím nhạt hay hồng để ghi chú (như file mẫu) không bị coi là ngày lễ, và màu tím của ô `P` cũng không bị nhầm. `hours_target.holidays` trong JSON là danh sách ngày lễ thêm (đang để trống). Màn hình không có nút đánh dấu ngày lễ (khoa chọn chỉ đọc từ file).

---

## 2. Mã ca và cách tính giờ

| Mã | Nghĩa | Giờ tính | Máy tự xếp? | Nguồn |
| :-- | :-- | :-- | :-- | :-- |
| `AD` | Hành chính, 8h–17h | 8 | Có (nội trú) | 📄 |
| `1/2` | Nửa ngày hành chính (ví dụ sáng Thứ 7) | 4 | Không, chỉ đọc từ file | 📄 |
| `D` | Ca ngày, 7h30–19h30 | 12 | Có | 📄 |
| `N` | Ca đêm, 19h30–7h30 hôm sau | 12 | Có | 📄 |
| `16` | Ca 16 giờ | 16 | Không, chỉ đọc từ file | 📄 |
| `CN` | Trực gọi tại nhà (call N), không tính giờ | 0 | Có (nội trú) | 📄 |
| `P` | Nghỉ phép, nghỉ bù (vẫn hưởng lương) | 8 | Không, người dùng điền | 📄 |
| `M`, `L`, `B`, `KH`, `TL`, `O` | Các mã nghỉ khác | 0 | Không, người dùng điền | ⚠️ chưa rõ nghĩa và số giờ |

**Giờ tháng của điều dưỡng nội trú** 🏥: **200–216 giờ/tháng**, tối thiểu 200 giờ, tối đa 216 giờ. **Giờ mỗi tuần:** mỗi người nội trú tối thiểu **44 giờ** trong mỗi tuần trọn Thứ 2 – Chủ nhật của kỳ, là quy tắc bắt buộc (B12, đã chốt 27/11/2026). Chưa có giới hạn tối đa mỗi tuần. Tháng có 5 Chủ nhật thì "căn chỉnh cho phù hợp": chưa rõ cách (⛔ K5).

**Ca CN bị gọi vào** 🏥: khi đông khách, người trực CN bị gọi vào làm thì ô đổi thành `N`, tính giờ như ca N (12 giờ), tô màu BLUE. Người dùng sửa được ô CN thành N trên bảng; ⛔ chưa tô màu riêng, chưa đếm số lần (K8).

**Độ dài ca** 🏥: 8 / 12 / 24 giờ; ca 16 giờ và 4 giờ (`1/2`) tùy khoa. Trực 24 giờ thì nghỉ 16 giờ sau ca; lịch điều dưỡng Khoa Sản hiện chưa có mã ca 24 giờ.

**Khoảng giờ cho phép** 🏥: mỗi người **200–216 giờ/tháng** (`hours_target.min_hours`, `max_hours`), thay cho mức ±12 giờ trước đây. Máy vẫn kéo tổng giờ về gần định mức, và phạt thêm khi ra ngoài khoảng này.

**Cách tính giờ ngày lễ: chờ khoa trả lời.** Hiện ngày lễ không tính vào định mức (như cũ). Khoa sẽ trả lời: làm ca 12h thì 1 công dư 4 giờ? làm ngày lễ thì 1 công dư 8 giờ? sau khi làm lễ được nghỉ 24 giờ?

---

## 3. Nhân sự

| Khối | Mã trong file | Máy xếp lịch? | Ghi chú |
| :-- | :-- | :-- | :-- |
| Hành chính, phòng khám | HCT1-2, HC1-7, OUT1-3 | Không | Giữ nguyên như file đầu vào (`co_dinh`) |
| Nội trú | LeadDD1-4, NV1-12 | Có: D, N, AD, CN | 4 nhóm (tua), mỗi nhóm 1 Lead + 3 NV. Nhóm đọc từ file |
| Người thay Lead | NV10 | Có | Được đứng đầu tua thay Lead (`lead_substitutes`) |
| Dự phòng | OUT4-5 | Có: chỉ D, N | Chỉ gọi khi thiếu người (`reserve_regex`) |

**Cọc** 🏥 = mức kinh nghiệm, giảm dần từ cọc 1 đến cọc 4, lấy theo **vị trí dòng trong tua** của file lịch (vị trí của mỗi người trong file không đổi): Lead là cọc 1, ba người sau lần lượt là cọc 2, 3, 4.

| Cọc | Người (file mẫu) |
| :-- | :-- |
| 1 | LeadDD1, LeadDD2, LeadDD3, LeadDD4 |
| 2 | NV1, NV4, NV7, NV10 |
| 3 | NV2, NV5, NV8, NV11 |
| 4 | NV3, NV6, NV9, NV12 |

Cọc không ghi vào file Excel (khoa chọn 20/11). Trên màn hình, rê chuột vào mã nhân viên để xem cọc; tab Thống kê có cột Cọc.

---

## 4. Quy tắc bắt buộc

Lịch vi phạm một quy tắc trong bảng này bị coi là **không hợp lệ**. Bộ xếp lịch không bao giờ tự nới các quy tắc này: nếu không xếp được, nó báo ngày nào và lý do gì (ví dụ "thiếu 1 người cọc 2 cho tua D", hoặc chỉ đích danh ô đã điền sẵn mâu thuẫn).

| Mã | Quy tắc | Tham số JSON | Kiểm tra | Nguồn |
| :-- | :-- | :-- | :-- | :-- |
| B1 | Mỗi ô chỉ một mã, và phải là mã hợp lệ (mục 2) | `shift_hours`, `leave_codes` | V8 | 📄 |
| B2 | Mỗi ngày, kể cả Chủ nhật và ngày lễ, có đúng **4 người tua D** và **4 người tua N**. **Ngày sự kiện** (khoa nhập trên màn hình) cần đúng số người khoa đặt, không ít hơn ngày thường; người vượt 4 chỗ cọc là **người bổ sung** | `coverage.D_per_day`, `N_per_day`; `events` (CSDL) | V1 | 📄, 🏥 (ngày sự kiện: K6, làm 27/11 ⚠️) |
| B3 | Mỗi tua D và tua N có ít nhất **1 người đứng đầu**: LeadDD, hoặc NV10 | `coverage.lead_per_shift`, `lead_substitutes` | V2 | 📄 |
| B4 | Mỗi ngày đúng **1 người CN**, lấy từ nội trú; người CN không làm ca khác hôm đó. **CN bị gọi vào** (ô N tô xanh): vẫn là người CN của ngày, làm thêm ngoài tua N (không tính vào 4 người tua N, không xét cọc), tính giờ như ca N, vẫn theo B5 | `coverage.CN_per_day`; ô CN bị gọi (CSDL, hoặc ô N tô xanh trong file) | V6 | 📄, 🏥 (CN bị gọi: K8, làm 27/11 ⚠️ màu) |
| B5 | Sau ca N, hôm sau **nghỉ ban ngày**: không D, không AD. Được trực tiếp **N** hoặc **CN** đêm hôm sau, nên **2 ca N liên tiếp được phép**. Áp dụng cả qua ranh giới tháng: N ngày 25 thì ngày 26 không D, AD (máy đọc sheet `Thang_truoc`) | `hard_rules.rest_after_N` | V3 | 📄, 🏥 (K1, làm 22/11) |
| B6 | Giữ nguyên **ngày nghỉ đã đăng ký** và **mọi ô đã điền sẵn**; giữ nguyên các dòng hành chính | `hard_rules.keep_prefilled_cells` | V4 (ngày nghỉ), V5 (ô khác) | ✅ R5 |
| B7 | **Chủ nhật và ngày lễ có tối thiểu 1 điều dưỡng nội trú làm AD.** Có thể thêm người: máy chỉ thêm cho người đang dưới 200 giờ; người dùng tự thêm được | `hard_rules.inpatient_AD_on_sunday_holiday` = 1 | V7 | 🏥 |
| B8 | Người dự phòng chỉ nhận tua D hoặc N | `reserve_regex` | V8 | 📄 |
| B9 | Người hành chính (HCT, HC) nghỉ vào ngày làm việc nào thì khối nội trú có ít nhất bấy nhiêu người làm AD ngày đó | `hard_rules.hc_leave_cover` | V9 | ⚠️ (nhóm yêu cầu 19/11) |
| B10 | **Thay người theo cọc** trong tua D/N (bảng dưới). Ngày sự kiện: 4 người ngồi 4 chỗ cọc, người bổ sung không ngồi chỗ nào nhưng vẫn theo quy tắc không thay dây chuyền | `hard_rules.tier_substitution`, `tiers.reserve_slots` | V10 | 🏥 |
| B11 | **Giờ tối thiểu mỗi kỳ là bắt buộc** (mặc định **tắt**): mỗi điều dưỡng nội trú đạt `min_hours` (200 giờ). Khi tắt chỉ là cảnh báo W1 | `hard_rules.min_hours_hard` = false | V11 | 🏥 K5, ⚠️ (tắt cho đến khi khoa xác nhận cách căn chỉnh tháng 5 Chủ nhật) |
| B12 | **Tối thiểu 44 giờ mỗi tuần** (mặc định **bật**, mọi khoa, mọi lịch): mỗi người nội trú đạt `min_hours_per_week` = **44 giờ** trong mỗi tuần trọn Thứ 2 – Chủ nhật nằm hẳn trong kỳ (tuần lẻ đầu, cuối kỳ không xét). Giờ tính theo mục 2, gồm giờ nghỉ `P`, `NB`. Không xếp được thì máy chỉ đúng người và tuần thiếu giờ. Khoa đổi con số hoặc tắt ở "Điều kiện xếp lịch"; khi tắt, dưới mức chỉ là cảnh báo W6 | `hard_rules.min_week_hours_hard` = true, `hours_target.min_hours_per_week` = 44 | V12 | Con số 44 giờ **đã chốt** (27/11/2026). ⚠️ Tuần có ngày nghỉ không tính giờ (`M`, `L`, `B`, `KH`, `TL`, `O`) hoặc ngày lễ: **chưa có ngoại lệ** (mục 9) |

**B10, thay người theo cọc.** Mỗi tua D/N có 4 chỗ, mỗi chỗ ứng với một cọc. Ai trong tua nghỉ thì người khác vào thay đúng chỗ của người đó:

| Người nghỉ là | Ưu tiên (quy tắc nên có) | Nếu không được (vẫn hợp lệ) |
| :-- | :-- | :-- |
| Cọc 1 (Lead) | Lead khác | NV10 (người thay Lead). Không ai khác |
| Cọc 2 | Cọc 2 khác | Cọc 1 hoặc cọc 3 |
| Cọc 3 | Cọc 3 khác | Cọc 2 hoặc cọc 4, hoặc dự phòng OUT4-5 |
| Cọc 4 | Cọc 4 khác | Cọc 3, hoặc dự phòng OUT4-5 |

- Lead của tua khác vào thay chỗ cọc 2 thì chỉ chiếm chỗ đó; Lead của tua vẫn là người đứng đầu.
- Không thay dây chuyền: tua còn người cọc 3 thì chỗ cọc 3 do người đó giữ, không được đẩy người cọc 3 lên chỗ cọc 2 để người cọc 4 vào thay. Riêng NV10 lên đứng đầu tua thay Lead thì chỗ cọc 2 của NV10 được người khác thay.
- Dự phòng OUT4-5 chỉ thay chỗ cọc 3 hoặc 4.
- Chỉ áp dụng cho tua D và N; AD và CN không xét cọc.

**Sửa trên bảng lịch:** ô chữ đen (có sẵn trong file hoặc người dùng gõ) được ghim và giữ nguyên khi bấm Xếp lịch; ô chữ xanh do máy xếp được xếp lại. Ô người dùng xóa bằng "Xóa ô" được giữ trống khi xếp lại (V5 báo nếu bị điền); "Để máy xếp" xóa ô và để máy tự xếp ô đó. Mỗi lần sửa, validator kiểm tra lại toàn bộ lịch đang hiện.

### 4b. Quy tắc khoa đã làm rõ: trạng thái

Các quy tắc này lấy từ góp ý 18/11 🏥. Ngày 27/11 đã làm dạng **tùy chọn có nhãn giả định** ⚠️ (phần khoa chưa trả lời ở [`report/need_provide_more_constraint.md`](../report/need_provide_more_constraint.md) để mặc định an toàn hoặc tắt). Có câu trả lời thì sửa con số hoặc bật/tắt, không cần viết lại code.

| Mã | Quy tắc | Đã làm (27/11) | Còn thiếu / giả định |
| :-- | :-- | :-- | :-- |
| K5 | Giờ tháng **200–216**, tối thiểu 200 là bắt buộc | B11 / V11, bật ở "Điều kiện xếp lịch" (`hard_rules.min_hours_hard`). Máy báo đúng người không đạt khi không xếp được | Mặc định **tắt**. Chưa rõ cách căn chỉnh tháng có 5 Chủ nhật (câu 1.1, 1.2) |
| K6 | Ngày có **sự kiện phát sinh**: tối thiểu **4D + 4N**; bổ sung người giữa tháng mà vẫn thỏa các điều kiện. Giờ làm thừa cộng vào nghỉ bù tháng sau | Người xếp lịch nhập ngày sự kiện và số người D, N (B2, V1, B10). Kỳ Nháp: máy xếp đủ. Kỳ đã chốt: tab "Ngày sự kiện" ở "Điều chỉnh sau chốt" gợi ý người bổ sung. Giờ thừa tự vào sổ ghi nợ | Chưa rõ "4D + 4N" so với ngày thường (câu 4.1); ai được gọi trước (câu 4.2) |
| K8 | CN bị gọi thành N: tô BLUE, tính giờ như ca N, thống kê số lần | Tab "CN bị gọi vào trực" (kỳ đã chốt, hôm nay hoặc đã qua): ô thành N, tô xanh `00B0F0`, 12 giờ; V1, V6, V10 tính đúng; đếm ở Thống kê, sheet `Thong_ke`, trang của nhân viên. Đọc file: ô N tô xanh dương là CN bị gọi | Mã màu "BLUE" chưa chốt (câu 5.5) ⚠️ |
| K9 | **Sheet "ghi nợ"**: quỹ nghỉ bù riêng, cộng dồn; người thừa giờ được ưu tiên nghỉ bù; nợ năm X trả trước tháng 3 năm X+1 | Sổ giờ trang "Giờ thừa, nghỉ bù": thừa/thiếu = giờ tính − giờ NB − định mức (**sửa lỗi cũ**: trước đây ngày NB tính như ngày làm nên không trừ số dư); số dư đầu, điều chỉnh tay có lý do; báo quá hạn theo kiểu vào trước ra trước; sheet `Ghi_no` khi xuất Excel. Tùy chọn (tắt) "máy xếp ít giờ hơn cho người còn giờ thừa" (`ot_ledger`) | Chưa rõ trả bao nhiêu giờ (câu 2.2), xử lý khi quá hạn (câu 2.3); hạn đang giả định hết kỳ tháng 3 ⚠️ |
| K10 | **Nghỉ phép**: 12 ngày/năm, cộng thêm theo thâm niên; khi duyệt kiểm tra giờ và ngày phép còn lại; hạn ngày 10 | Phép năm = `leave_policy.annual_days` + thâm niên theo năm vào làm (trang "Nhân sự"); đã dùng = ô P trên lịch mọi kỳ + đơn P đã duyệt chưa có kỳ; hiện khi gửi và khi duyệt đơn; hạn gửi chỉnh được | Năm dương lịch, không cộng phép tồn, cứ đủ 5 năm +1 ngày ⚠️ (câu 6.1, 6.4) |
| K11 | **Ngày lễ**: tối thiểu 4D và 4N tính theo tháng; nghỉ bù sau ngày lễ | Người xếp lịch nhập ngày lễ của khoa (thêm vào ngày lễ đọc từ cột tô tím hồng): không tính vào định mức, cần 1 AD (B7); kỳ tạo sau và file tải về được tô cột | **Chưa làm** "4D, 4N tính theo tháng" và nghỉ bù sau lễ: chưa hiểu logic (câu 5.6–5.8, 7.3–7.4) |
| K12 | Người dùng **tự sửa các điều kiện** trên web | Trang "Điều kiện xếp lịch": số người mỗi ca, giờ, quy tắc khác, nguyện vọng, giờ thừa, nghỉ phép, ngày lễ, ngày sự kiện. Lưu trong CSDL cho riêng khoa | Chưa sửa được trọng số và mã ca trên web (sửa JSON) |

Đã làm trước 27/11: K1 (sau ca N chỉ cấm D, AD hôm sau; được N-N: B5, 22/11). Làm ngày 20/11 (Dũng), khớp với phần làm rõ 🏥: K2 (sau N chỉ nghỉ 1 ngày: bỏ phạt ngày nghỉ thứ 2 và cảnh báo W4), K3 (D-D-N được phép: bỏ phạt D rồi D và cảnh báo W3), K4 (Chủ nhật, ngày lễ tối thiểu 1 AD: B7), K7 (chia đều CN: `cn_spread`). Đã có, khoa xác nhận lại 🏥: mỗi ngày đúng 1 CN (B4), áp dụng mọi ngày.

---

## 5. Quy tắc nên có

Bộ xếp lịch cộng các mức phạt dưới đây và tìm lịch có tổng phạt nhỏ nhất. Trọng số lớn hơn thì ưu tiên cao hơn. Validator báo một số quy tắc này là **cảnh báo**, không phải lỗi.

| Quy tắc | Trọng số (`weights`) | Cảnh báo | Nguồn |
| :-- | :-- | :-- | :-- |
| Hạn chế gọi người dự phòng (phạt mỗi ca) | `reserve_shift` = 1000 | W5 | 📄 |
| Thay người khác cọc (cọc liền kề, NV10 thay Lead, dự phòng): phạt mỗi lần, để ưu tiên người cùng cọc | `tier_substitute` = 30 | – | 🏥 |
| Số người AD ngày thường gần mục tiêu (bảng dưới) | `ad_target_deviation` = 20 (mỗi người lệch) | W2 | ⚠️ |
| Cả nhóm trực cùng tua với Lead của nhóm | `group_mismatch` = 20 | – | 📄 |
| Thêm người AD ngày Chủ nhật, ngày lễ (ngoài 1 người bắt buộc): mức phạt chỉ đủ để máy thêm cho người đang dưới 200 giờ | `sunday_extra_ad` = 12 (mỗi người thêm) | – | 🏥 |
| Chia đều số ca N giữa các điều dưỡng nội trú (cao nhất − thấp nhất) | `night_spread` = 10 | – | 📋 R9 |
| Chia đều số ca **CN** (call N) | `cn_spread` = 10 | – | 🏥 (mức nhẹ) |
| Chia đều số Chủ nhật đi làm | `sunday_spread` = 10 | – | 📋 R9 |
| Người CN ưu tiên là người vừa trực N đêm trước | `cn_not_after_night` = 3 | – | 📄 |
| Tổng giờ gần định mức: phạt 1 điểm mỗi giờ lệch, thêm 1 điểm mỗi giờ ra ngoài **200–216 giờ**. Khi khoa bật "ưu tiên nghỉ bù" (`ot_ledger.solver_uses_balance`), người còn giờ thừa có mục tiêu thấp hơn định mức (tối đa `max_payback_hours` = 16, không dưới 200) | `hours_deviation_per_hour` = 1, `hours_target.min_hours`/`max_hours` | W1 (ngoài 200–216h; khi bật B11 thì dưới 200h là lỗi V11) | 🏥 (K5: xem B11) |
| Giờ mỗi tuần trọn trong khoảng khoa đặt (`min_hours_per_week`–`max_hours_per_week`). Phần tối thiểu 44 giờ là bắt buộc (B12); phần tối đa chỉ là quy tắc nên có, đang để trống | `weekly_hours_out` = 5 (mỗi giờ ra ngoài khoảng) | W6 (vượt tối đa; dưới tối thiểu khi tắt B12) | Đã chốt 27/11/2026 (44 giờ) |

**Đã bỏ (khoa góp ý 18/11):** nhịp D rồi N (W3) và "không trực D/N ngày nghỉ thứ 2 sau ca N" (W4) chỉ là mong muốn, không cảnh báo và không phạt nữa. Phần bắt buộc còn lại là B5 (sau N nghỉ hoặc CN).

**Mục tiêu số người AD mỗi ngày** (`ad_target`, ⚠️). Từ 19/11 chỉ đếm người có mặt làm AD (`count_codes` = AD), không đếm người nghỉ.

| Ngày | Mục tiêu | Khoảng chấp nhận (W2) |
| :-- | :-- | :-- |
| Thứ 2 – Thứ 6 | 12 | 10–14 |
| Thứ 7 | 10 | 9–14 |
| Chủ nhật, ngày lễ | tối thiểu 1 người nội trú (B7, bắt buộc) | không cảnh báo W2 |

**Nhịp D → N → nghỉ → nghỉ** (4 nhóm lệch nhau 1 ngày, như file mẫu) chỉ là **điểm xuất phát** cho máy khi lịch còn trống (gợi ý cho bộ giải), không phải quy tắc. Máy được tự do đổi nhịp để đạt các mục tiêu khác. Khoa (🏥) nói nhịp thường là D → N → nghỉ 1 ngày, và D-D-N được phép; không còn phạt nhịp nào.

**Thiết lập bộ xếp lịch** (`solver`): tối đa 20 giây (chỉnh trên màn hình 5–60 giây), 8 luồng, seed 1. Máy tìm một lịch đạt mọi quy tắc bắt buộc trước, rồi dùng thời gian còn lại để giảm tổng phạt; hết giờ thì trả lịch tốt nhất đã tìm được (trạng thái FEASIBLE).

---

## 6. Mô hình (cho người đọc code)

- Biến: `x[người, ngày, mã] ∈ {0, 1}` cho người nội trú và dự phòng, với mã thuộc {D, N, AD, CN} (dự phòng chỉ {D, N}). Mỗi ô có nhiều nhất một biến bằng 1; ô trống nghĩa là nghỉ.
- Cọc (B10): với mỗi ngày và tua D/N có biến `seat[người, ngày, tua, chỗ]` cho các chỗ người đó được ngồi (`seats_for`). Người đi tua thì ngồi đúng 1 chỗ; mỗi chỗ đúng 1 người; có người cọc k trong tua thì chỗ cọc k do người cọc k ngồi (không thay dây chuyền), trừ người thay Lead đang ngồi chỗ cọc 1.
- Quy tắc bắt buộc (mục 4) là ràng buộc CP-SAT. Quy tắc nên có (mục 5) là các số hạng phạt trong hàm mục tiêu cần nhỏ nhất.
- Khi vô nghiệm: kiểm tra nhanh trước (đếm người, ô đã điền sẵn mâu thuẫn), rồi chạy lại với biến "thiếu người" theo từng chỗ cọc, để chỉ ra ngày, tua và cọc nào không đủ người (`explain.py`).
- Validator không import code của bộ xếp lịch. Nó kiểm tra lại lịch bằng vòng lặp riêng (B10: thử mọi cách xếp chỗ của tối đa 4 người), nên bắt được cả lỗi của bộ xếp lịch lẫn lỗi khi người dùng sửa tay.
- Ngày sự kiện, ngày lễ khoa nhập và ô CN bị gọi đều nằm trong `Problem` (`Problem.need`, `is_holiday`, `called_in`), nên bộ xếp lịch, validator, phần giải thích và màn hình dùng chung một nguồn. Ngày sự kiện và ngày lễ lưu trong CSDL, được gộp vào bộ quy tắc của khoa (`events`, `hours_target.holidays`) khi mở lịch.

---

## 7. Cách đổi một điều kiện

| Muốn đổi | Sửa ở đâu |
| :-- | :-- |
| Một con số: số người mỗi tua, giờ của mã ca, định mức, khoảng giờ, mục tiêu AD, trọng số | Chỉ sửa JSON, rồi sửa bảng tương ứng trong file này |
| Thêm hoặc bỏ một quy tắc | Sửa cả `constraints.py` hoặc `objective.py`, **và** `validator.py`, thêm test, rồi sửa file này |
| Thêm khoa hoặc loại nhân sự mới | Tạo file JSON mới trong `rulesets/`, thêm một mục mới trong file này |

---

## 8. Điều kiện chung từ khoa và báo cáo tuần 2 (R1–R15)

Đây là các điều kiện nhóm thu được ban đầu, phần lớn nói về lịch bác sĩ. Cột cuối cho biết điều kiện đó áp dụng thế nào cho lịch điều dưỡng nội trú Khoa Sản.

| Mã | Điều kiện | Trạng thái | Với điều dưỡng nội trú Khoa Sản |
| :-- | :-- | :-- | :-- |
| R1 | Tối đa 44 giờ hành chính/tuần, chưa tính giờ trực | ✅ | Không dùng dạng trần tuần. "44h/48h" là loại hợp đồng, quy ra định mức tháng 192h/208h (mục 2). Từ 27/11/2026 có **sàn** 44 giờ mỗi tuần trọn, tính cả giờ trực (B12) |
| R2 | Không trực hai cuối tuần liên tiếp | ✅ | **Không áp dụng**: lịch thật của khoa có điều dưỡng làm các Chủ nhật liên tiếp. Có thể chỉ áp dụng cho bác sĩ (cần hỏi) |
| R3 | Độ dài ca linh động 8/12/14/16/24 giờ tùy khoa | ✅ | Khoa Sản dùng 8, 4, 12, 16 giờ (mục 2). Góp ý 18/11 🏥: 8/12/24, ca 16 h và 4 h tùy khoa. Cấu hình trong JSON |
| R4 | Không xếp trùng lịch công tác | ✅ | ⛔ Chưa có dữ liệu lịch công tác |
| R5 | Tôn trọng ngày nghỉ đã đăng ký | ✅ | B6 |
| R6 | Không xếp ca người đó không thể nhận | 📋 | Mới có: dự phòng chỉ D/N (B8), thay người theo cọc (B10). ⛔ Chưa có danh sách ca không nhận được theo từng người |
| R7 | Đủ số người mỗi ca | 📋 | B2, B4 |
| R8 | Không trùng ca | 📋 | B1 (một ô một mã) |
| R9 | Phân bổ đều ngày trực | 📋 | Chia đều ca N, ca CN và Chủ nhật (mục 5) |
| R10 | 140 giờ/người/tháng | 📋, chưa rõ | Thay bằng 200–216 giờ/tháng 🏥 (mục 2). Con số 140h có thể là của bác sĩ |
| R11 | Sau ca 24h hoặc ca đêm nghỉ ít nhất 24 giờ | ⚠️ cho bác sĩ | Điều dưỡng 🏥: sau ca 24 h nghỉ 16 giờ (⛔ chưa có ca 24 h trong lịch điều dưỡng); sau ca N nghỉ ban ngày hôm sau, được trực N đêm đó (B5) |
| R12 | Mỗi ca có ít nhất 1 bác sĩ trực chính có thẩm quyền ký | ⚠️ cho bác sĩ | Dạng tương ứng cho điều dưỡng: B3 (Lead hoặc NV10) và B10 (cọc) |
| R13 | Hai ca đêm cùng người cách nhau 3–4 ngày | ⚠️ cho bác sĩ | **Không áp dụng** cho điều dưỡng Khoa Sản: 2 ca N liên tiếp được phép 🏥 |
| R14 | Tổng giờ lệch không quá ±5% định mức | ⚠️ | Thay bằng khoảng 200–216h 🏥 |
| R15 | Ngoại lệ khi đổi ca | 📋, chưa có chi tiết | Quy trình đổi trực (19/11): nhân viên đề xuất, KHTH duyệt. Web cho sửa ô như Excel và kiểm tra lại toàn bộ quy tắc; chưa có ràng buộc riêng |

---

## 9. Chưa thống nhất hoặc chưa làm

1. **Giờ ngày lễ** 🏥: khoa hỏi lại phòng nhân sự 3 câu ở mục 2. Hiện ngày lễ không tính vào định mức.
2. **Giờ thừa, nghỉ bù cộng dồn ("ghi nợ")**: đã làm dạng giả định (K9, mục 4b). Còn chờ câu 2.2, 2.3.
3. **Đăng ký và duyệt nghỉ phép**: đã làm dạng giả định (K10). Bản ghi gốc viết "since year 5th, plus 1 day phép"; còn hỏi cộng một lần hay mỗi 5 năm (bật/tắt được trên màn hình).
4. **CN bị gọi vào thành N** 🏥: đã làm (K8). Còn hỏi mã màu "BLUE". 2 ca N liên tiếp được phép trong mọi trường hợp (B5).
5. **Ngày có sự kiện cần thêm người** (ví dụ phòng tổng thống): đã làm (K6), số người do khoa nhập. Còn hỏi ngày thường cần bao nhiêu người, ai được gọi trước.
6. **AD Chủ nhật** 🏥: đã làm (B7). Còn hỏi: "cuối tuần" có tính thứ Bảy không, người AD Chủ nhật lấy từ khối nào.
7. **Giờ tháng** 🏥: 200–216 giờ là quy tắc nên có; tối thiểu 200 giờ bắt buộc là tùy chọn B11 (mặc định tắt); chưa rõ cách căn chỉnh tháng có 5 Chủ nhật.
8. **Cho người dùng sửa điều kiện trên web** 🏥: đã làm phần lớn (K12). Trọng số và mã ca vẫn sửa trong JSON.
9. **Định mức của dòng hành chính** (HCT 192h, HC và OUT1-3 208h): ⛔ không kiểm tra, vì các dòng này giữ nguyên.
10. **Mục tiêu AD Thứ 7** (10 người, 9–14) và **số giờ của các mã nghỉ M, L, B, KH, TL, O**: giả định ⚠️.
11. **Màu ô:** file mẫu dùng màu cam cho ô của Lead; file Excel kết quả đang tô cam cho NV đứng thay Lead. Cần thống nhất.
12. **JSON và code chưa khớp hẳn:** `hard_rules.respect_leave` và `hours_target.contract_hours_per_week` không được code nào đọc. (Đã sửa 27/11: validator chỉ kiểm tra B5 khi bật `rest_after_N`.)
13. **Lịch bác sĩ, ngoại trú, dược sĩ:** chưa có cấu trúc file (mục 1).
14. **Ngoại lệ của B12 (44 giờ/tuần):** con số 44 giờ đã chốt, nhưng chưa quyết cách xử lý tuần có ngày nghỉ không tính giờ (nghỉ ốm, thai sản…: `M`, `L`, `B`, `KH`, `TL`, `O`) và tuần có ngày lễ. Hiện áp dụng đúng 44 giờ, nên người nghỉ dài ngày làm máy báo "không xếp được" (chỉ rõ người, tuần). Lịch xếp tay mẫu có nhiều tuần 36 giờ (3 ca 12 giờ), sẽ báo lỗi V12.

Câu hỏi cho khoa nằm ở [04_open_questions.md](04_open_questions.md) và [`report/need_provide_more_constraint.md`](../report/need_provide_more_constraint.md). Có câu trả lời thì cập nhật cột trạng thái ở mục 4, 5, 8 và JSON.
