# Hướng dẫn cài đặt và kiểm thử demo xếp lịch điều dưỡng

> **Dành cho:** thành viên nhóm SC-04 (đã có kiến thức nền về IT, AI) kiểm thử bản demo trên máy cá nhân.
> **Cập nhật:** 19/11/2026 (thêm `app\setup.bat`, cách tải ZIP, tránh OneDrive).
> **Thời gian:** cài đặt khoảng 15 phút, kiểm thử khoảng 30 phút.
> **Đã chạy thử trên:** Ubuntu, Python 3.14. **Chưa chạy thử trên Windows.** Nếu gặp lỗi trên Windows, ghi lại theo mục 6.

Demo xếp lịch trực cho điều dưỡng nội trú Khoa Sản theo file mẫu của khoa. Nhịp mong muốn là D → N → nghỉ → nghỉ theo nhóm. Demo chạy hoàn toàn trên máy của bạn, không gửi dữ liệu ra ngoài.

## 0. Quy định dữ liệu: đọc trước

- **Chỉ dùng dữ liệu giả lập.** Đó là các file trong `data/synthetic/` hoặc file tải từ nút "Tải file mẫu giả lập" trên màn hình.
- **Không đưa file lịch thật của khoa vào công cụ**, kể cả file đã mã hóa tên. Trong tuần 1–3, chương trình chỉ cho dùng dữ liệu giả lập.
- Không chụp ảnh màn hình có dữ liệu thật. Không gửi file lịch thật qua Zalo, Drive hay công cụ AI.
- Khi báo lỗi (mục 6), chỉ đính kèm file giả lập.

---

## 1. Cài đặt trên Windows 10/11

### 1.1. Cài Python (làm một lần)

> **Đã có Python 3.11+?** Bỏ qua mục này, chuyển thẳng tới [1.2. Lấy code](#12-lấy-code).

1. Cài **Python 3.12 trở lên** từ <https://www.python.org/downloads/windows/>, nhớ tích "Add python.exe to PATH".
2. Kiểm tra trong PowerShell: `py --version`. Nếu gõ `python` mà Windows mở Microsoft Store, xem mục 5.

Không bắt buộc cài Git: có thể tải code dạng ZIP (cách A bên dưới).

### 1.2. Lấy code

> **Không lưu code trong `Documents` hay `Desktop`.** Trên Windows 11 hai thư mục này thường được OneDrive đồng bộ lên cloud: `.venv` dễ hỏng, và đồng bộ dữ liệu lên cloud cá nhân trái quy định của chương trình. Dùng `C:\SC04`.

Repo là **private**. Trước tiên, mở email mời từ GitHub và bấm **Accept**. Chưa có lời mời thì hỏi Khôi.

**Cách A, không cần Git:** đăng nhập GitHub trên trình duyệt, mở trang repo của nhóm, bấm **Code → Download ZIP**. Giải nén vào `C:\SC04`, được thư mục `C:\SC04\SC-04-main`. Muốn lấy bản mới thì tải ZIP lại.

**Cách B, dùng Git** (cài từ <https://git-scm.com/download/win> với tùy chọn mặc định). Khi Git hỏi, đăng nhập GitHub trong cửa sổ trình duyệt hiện ra:

```powershell
mkdir C:\SC04 -Force; cd C:\SC04
git clone <địa chỉ repo của nhóm>
cd SC-04
```

Nếu đã clone từ trước: `git switch main`, rồi `git pull`.

### 1.3. Cài đặt bằng một lần bấm

Trong thư mục `app`, **bấm đúp `setup.bat`**, hoặc chạy `app\setup.bat` trong PowerShell từ thư mục gốc của repo. Script sẽ:

1. Cảnh báo nếu thư mục nằm trong OneDrive.
2. Tìm Python 3.11+ (thử `py -3` trước, rồi `python`).
3. Tạo `.venv` và cài thư viện (lần đầu mất vài phút). Nếu `.venv` cũ bị hỏng, script tạo lại.
4. Sinh 3 file giả lập vào `data\synthetic\`.

Kết quả mong đợi: cửa sổ in `XONG.` Nếu in `CAI DAT CHUA XONG`, copy nguyên văn thông báo lỗi phía trên và gửi theo mục 6.

<details>
<summary>Cài bằng tay (nếu không dùng được setup.bat)</summary>

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
foreach ($s in "binh_thuong","thieu_nguoi","lich_tu_xep") {
  .venv\Scripts\python.exe -m synthetic.generator --scenario $s -o data\synthetic\vao_$s.xlsx
}
```

Hướng dẫn gọi thẳng `.venv\Scripts\python.exe` nên không cần activate (tránh lỗi ExecutionPolicy của PowerShell).

</details>

Chuyển sang **mục 3** để kiểm thử.

---

## 2. Cài đặt trên Ubuntu (22.04 / 24.04/ 26.04 LTS)

### 2.1. Cài Python và Git (làm một lần)

> **Đã có Python 3.11+ (kèm `python3-venv`) và Git?** Bỏ qua mục này, chuyển thẳng tới [2.2. Lấy code](#22-lấy-code).

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
python3 --version      # cần 3.11 trở lên
```

### 2.2. Lấy code

> **Đã clone repo rồi?** Chạy `git switch main && git pull` trong thư mục repo, rồi chuyển tới [2.3](#23-tạo-môi-trường-và-cài-thư-viện).

```bash
cd ~
git clone <địa chỉ repo của nhóm>
cd SC-04
```

Repo là private: xác thực bằng Personal Access Token, SSH key hoặc `gh auth login`.

### 2.3. Tạo môi trường và cài thư viện

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

### 2.4. Sinh file dữ liệu giả lập

```bash
for s in binh_thuong thieu_nguoi lich_tu_xep; do
  .venv/bin/python -m synthetic.generator --scenario $s -o data/synthetic/vao_$s.xlsx
done
```

---

## 2b. Chạy bằng Docker (không cần cài Python)

Dùng khi máy có Docker Desktop (Windows, macOS) hoặc Docker Engine (Ubuntu). Cách này cũng tránh được lỗi Windows **Smart App Control** chặn thư viện OR-Tools (`WinError 4551`).

Trong thư mục gốc của repo:

```powershell
docker compose up -d --build
```

Lần đầu mất vài phút để tải thư viện. Sau đó mở <http://127.0.0.1:8501>. Lần mở đầu tiên, app tạo dữ liệu giả lập (xếp sẵn 2 kỳ lịch), mất khoảng 20 giây.

- **Dùng thử nhanh:** màn hình đăng nhập có khung "Dùng thử bản demo" với 2 vai trò.
  - **Xếp lịch:** bấm "Vào với vai trò xếp lịch" (tài khoản `xeplich.demo`, xếp được mọi lịch). Sau đó chọn khoa, rồi chọn lịch Điều dưỡng hoặc Bác sĩ (Khoa Dược: Dược sĩ).
  - **Nhân viên y tế:** bấm một người (NV3, NV6, NV9, NV12 điều dưỡng; BS3 bác sĩ, đều ở Khoa Sản) để vào thẳng "Lịch của tôi".
  - Nút nhỏ "Đăng nhập quản trị (demo)" ở dưới.
- **Tài khoản giả lập khác**, mật khẩu `demo`, gõ tên vào ô đăng nhập:
  - `ddt.demo`: Điều dưỡng trưởng Khoa Sản; xem Khoa Nhi, Khoa Dược.
  - `ddk.demo`: Điều dưỡng trưởng khối; Nội, Ngoại, Hồi sức tích cực, Cấp cứu, Khám bệnh.
  - `tk.demo`: Trưởng khoa Sản.
  - `bs.demo`: Bác sĩ trưởng; Khoa Sản, Khoa Nội, Khoa Khám bệnh.
  - `ds.demo`: Trưởng khoa Dược.
  - `admin.demo`: quản trị.
- **Khoa giả lập:** Sản, Nhi, Nội tổng hợp, Ngoại tổng hợp, Hồi sức tích cực, Cấp cứu, Khám bệnh (mỗi khoa có lịch Điều dưỡng và lịch Bác sĩ), Dược (lịch Dược sĩ).
- **Quy tắc bắt buộc mới:** mỗi người nội trú tối thiểu 44 giờ trong mỗi tuần trọn Thứ 2 – Chủ nhật của kỳ (lỗi V12). Khoa chỉnh con số hoặc tắt ở trang "Điều kiện xếp lịch". Tuần có ngày nghỉ không tính giờ chưa có ngoại lệ.
- **Chỉ mở trên máy này:** cổng chỉ gắn vào 127.0.0.1, máy khác trong mạng không vào được.
- **Dữ liệu** (lịch, yêu cầu, tài khoản) lưu trong volume Docker `sc04-data`, còn nguyên khi tắt/bật lại. Quản trị tải file sao lưu ở trang **Sao lưu dữ liệu**.
- Tải lại trang (F5) không bị đăng xuất (phiên giữ 8 giờ). Bấm **Đăng xuất** khi dùng chung máy.
- Buổi thử với người dùng: chạy với `SC04_HIDE_DEMO_LOGIN=1` (Docker: thêm `environment: [SC04_HIDE_DEMO_LOGIN=1]` cho service `app`) để ẩn nút đăng nhập nhanh.

| Việc | Lệnh |
| :-- | :-- |
| Dừng app (giữ dữ liệu) | `docker compose down` |
| Xóa dữ liệu demo, tạo lại từ đầu | `docker compose down -v` rồi `docker compose up -d` |
| Xem log khi gặp lỗi | `docker compose logs --tail 50` |
| Cập nhật sau khi lấy code mới | `docker compose up -d --build` |

### Mở cho máy khác trong mạng nội bộ (buổi thử với người dùng)

Dùng khi người thử ngồi máy khác nhưng cùng mạng (cùng Wi-Fi hoặc mạng LAN của phòng). Không đưa code hay dữ liệu lên dịch vụ ngoài.

```powershell
docker compose -f docker-compose.yml -f docker-compose.lan.yml up -d --build
```

1. Xem IP của máy đang chạy app: gõ `ipconfig`, lấy dòng **IPv4 Address** của Wi-Fi hoặc Ethernet (ví dụ `192.168.1.20`).
2. Máy khác mở `http://<IP đó>:8501`.
3. Nếu máy khác không vào được: Windows Firewall đang chặn. Lần đầu Windows hỏi thì chọn **Private networks**. Không mở cho Public networks.
4. Xong buổi thử, quay về chế độ chỉ mở trên máy này: `docker compose up -d`.

- Tài khoản demo dùng chung mật khẩu dễ đoán, nên **chỉ bật trên mạng tin cậy và tắt ngay sau buổi thử**. Không bật trên Wi-Fi công cộng.
- IP thay đổi khi đổi mạng: kiểm tra lại `ipconfig` mỗi lần.
- Đưa lên cloud để có link công khai (Streamlit Cloud, Render…) hoặc cài lên máy chủ bệnh viện: **cần Owner duyệt trước**, theo mục Lưu ý bảo mật trong README.

---

## 3. Kiểm thử từng bước

Ghi kết quả từng bước vào bảng ở **mục 4**. Các lệnh bên dưới viết theo dạng Ubuntu. Trên Windows, thay `.venv/bin/python` bằng `.venv\Scripts\python.exe` và đổi `/` thành `\` trong đường dẫn.

### Bước 1. Test tự động

```bash
.venv/bin/python -m pytest -q
```

**Mong đợi:** dòng cuối là `98 passed`. Mất khoảng 4–5 phút. Nếu Windows báo `PermissionError` ở thư mục `pytest-of-...`, chạy thêm `--basetemp .pytest_tmp`.

### Bước 2. Chạy bằng dòng lệnh (3 kịch bản)

**2a. Xếp lịch bình thường**

```bash
.venv/bin/python -m cli.xep_lich data/synthetic/vao_binh_thuong.xlsx -o data/synthetic/ket_qua_binh_thuong.xlsx
```

Mong đợi:

- Dòng đầu là `[FEASIBLE]` hoặc `[OPTIMAL]`.
- Có dòng `Validator độc lập: đạt 11/11 quy tắc bắt buộc`.
- Máy chạy khoảng 20 giây.

**2b. Thiếu người**

```bash
.venv/bin/python -m cli.xep_lich data/synthetic/vao_thieu_nguoi.xlsx -o data/synthetic/ket_qua_thieu_nguoi.xlsx
```

Mong đợi:

- Dòng đầu là `[INFEASIBLE]`.
- Có lý do: `ngày 11/12 (T.6): chỉ còn 0 người đứng đầu tua được ...`.

**2c. Kiểm tra lịch đã xếp tay**

```bash
.venv/bin/python -m cli.xep_lich data/synthetic/vao_lich_tu_xep.xlsx --kiem-tra -o data/synthetic/ket_qua_kiem_tra.xlsx
```

Mong đợi:

- Dòng đầu là `[KIEM_TRA_LOI]`, và có dòng `đạt 6/10 quy tắc bắt buộc`.
- Liệt kê đủ 4 loại lỗi đã cài sẵn:
  1. Tua thiếu người.
  2. Tua thiếu Lead (ngày 01/12).
  3. NV2 trực N rồi hôm sau trực D (ngày 04/12).
  4. Chủ nhật 29/11 không có điều dưỡng nội trú nào làm AD (Chủ nhật, ngày lễ cần tối thiểu 1 người).

### Bước 3. Mở file kết quả trong Excel

Mở `data/synthetic/ket_qua_binh_thuong.xlsx` và kiểm tra:

- [ ] Sheet `Tháng 12` giữ đúng bố cục file mẫu của khoa: khối Phòng khám/hành chính, Nội trú, Bên ngoài; cột ngày; cột tổng giờ.
- [ ] Mỗi ngày có đúng 4 người D và 4 người N. Xem dòng tổng `D`, `N` cuối bảng.
- [ ] Người nội trú phần lớn đi cùng nhóm với Lead của mình; khi có người nghỉ, người vào thay cùng cọc hoặc lệch 1 cọc (rê chuột vào mã nhân viên trên màn hình để xem cọc). Nhịp D, N, nghỉ, nghỉ không còn là quy tắc.
- [ ] Mỗi Chủ nhật có ít nhất 1 người nội trú làm AD; số ca CN của mỗi người chênh nhau không quá 1–2.
- [ ] Màu như file mẫu: cả cột Chủ nhật xanh lá, ô P tím, ô CN xanh dương, ô AD của khối nội trú xanh nhạt. Gõ `P` vào một ô bất kỳ trong Excel: ô tự đổi sang tím (màu theo quy tắc định dạng có điều kiện, không tô cứng).
- [ ] Ngày HC5 nghỉ (12/12, 14/12): khối nội trú có ít nhất 1 người làm AD bù.
- [ ] Sheet `Kiem_tra` ghi "Quy tắc bắt buộc đạt: 11/11" và dòng "Lịch này là bản NHÁP…".
- [ ] Sheet `Thong_ke` có tổng giờ, ca N, ca CN và số Chủ nhật đi làm của từng người.

Đóng Excel trước khi chạy lại lệnh ở bước 2. Excel đang mở file thì công cụ không ghi đè được.

### Bước 4. Màn hình web

Mở màn hình:

- **Ubuntu:** `./app/run.sh`
- **Windows:** `app\run.bat`

Sau đó mở trình duyệt vào **<http://127.0.0.1:8501>**. Màn hình nền trắng. Để tắt màn hình, quay lại cửa sổ lệnh và bấm `Ctrl + C`.

Các nút chính nằm trên cùng, luôn hiện: **▶️ Xếp lịch giúp tôi**, **⬇️ Tải file Excel**, **➕ Tạo lịch Tháng …**, **↩ Quay lại lịch …**. Ô mở file Excel nằm ngay dưới (bấm để mở ra).

Bảng lịch trên màn hình dùng như Excel: bấm chọn ô rồi gõ mã ca (`AD`, `D`, `N`, `CN`, `P`…) và Enter; kéo chuột hoặc giữ Shift để chọn nhiều ô; bấm tiêu đề ngày để chọn cả cột, bấm mã nhân viên để chọn cả dòng (Ctrl+Space / Shift+Space); kéo ô vuông nhỏ ở góc vùng chọn để điền tiếp; Delete để xóa; Ctrl+Z / Ctrl+Y hoàn tác, làm lại; Ctrl+X / Ctrl+C / Ctrl+V để cắt, chép, dán (dán được từ Excel; dán 1 ô vào vùng chọn thì điền cả vùng); tô màu ghi chú bằng các màu cố định trên thanh công cụ. Chữ xanh dương là ô máy xếp, chữ đen là ô có sẵn hoặc bạn nhập (giữ nguyên khi xếp lại).

| # | Thao tác | Mong đợi |
| :-- | :-- | :-- |
| 4.1 | Mở trang khi chưa mở lịch | Tiêu đề "Xếp lịch trực điều dưỡng – Khoa Sản"; thanh nút trên cùng (Xếp lịch và Tải file Excel bị mờ vì chưa có lịch); ô thông báo "Chưa có lịch"; nút **➕ Tạo lịch Tháng …** ghi tên tháng sau |
| 4.2 | Thanh bên: chọn kịch bản "Bình thường", bấm **📂 Mở kịch bản này** | Hiện bảng lịch tháng 12: đủ 3 khối Phòng khám/hành chính (HCT, HC), Nội trú, Bên ngoài (OUT1–OUT5); màu như file mẫu (cả cột Chủ nhật xanh lá, ô P tím, dòng ngăn khối xanh đậm) |
| 4.3 | Bấm một ô trống của NV3, gõ `p` rồi Enter. Sau đó gõ `xx` vào ô khác | Ô hiện `P` và tô tím ngay; cột "Tổng số giờ" của NV3 tăng 8h. Mã `XX` bị từ chối, có dòng báo đỏ |
| 4.4 | Bấm **▶️ Xếp lịch giúp tôi** | Sau khoảng 20 giây: ô xanh "Đã xếp xong … đạt 11/11 quy tắc bắt buộc"; ô `P` vừa gõ giữ nguyên; dòng D, N cuối bảng đều 4; mỗi cột Chủ nhật có ít nhất 1 ô AD (xanh lá nhạt) ở khối nội trú |
| 4.5 | Xem 2 ngày HC5 nghỉ (12/12, 14/12) | Mỗi ngày có ít nhất 1 người nội trú làm AD bù |
| 4.6 | Gõ `D` vào ô ngay sau một ca N của ai đó | Ô có góc đỏ, rê chuột thấy lỗi "Sau ca N…"; chỉ số giảm (ví dụ 8/10); tab **✅ Kiểm tra quy tắc** liệt kê lỗi. Bấm Ctrl+Z: lỗi mất |
| 4.7 | Bấm **⬇️ Tải file Excel** | Tải về file đúng mẫu, có cả phần vừa sửa và 2 sheet Kiem_tra, Thong_ke (như bước 3) |
| 4.8 | Bấm **➕ Tạo lịch Tháng 1/2027** | Lịch 26/12–25/01 (31 ngày): dòng hành chính đã điền AD, 1/2 theo tuần, dòng nội trú trống, 2 cột xám "tháng trước". Có nút "↩ Quay lại lịch Tháng 12/2026" |
| 4.9 | Ở lịch tháng 1, bấm **▶️ Xếp lịch giúp tôi** | Đạt 11/11; người trực N ngày 25/12 không đi làm ngày 26/12 (để trống hoặc CN) |
| 4.10 | Thanh bên: chọn "Thiếu người", mở, xếp lịch | Ô đỏ "Không xếp được lịch", có lý do theo ngày 11/12; bảng giữ nguyên |
| 4.11 | Thanh bên: chọn "Lịch đã xếp tay, có lỗi", mở | Chỉ số "6/10"; ô lỗi có góc đỏ; tab Kiểm tra liệt kê 4 loại lỗi như bước 2c |
| 4.12 | **Dữ liệu sai:** mở file mẫu "Bình thường" trong Excel, gõ `XX` vào một ô trống của NV3, lưu, rồi tải lên | Ô đỏ "Dữ liệu đầu vào không hợp lệ", chỉ đúng ô và mã `XX` |
| 4.13 | **Thao tác như Excel:** bấm tiêu đề ngày 29 (chọn cả cột), Shift+bấm ngày 02 (chọn nhiều cột); bấm mã `NV1` (chọn cả dòng); gõ `D` và `N` vào 2 ô liền nhau, chọn 2 ô đó rồi kéo ô vuông nhỏ ở góc sang phải 4 ô; chép một ô `P`, chọn vùng 2×2, Ctrl+V | Dòng trạng thái ghi "cả cột ngày …", "cả dòng NV1 (cọc 2)"; kéo điền ra D, N, D, N…; dán 1 ô điền cả 4 ô. Ctrl+Z hoàn tác từng bước |
| 4.14 | **Ngày lễ:** mở file mẫu "Bình thường" trong Excel, tô tím hồng cả cột ngày 02/12 (ví dụ màu `E59EDD`), lưu, tải lên rồi xếp lịch | Dòng chú thích "Ngày lễ (cột tô tím hồng trong file): 02/12"; tiêu đề cột 02 tím hồng; sau khi xếp, ngày 02/12 có ít nhất 1 người nội trú làm AD; tải file Excel về thì cột vẫn tím hồng |
| 4.15 | **Nguyện vọng ca:** đăng nhập nhanh "NV3 · Điều dưỡng" → Yêu cầu của tôi → tab **Nguyện vọng ca**, chọn kỳ Nháp, gửi "Muốn nghỉ" cho một ngày. Đăng xuất, đăng nhập `ddt.demo` → Chọn khoa: Khoa Sản → Vào lịch Điều dưỡng → Các kỳ lịch → mở kỳ Nháp → **Xếp lịch giúp tôi** | Nhân viên thấy "Đã gửi 1/6", trạng thái "Chờ xếp lịch"; gửi quá 6 hoặc gửi cho kỳ đã chốt thì báo lỗi rõ ràng. Người xếp lịch thấy khung "Nguyện vọng ca của nhân viên: đáp ứng x/y"; sau khi xếp, ngày đó NV3 không có ca (trừ khi quy tắc bắt buộc không cho) |
| 4.16 | **Chọn khoa rồi chọn lịch:** bấm **Vào với vai trò xếp lịch** → **Chọn khoa** ở thẻ Khoa Sản. Quay lại, chọn Khoa Dược. Đăng nhập `ddk.demo`, chọn Khoa Khám bệnh | Bước 1/2 liệt kê 8 khoa, tên không còn chữ "(giả lập)". Bước 2/2 của Khoa Sản hiện 2 thẻ **Điều dưỡng** (trái) và **Bác sĩ**; "Vào lịch Bác sĩ" mở lịch bác sĩ (mã LeadBS, BS), thanh bên ghi "Khoa Sản · lịch Bác sĩ" và có nút **Đổi lịch**. Khoa Dược chỉ có thẻ **Dược sĩ**. Với `ddk.demo`, Khoa Khám bệnh: Điều dưỡng bấm được, Bác sĩ hiện mờ "Chưa có quyền" |
| 4.17 | **Tối thiểu 44 giờ mỗi tuần:** mở kỳ Nháp Khoa Sản, **Xếp lịch giúp tôi**; sau đó gõ `M` cho một người cả một tuần T2–CN rồi xếp lại | Lần đầu: đạt 11/11 quy tắc, không ai dưới 44h trong tuần trọn. Lần sau: máy báo không xếp được và chỉ đúng người, tuần đó ("xếp kín … cũng chỉ được … giờ, cần tối thiểu 44 giờ"). Ở trang **Điều kiện xếp lịch**, tắt "Giờ tối thiểu mỗi tuần là bắt buộc" thì xếp được, chỉ còn cảnh báo W6 |
| 4.17 | **Điều kiện xếp lịch:** vào lịch Điều dưỡng Khoa Sản → menu **Điều kiện xếp lịch**, đặt "Giờ tối thiểu mỗi tuần" = 48, Lưu; mở kỳ Nháp, Xếp lịch | Thông báo "đang chỉnh 1 điều kiện"; thanh bên ghi "khoa chỉnh 1 điều kiện"; sau khi xếp có cảnh báo W6 cho người dưới 48h/tuần. Đặt tối thiểu > tối đa thì báo lỗi. "Khôi phục toàn bộ về bộ gốc" đưa về như cũ |
| 4.18 | **Nghỉ đột xuất / đổi trực:** Điều chỉnh sau chốt → tab **Nghỉ đột xuất / đổi trực** → "Hai nhân viên đổi trực cho nhau", chọn người A, ca của A, người B | Danh sách người B chỉ gồm người rảnh hoặc làm AD hôm đó; hiện **Bảng nhân viên đổi trực** (ai, ngày, ca trước/sau, giờ kỳ này trước → sau) và phần xem trước trước khi áp dụng |
| 4.19 | **Giữ đăng nhập:** đăng nhập, mở một trang bất kỳ, bấm F5. Sau đó bấm Đăng xuất rồi F5 | Lần đầu vẫn đăng nhập, vào lại đúng khoa. Sau khi đăng xuất, F5 ra trang đăng nhập |
| 4.20 | **Đổi mật khẩu:** menu **Tài khoản của tôi**, đổi mật khẩu (thử mật khẩu ngắn, mật khẩu chứa tên đăng nhập) | Mật khẩu yếu bị từ chối, có câu nói rõ lý do. Đổi xong, đăng nhập bằng mật khẩu cũ bị từ chối. Sai 5 lần: khóa 15 phút |
| 4.21 | **Hai người cùng sửa:** mở 2 trình duyệt (hoặc 1 cửa sổ ẩn danh), đăng nhập "Điều dưỡng trưởng" và "Trưởng khoa Sản", cùng mở kỳ Nháp. Bên A sửa vài ô rồi Lưu nháp; bên B sửa ô khác rồi Lưu nháp | Bên B thấy cảnh báo "Kỳ này vừa được … lưu lúc …", các ô B đang sửa vẫn còn; ô cả hai cùng sửa được liệt kê. B bấm Lưu nháp lần nữa: lưu được, thay đổi của A vẫn còn |
| 4.22 | **Nhân sự:** menu **Nhân sự**, kỳ Nháp → tab "Thêm người", loại "Nội trú · thành viên tua", mã gợi ý NV13, thêm sau NV12. Rồi tab "Sửa một người": ↑ ↓, đổi chức danh, nhập năm vào làm, bỏ NV13 | NV13 vào tua 4, cọc 5; lịch của người khác giữ nguyên; mã sai loại (vd. XYZ1) bị từ chối, có gợi ý mã đúng. Kỳ đã chốt không sửa được. Tạo kỳ mới thì kỳ đó có danh sách mới |
| 4.23 | **Ngày lễ, ngày sự kiện:** **Điều kiện xếp lịch** → thêm một ngày lễ và một ngày sự kiện 5D + 5N trong kỳ Nháp; mở kỳ Nháp, Xếp lịch. Thêm ngày sự kiện cho một ngày sắp tới của kỳ đã chốt → **Điều chỉnh sau chốt** → tab **Ngày sự kiện** | Kỳ Nháp: cột ngày lễ tô tím hồng, định mức giảm 8 giờ; ngày sự kiện có đúng 5 người mỗi tua, đạt mọi quy tắc. Kỳ đã chốt: tab báo thiếu người, gợi ý người bổ sung; áp dụng xong hết lỗi V1 |
| 4.24 | **CN bị gọi vào:** **Điều chỉnh sau chốt** → tab **CN bị gọi vào trực**, chọn hôm nay, bấm ghi nhận | Ô CN thành N, có viền xanh trên bảng; vẫn đủ 1 CN và 4 N của tua (không báo lỗi V1, V6); tab Thống kê có cột "CN bị gọi vào"; tải Excel thấy ô N tô xanh; "Bỏ ghi nhận" đưa về CN |
| 4.25 | **Giờ thừa, nghỉ bù:** trang **Giờ thừa, nghỉ bù**: nhập số dư đầu cho một người, thêm điều chỉnh tay (thử bỏ trống lý do); bật "Tính cả kỳ Nháp". Tải Excel một kỳ | Số dư các kỳ đổi theo; thiếu lý do thì bị từ chối; file Excel có sheet `Ghi_no`. Đổi một ngày P thành NB: số dư giảm 8 giờ |
| 4.26 | **Phép năm:** nhân viên NV3 → **Yêu cầu của tôi** → tab Xin nghỉ; người xếp lịch → **Yêu cầu nghỉ chờ duyệt** | Thấy "Phép năm 2026: được 12 ngày …, còn …"; duyệt đơn P vượt số ngày còn lại thì có cảnh báo "Vượt phép năm" |
| 4.27 | **Sao lưu:** đăng nhập "Quản trị" → **Sao lưu dữ liệu**: tải file sao lưu; sửa một thứ (vd. thêm khoa); khôi phục từ file vừa tải | Sau khôi phục phải đăng nhập lại; khoa vừa thêm không còn; mục "Bản tự sao lưu" có bản trước khi khôi phục |
| 4.28 | **CSV:** **Nhập / xuất Excel** → "Tải bảng dài (.csv)", mở bằng Excel | Mỗi dòng một người một ngày, tiếng Việt hiển thị đúng; có cột mã ca, giờ, nghỉ, ngày lễ, ghi chú |

### Bước 5. Đo thời gian (Duyên)

Mục đích là có số đo **trước và sau trên cùng một file giả lập**. Ghi rõ "đo trên dữ liệu giả lập" khi đưa vào hồ sơ.

1. **Xếp tay:** mở `vao_binh_thuong.xlsx`, tự xếp D, N, CN và AD cho 16 người nội trú theo cách khoa đang làm. Bấm giờ từ lúc bắt đầu đến lúc xong. Sau đó tải file lên màn hình (hoặc chạy lệnh ở bước 2c) và ghi lại số lỗi.
2. **Dùng công cụ:** bấm giờ từ lúc mở trang đến lúc tải được file kết quả về, gồm cả thời gian xem lại lịch.
3. Ghi vào bảng ở mục 4. Nếu được, nhờ một người không biết code (Điều dưỡng trưởng hoặc người trong khoa) làm thử bước 2 và ghi lại chỗ nào khó hiểu.

---

## 4. Bảng ghi kết quả

Sao chép bảng này vào kênh nội bộ của nhóm. Không đính kèm dữ liệu thật.

| Bước | Đạt / Không đạt | Ghi chú (nếu không đạt: lỗi gì, thông báo lỗi) |
| :-- | :-- | :-- |
| Hệ điều hành, phiên bản Python | | ví dụ Windows 11, Python 3.12.7 |
| 1. Test tự động (98 passed) | | |
| 2a. Xếp lịch bình thường | | thời gian máy chạy: ... giây |
| 2b. Thiếu người | | |
| 2c. Kiểm tra lịch xếp tay | | |
| 3. File Excel kết quả | | |
| 4.1 – 4.28 Màn hình web | | ghi số bước không đạt |
| 5. Xếp tay: thời gian / số lỗi | | ... phút / ... lỗi |
| 5. Dùng công cụ: thời gian | | ... phút |
| Góp ý về giao diện, câu chữ | | |

---

## 5. Lỗi thường gặp

| Hiện tượng | Cách xử lý |
| :-- | :-- |
| Windows: `'python' is not recognized`, hoặc gõ `python` thì mở Microsoft Store | Dùng `py` thay cho `python`. Hoặc vào **Settings → Apps → Advanced app settings → App execution aliases**, tắt `python.exe` và `python3.exe`, rồi mở lại cửa sổ lệnh. Nếu vẫn lỗi: cài lại Python và tích "Add python.exe to PATH" |
| Windows: `git clone` báo `Repository not found` | Chưa bấm **Accept** lời mời vào repo, hoặc Git đăng nhập bằng tài khoản khác. Dùng cách A (Download ZIP) ở mục 1.2 |
| Windows: lỗi lạ khi cài, đường dẫn có `OneDrive` | Chuyển thư mục sang `C:\SC04`, xóa `.venv`, chạy lại `app\setup.bat` |
| Ubuntu: `ensurepip is not available` | `sudo apt install python3-venv`, rồi xóa thư mục `.venv` và tạo lại |
| `pip install` báo lỗi mạng hoặc proxy | Thử mạng khác (không dùng mạng nội bộ bệnh viện), rồi chạy lại lệnh cài |
| `ModuleNotFoundError: No module named 'roster_core'` | Bạn chưa đứng ở thư mục gốc của repo (thư mục có `requirements.txt`). Chuyển vào đó rồi chạy lại |
| `Permission denied` khi ghi file kết quả | Đang mở file đó trong Excel. Đóng Excel rồi chạy lại |
| Màn hình web báo cổng 8501 đang dùng | Ubuntu: `PORT=8502 ./app/run.sh`. Windows: `set PORT=8502` rồi `app\run.bat`. Mở `http://127.0.0.1:8502` |
| Windows: `app\run.bat` không chạy | Chạy thẳng: `.venv\Scripts\streamlit.exe run app\streamlit_app.py --server.address 127.0.0.1 --browser.gatherUsageStats false --theme.base light` |
| Màn hình nền tối | Mở bằng `app\run.bat` hoặc `./app/run.sh` (đã đặt nền trắng), hoặc vào menu ⋮ → Settings → chọn Light |
| Bảng lịch không hiện, chỉ có các nút | Trình duyệt quá cũ. Dùng Chrome hoặc Edge bản mới |
| Xếp lịch lâu hơn 1 phút | Ghi lại cấu hình máy. Giảm "Thời gian tối đa" ở thanh bên |

---

## 6. Báo lỗi

Gửi cho Khôi (qua kênh nội bộ của nhóm) các thông tin sau:

1. Hệ điều hành và phiên bản Python (`python --version`).
2. Bước nào không đạt (theo số bước ở mục 3).
3. Thông báo lỗi: copy nguyên văn chữ trong cửa sổ lệnh hoặc trên màn hình.
4. Nếu lỗi liên quan tới một file cụ thể, đính kèm **file giả lập** đó. Không gửi file lịch thật.
