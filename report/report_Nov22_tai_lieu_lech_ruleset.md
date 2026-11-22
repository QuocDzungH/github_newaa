# report Nov 22: tài liệu và ruleset chưa khớp nhau

- **Mốc thời gian:** report Nov 22 (22/11/2026). Ghi lại để Khôi sửa sau.
- **Trạng thái (22/11, sau khi merge PR #12):** mục 1–3 và mục 4.1 đã được sửa trong tài liệu (nhánh `docs/sync-pr12`). Ruleset JSON chỉ thêm ghi chú `rest_after_N_note`; các quy tắc chưa làm chỉ ghi trong `02_clinical_constraints.md` §4b (mục 4.2). Mục 4.3 (K1) đã làm: sau ca N được trực N hôm sau. Mục 5: câu 1, 2 và 4 đã có trả lời (xem mục 5); còn câu 3.
- **Bối cảnh:** trên nhánh PR #12 (`feature/lich-sua-truc-tiep`, commit `a8032af`), theo quyết định của Khôi ngày 22/11:
  - tài liệu giữ **đúng bản `main`** (`e09d48a`): `CLAUDE.md`, `plan_A/CONTEXT_COMPACTION.md`, `plan_A/docs/02_clinical_constraints.md`;
  - ruleset giữ **bản của Dũng** (`7d47222`): `plan_A/rulesets/khoa_san_dieu_duong.json`, vì code PR #12 cần các khóa trong đó (nếu dùng ruleset của `main`, 34/45 test lỗi với `KeyError`).
- **Hệ quả:** tài liệu mô tả ruleset và code **trước** PR #12. Nếu merge PR #12 lúc này, `main` có tài liệu mô tả sai code.
- **Số dòng** dưới đây là số dòng trong bản `main` `e09d48a`, cũng là bản trên nhánh PR #12.

## 1. Khóa trong ruleset JSON khác nhau

| Khóa | Tài liệu (`main`) mô tả | Ruleset đang dùng (Dũng) |
| :-- | :-- | :-- |
| `hours_target.tolerance` | 8 (208 ± 8 = 200–216 giờ) | Không có |
| `hours_target.monthly_min` / `monthly_max` | 200 / 216, "chưa được code đọc" | Không có |
| `hours_target.min_hours` / `max_hours` | Không nhắc | 200 / 216, code đọc (khoảng giờ cho phép, cảnh báo W1) |
| `hard_rules.no_inpatient_AD_on_sunday` | `true`: cấm AD Chủ nhật, ngày lễ (B7) | Không có |
| `hard_rules.inpatient_AD_on_sunday_holiday` | Không nhắc | 1: Chủ nhật, ngày lễ tối thiểu 1 AD nội trú (V7) |
| `hard_rules.tier_substitution` + mục `tiers` (`reserve_slots` = [3, 4]) | Không nhắc | Có: thay người theo cọc (V10) |
| `hard_rules.hc_leave_cover` + `staff_groups.hc_regex` | Không nhắc | Có: người hành chính nghỉ thì nội trú làm AD bù (V9) |
| `ad_target.count_codes` | AD và các mã nghỉ (P, M, L, B, KH, TL, O) | Chỉ `AD` (đếm người có mặt) |
| `ad_target.sunday` | 0 | 1 |
| `weights.shift_on_second_rest_day` (60), `ad_on_second_rest_day` (4), `d_not_followed_by_n` (40) | Có | Không có (bỏ phạt nhịp) |
| `weights.sunday_extra_ad` (12), `tier_substitute` (30), `cn_spread` (10) | Không nhắc | Có |
| `cho_sua_code` (K1–K12) | Có 12 mục, "nằm trong JSON" | **Không có** |

## 2. Quy tắc trong code PR #12 mà tài liệu chưa mô tả

| Quy tắc | Code | Tài liệu `main` |
| :-- | :-- | :-- |
| B7/V7: Chủ nhật và ngày lễ **tối thiểu 1** điều dưỡng nội trú làm AD | `constraints.py`, `validator.py` | Ghi ngược lại: cấm AD Chủ nhật (02 dòng 83; CONTEXT dòng 46) |
| B9/V9: người hành chính (HCT, HC) nghỉ thì nội trú có đủ người làm AD bù | `hc_leave_cover` | Không có. 02 mục 9 điểm 5 còn ghi "chưa có quy tắc riêng" |
| B10/V10: thay người theo cọc (cọc 1–4 theo vị trí dòng trong tua; cùng cọc hoặc cọc kề; cọc 1 chỉ Lead hoặc NV10; dự phòng chỉ cọc 3, 4; không thay dây chuyền) | `add_tier_seats`, `_tiers_fit` | Không có. Mục 3 (nhân sự) chưa có khái niệm cọc |
| Nghỉ sau ca N áp dụng qua ranh giới tháng (sheet `Thang_truoc`) | `Problem.history` | Không có |
| Ô người dùng đã xóa phải để trống khi xếp lại | `Problem.blocked`, V5 | Không có |
| Ngày lễ đọc từ cột tô tím hồng trong file Excel | `io_excel/reader.py` | Ghi "`holidays` để trống" |
| Chia đều số ca CN | `cn_spread` | Ghi là chưa có (K7) |
| Đã bỏ cảnh báo W3, W4 và phạt nhịp D→N, ngày nghỉ thứ 2 sau N | `validator.py`, `objective.py` | Vẫn mô tả W3, W4 và các trọng số đó |
| Validator có V1–V10 và W1, W2, W5 | `validator.RULES` | Ghi V1–V8, W1–W5 |

## 3. Từng tài liệu: chỗ cần sửa

### 3.1 `plan_A/docs/02_clinical_constraints.md`

| Dòng | Đang ghi | Thực tế (PR #12) |
| :-- | :-- | :-- |
| 5 | Mọi con số lấy từ JSON version 2 | Đúng version 2, nhưng là bản của Dũng: các con số ở mục 2, 4, 5 không còn khớp |
| 50, 52 | `monthly_min`, `monthly_max`; ±8 giờ (`tolerance`) | `min_hours`, `max_hours`; không còn `tolerance` |
| 64–68 (mục 3) | Không có cọc | Thêm bảng cọc 1–4 |
| 75–84 (mục 4) | Quy tắc bắt buộc B1–B8 | B1–B10; B5 qua ranh giới tháng; B7 đảo nghĩa; thêm B9, B10 |
| 83 | B7: cấm AD Chủ nhật, `no_inpatient_AD_on_sunday` | Tối thiểu 1 AD, `inpatient_AD_on_sunday_holiday` = 1 |
| 88–103 (mục 4b) | K1–K12 chưa làm, nằm trong `cho_sua_code` | K2, K3, K4, K7 đã làm; JSON không có `cho_sua_code` |
| 118, 119, 124 | Các trọng số phạt nhịp và cảnh báo W3, W4 | Đã bỏ |
| 126 | Phạt ngoài ±8 giờ, `tolerance` = 8 | Phạt ngoài 200–216 giờ (`min_hours`/`max_hours`) |
| 128 | Đếm AD gồm cả mã nghỉ | Chỉ đếm người có mặt làm AD |
| 134 | Chủ nhật: mục tiêu 0 AD | Tối thiểu 1 (bắt buộc), thêm người bị phạt `sunday_extra_ad` |
| 137 | Nhịp D-N-nghỉ-nghỉ là quy tắc nên có | Chỉ là gợi ý xuất phát cho solver |
| Bảng mục 5 | Thiếu `sunday_extra_ad`, `tier_substitute`, `cn_spread` | Có trong ruleset |
| 179 (R12) | Dạng tương ứng: B3 | B3 và B10 (cọc) |
| 185–201 (mục 9) | Điểm 1 (AD Chủ nhật chưa sửa), điểm 2 (±8 giờ), điểm 5 (chưa có AD bù), điểm 8 (validator, ngày lễ) | Điểm 1, 2, 5 đã làm; điểm 8 đổi (V7 đã đọc khóa `hard_rules`; ngày lễ W2 đã bỏ qua) |

### 3.2 `plan_A/CONTEXT_COMPACTION.md`

| Dòng | Đang ghi | Thực tế (PR #12) |
| :-- | :-- | :-- |
| 45 | Không có cọc | Có cọc 1–4 |
| 46 | Hard rules B1–B8, V1–V8, cấm AD Chủ nhật | B1–B10, V1–V10, Chủ nhật tối thiểu 1 AD |
| 47 | Soft rules W1–W5, ±8 giờ, nhịp D→N→off→off | W1, W2, W5; 200–216 giờ; nhịp chỉ là gợi ý |
| 48–54 | "Only `tolerance` is live", K1–K12 chưa có trong code | Không còn `tolerance`; K2, K3, K4, K7 đã làm |
| 66–68 | PR #11 là tính năng sửa lịch hiện tại | PR #12 thay tab "Sửa lịch, đổi ca" bằng bảng sửa như Excel; bỏ `app/editor.py`, `tests/test_edit.py`, form đổi ca 2 người, sheet `Thay_doi` |
| 69 | Nhánh `docs/roster-rules` đang làm | Đã merge (PR #13); PR #12 đang chờ merge |
| 70 | 25 test, khoảng 30 giây | 45 test, khoảng 1 phút |
| 75 | Kiểm thử `st.data_editor`, bước 4.11–4.15 | Bước 4 của hướng dẫn đã viết lại cho bảng mới |
| Mục 5 | Không có tạo lịch tháng sau, sheet `Thang_truoc`, nền trắng, bảng sửa như Excel | Có trong PR #12 |
| 127 | Làm K1–K4, rồi K5–K7 | Chỉ còn K1, K5, K6, K8–K12 |

### 3.3 `CLAUDE.md`

| Dòng | Đang ghi | Thực tế (PR #12) |
| :-- | :-- | :-- |
| 51 | Nurse rules B1–B8 | B1–B10 |
| 93 | 25 test, khoảng 30 giây | 45 test, khoảng 1 phút |
| 105 | Danh sách code không có `app/grid/`, `roster_core/period.py`, `io_excel/template.py`, `tests/test_service.py`; còn `app/editor.py` | Đúng theo PR #12 |
| 155 | Mức lệch ±8 giờ; Chủ nhật 0 AD; 2 ca N liên tiếp bị cấm và D rồi D bị phạt | 200–216 giờ; Chủ nhật tối thiểu 1 AD; D rồi D không còn bị phạt (2 ca N liên tiếp vẫn bị cấm) |
| 170 | Ruleset v2 với `tolerance` 8, K1–K12 trong `cho_sua_code` | Ruleset của Dũng, không có `cho_sua_code` |
| Status | Không có mục 19/11–20/11 của Dũng (PR #12: bảng sửa như Excel, V9, tạo lịch tháng sau, quy tắc 20/11, 45 test) | Có trong bản `CLAUDE.md` trên nhánh của Dũng trước khi gộp (`7d47222`) |

## 4. Chỗ khác cần sửa

1. **Đường dẫn hỏng:** `plan_A/docs/04_open_questions.md` (bản của Dũng) trỏ tới `góp ý về các điều kiện.txt` trong `plan_A/docs/`. File đã chuyển sang `report/` ngày 21/11.
2. **Ruleset không có `cho_sua_code`:** nếu vẫn muốn theo dõi các quy tắc chưa làm trong JSON, thêm lại mục này với K1, K5, K6, K8–K12. Nếu không, xóa các câu "nằm trong `cho_sua_code`" khỏi tài liệu.
3. **Quy tắc khoa đã làm rõ nhưng code vẫn chưa làm (K1):** sau ca N chỉ cần nghỉ ban ngày, được trực N đêm hôm sau. Code PR #12 vẫn cấm N hôm sau (B5, V3).

## 5. Cần hỏi trước khi sửa

1. ~~Góp ý "20/11" trong PR #12 và góp ý 18/11 là một buổi hay hai buổi?~~ **Trả lời (Khôi, 22/11): cùng một buổi, ngày 18/11.**
2. ~~Phép thâm niên: năm thứ 5 hay năm thứ 10?~~ **Trả lời (Khôi, 22/11): từ năm thứ 5.**
3. V9 (nội trú làm AD bù khi người hành chính nghỉ) và "ngày lễ tối thiểu 1 AD" chưa có trong góp ý của khoa nhưng đã là quy tắc bắt buộc. Giữ là bắt buộc hay hạ thành quy tắc nên có?
4. ~~Có làm lại form đổi ca 2 người và sheet `Thay_doi` (PR #11) trên bảng mới không?~~ **Trả lời (Khôi, 22/11): không làm lại.**

## 6. Thứ tự sửa đề xuất

1. Trả lời các câu ở mục 5.
2. Sửa `02_clinical_constraints.md` theo mục 1–3.2 (file chuẩn cho điều kiện), rồi `CONTEXT_COMPACTION.md`, rồi `CLAUDE.md`.
3. Sửa đường dẫn trong `04_open_questions.md`; quyết định giữ hay bỏ `cho_sua_code`.
4. ~~Làm K1 trong solver và validator, thêm test.~~ Đã làm 22/11.
