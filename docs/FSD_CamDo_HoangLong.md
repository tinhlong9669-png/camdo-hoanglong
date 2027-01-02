# TÀI LIỆU ĐẶC TẢ CHỨC NĂNG HỆ THỐNG (FUNCTIONAL SPECIFICATION DOCUMENT — FSD)

**Dự án:** Website Quản lý Cửa hàng Cầm đồ Hoàng Long — Tích hợp Trợ lý AI CSKH  
**Vai trò biên soạn:** System Analyst (SA Onboarding Audit & Reverse-Engineering từ Codebase thực tế)  
**Phiên bản tài liệu:** `v1.0`  
**Đơn vị nghiệp vụ:** Cửa hàng Cầm Đồ Hoàng Long — 02 Đường A2, KDC 91B, P. Ninh Kiều, TP. Cần Thơ  

---

## 1. Tổng quan Hệ thống & Kiến trúc Phân hệ

Hệ thống được xây dựng theo kiến trúc **Django 5.2 MVT (Model – View – Template)** kết hợp cơ sở dữ liệu **SQLite** (múi giờ `Asia/Ho_Chi_Minh`, tiền tệ `VNĐ`), giải quyết đồng thời hai bài toán:
1. **Quản trị vận hành nội bộ tại quầy cầm đồ:** Quản lý hồ sơ khách hàng/tài sản, lập hợp đồng đa tài sản, tính lãi/phí tự động tuân thủ trần lãi suất pháp luật, thanh toán VietQR (EMVCo), in chứng từ PDF kèm QR, kiểm soát cảnh báo quá hạn, thanh lý tài sản và báo cáo doanh thu.
2. **Cổng thông tin khách hàng & CSKH tự động 24/7:** Cung cấp công cụ tự ước tính khoản vay minh bạch, chuẩn hóa SEO địa phương tại Cần Thơ, tích hợp Trợ lý AI **Google Gemini (Function Calling)** có cơ chế **Fallback từ khóa thông minh**, tra cứu hợp đồng bảo mật 3 lớp và chuyển tiếp (handoff) sang nhân viên trực quầy.

> [!IMPORTANT]
> **Ràng buộc pháp lý cốt lõi của hệ thống:** Theo Điều 468 Bộ luật Dân sự 2015, lãi suất cho vay cơ bản không vượt quá 20%/năm (quy đổi tối đa `1,64%/tháng` trong [`config/settings.py`](../config/settings.py)). Hệ thống tách bạch hoàn toàn **Tiền lãi cơ bản** (`<= 1,60%/tháng`) và **Phí quản lý, thẩm định & bảo quản kho** theo 5 bậc ngày thực tế.

```mermaid
flowchart LR
    subgraph Client["Tầng Người Dùng"]
        KH["Khách hàng (Web / Mobile)"]
        NV["Nhân viên Quầy (NhanVien)"]
        QL["Chủ cửa hàng / Quản lý (QuanLy)"]
    end

    subgraph App["Hệ thống Django 5.2 MVT"]
        SUP["Phân hệ support (Cổng KH, SEO, AI CSKH)"]
        PAWN["Phân hệ pawn (Danh mục, Hợp đồng, Thu chi, Thanh lý)"]
        CORE["Phân hệ core (Xác thực, RBAC, Dashboard, Báo cáo, Sao lưu)"]
    end

    subgraph Infra["Dịch vụ & Lưu trữ"]
        DB[("SQLite DB (13 bảng)")]
        GEM["Google Gemini API (Function Calling)"]
        PDF["ReportLab PDF + VietQR EMVCo + OpenPyXL"]
    end

    KH --> SUP
    NV --> PAWN
    NV --> SUP
    NV --> CORE
    QL --> CORE
    QL --> PAWN
    QL --> SUP

    SUP --> GEM
    SUP --> DB
    PAWN --> DB
    PAWN --> PDF
    CORE --> DB
    CORE --> PDF
```

---

## 2. Tác nhân (Actors) & Ma trận Phân quyền (RBAC Matrix)

Hệ thống kiểm soát truy cập qua 2 tầng decorator trong [`core/decorators.py`](../core/decorators.py) (`@staff_required` và `@manager_required`), trả về mã **`HTTP 403 Forbidden`** (trang `templates/403.html`) khi Nhân viên cố truy cập chức năng cấp Quản lý:

| Mã nhóm | Chức năng / Đường dẫn (Endpoint) | Khách vãng lai | Nhân viên (`NhanVien`) | Quản lý (`QuanLy` / `Superuser`) |
|---|---|:---:|:---:|:---:|
| **PUB-01** | Xem Trang chủ (`/`), Giới thiệu & Bản đồ (`/gioi-thieu/`), Ước tính vay | ✅ | ✅ | ✅ |
| **PUB-02** | SEO Endpoints (`/robots.txt`, `/sitemap.xml`, JSON-LD) | ✅ | ✅ | ✅ |
| **AI-01..05** | Chat AI (`/api/chat/send/`), Xác minh HĐ (`/verify/`), Gọi NV (`/staff/`) | ✅ | ✅ | ✅ |
| **TK-01..02** | Đăng nhập (`/dang-nhap/`), Đăng xuất (`/dang-xuat/`), Đổi MK (`/doi-mat-khau/`) | Đăng nhập | ✅ | ✅ |
| **BC-01** | Dashboard Tổng quan (`/quan-tri/`) | `302` | ✅ | ✅ |
| **DM-01** | Xem danh sách Loại tài sản (`/quan-tri/loai-tai-san/`) | `302` | ✅ (Chỉ xem) | ✅ |
| **DM-01M** | Thêm / Sửa / Xóa Loại tài sản (`/loai-tai-san/them/`, `/sua/`, `/xoa/`) | `302` | `403` | ✅ |
| **DM-02** | Xem danh sách Gói lãi suất (`/quan-tri/goi-lai/`) | `302` | ✅ (Chỉ xem) | ✅ |
| **DM-02M** | Thêm / Sửa Gói lãi suất (`/goi-lai/them/`, `/sua/`) | `302` | `403` | ✅ |
| **DM-03** | Quản lý Khách hàng: Danh sách, Tìm kiếm, Thêm, Sửa, Chi tiết | `302` | ✅ | ✅ |
| **DM-04** | Quản lý Tài sản: Danh sách, Lọc trạng thái, Thêm, Sửa, Upload ảnh | `302` | ✅ | ✅ |
| **HĐ-01..06** | Lập HĐ đa tài sản, Xem chi tiết, Đóng lãi/Gia hạn, Chuộc đồ, Báo khách, In PDF, VietQR | `302` | ✅ | ✅ |
| **HĐ-07** | Xem Cảnh báo sắp đến hạn & quá hạn (`/quan-tri/canh-bao-den-han/`) | `302` | ✅ | ✅ |
| **HĐ-08** | Duyệt & Lập biên bản Thanh lý tài sản (`/hop-dong/<pk>/thanh-ly/`) | `302` | `403` | ✅ |
| **AI-06..09** | Trực hàng chờ Chat CSKH (`/quan-tri/cskh/`) & Quản lý FAQ (`/quan-tri/faq/`) | `302` | ✅ | ✅ |
| **BC-02..03** | Báo cáo doanh thu Chart.js (`/quan-tri/bao-cao/`), Xuất Excel (`.xlsx`) & Xuất PDF (`.pdf`) | `302` | `403` | ✅ |
| **BC-04** | Sao lưu nóng CSDL SQLite (`/quan-tri/sao-luu/`) | `302` | `403` | ✅ |
| **TK-03** | Quản lý Nhân viên: Danh sách, Thêm, Sửa vai trò, Khóa/Mở, Reset MK | `302` | `403` | ✅ |

---

## 3. Mô hình Dữ liệu Nghiệp vụ (13 Bảng & Ràng buộc Toàn vẹn)

Hệ thống gồm **13 bảng phục vụ trực tiếp nghiệp vụ** (2 bảng xác thực/nhóm quyền `auth_user`, `auth_group` + 1 bảng nhân sự `core_nhanvien` + 7 bảng cầm đồ `pawn_*` + 3 bảng CSKH `support_*`).

> [!NOTE]
> Toàn bộ các khóa ngoại liên quan đến chứng từ tài chính và tài sản (`HopDong`, `ChiTietHopDong.tai_san`, `PhieuThu`, `ThanhLy`, `NhanVien.user`) đều sử dụng **`on_delete=models.PROTECT`** nhằm nghiêm cấm xóa cứng dữ liệu gốc khi đã phát sinh giao dịch.

```mermaid
erDiagram
    AUTH_USER ||--o| CORE_NHANVIEN : "1-1 PROTECT"
    AUTH_USER }o--o{ AUTH_GROUP : "N-N (QuanLy / NhanVien)"

    PAWN_KHACHHANG ||--o{ PAWN_TAISAN : "so huu (PROTECT)"
    PAWN_LOAITAISAN ||--o{ PAWN_TAISAN : "phan loai (PROTECT)"

    PAWN_KHACHHANG ||--o{ PAWN_HOPDONG : "vay (PROTECT)"
    CORE_NHANVIEN ||--o{ PAWN_HOPDONG : "lap HD (PROTECT)"
    PAWN_GOILAI ||--o{ PAWN_HOPDONG : "ap dung (PROTECT)"

    PAWN_HOPDONG ||--|{ PAWN_CHITIETHOPDONG : "gom 1..N (CASCADE)"
    PAWN_TAISAN ||--o{ PAWN_CHITIETHOPDONG : "tham chieu (PROTECT)"

    PAWN_HOPDONG ||--o{ PAWN_PHIEUTHU : "thu tien (PROTECT)"
    CORE_NHANVIEN ||--o{ PAWN_PHIEUTHU : "nguoi thu (PROTECT)"

    PAWN_HOPDONG ||--o| PAWN_THANHLY : "1-1 thanh ly (PROTECT)"
    CORE_NHANVIEN ||--o{ PAWN_THANHLY : "quan ly duyet (PROTECT)"

    SUPPORT_HOITHOAI ||--o{ SUPPORT_TINNHAN : "luu vet chat (CASCADE)"
```

---

## 4. Quy tắc Nghiệp vụ Cốt lõi & Công thức Tài chính

Mọi phép tính tiền tệ được xử lý tập trung tại tầng Domain Service [`pawn/services.py`](../pawn/services.py) bằng kiểu `Decimal` (tránh sai số dấu phẩy động) và làm tròn đến **hàng nghìn VNĐ (`1.000 đ`)** theo quy tắc `ROUND_HALF_UP`.

### 4.1. Định giá & Hạn mức cho vay tối đa (`HĐ-01`, `HĐ-02`)
- Với mỗi tài sản thứ `i` có giá định giá `G_i` và tỷ lệ cho vay tối đa theo danh mục `R_i` (`1% – 100%`):
  - `Hạn mức tài sản (H_i) = round_vnd(G_i * R_i / 100)`
- Tổng định giá hợp đồng `G_tong = sum(G_i)` và tổng hạn mức tối đa `H_max = sum(H_i)`.
- **Điều kiện hợp lệ bắt buộc:** `10.000 đ <= Số tiền vay (V) <= min(H_max, 100.000.000 đ)`.

### 4.2. Công thức Tiền lãi cơ bản & Phí quản lý 5 bậc ngày (`HĐ-03`)
Gọi `d = max(Ngày thu - Ngày tính lãi cuối, 1)` là số ngày tính lãi thực tế (tối thiểu **1 ngày** kể cả khi chuộc ngay trong ngày cầm), và `r_chot` là lãi suất tháng chốt lúc lập hợp đồng (`r_chot <= 1,64%`):

1. **Tiền lãi vay cơ bản:** `L = round_vnd(V * (r_chot / 100) * (d / 30))`
2. **Tổng tỷ lệ trọn gói `T(V, d)` theo quy mô khoản vay & 5 bậc ngày:**

| Bậc số ngày thực tế (`d`) | Khoản vay `V >= 10.000.000 đ` (Chuẩn `4,0%/tháng`) | Khoản vay `V < 10.000.000 đ` (Chuẩn `4,4%/tháng`) |
|---|:---:|:---:|
| **Bậc 1:** `1 – 3 ngày` | `1,00%` | `1,10%` |
| **Bậc 2:** `4 – 7 ngày` | `1,50%` | `1,65%` |
| **Bậc 3:** `8 – 15 ngày` | `2,50%` | `2,75%` |
| **Bậc 4:** `16 – 23 ngày` | `3,50%` | `3,85%` |
| **Bậc 5:** `24 – 30 ngày` | `4,00%` | `4,40%` |
| **Quá kỳ:** `d > 30 ngày` | `4,00% * (d / 30)` | `4,40% * (d / 30)` |

3. **Phí quản lý, thẩm định & bảo quản tách riêng (`P`):**
   - `P = max(0, round_vnd(V * T(V, d) / 100) - L)`
   - Ô `Phí dịch vụ` và `Lý do phí` trên giao diện bị khóa cứng (`readonly`), và khi `POST` lên server ([`pawn/views.py`](../pawn/views.py)), server **tự tính lại từ CSDL** chứ không tin dữ liệu gửi từ trình duyệt.

### 4.3. Công thức Thanh lý tài sản quá hạn (`HĐ-08`)
Khi thanh lý với Giá bán `B` và Chi phí thanh lý `C`:
- `Tiền thừa trả khách = max(0, B - V - L_chua_thu - C)`

---

## 5. Đặc tả Chi tiết Toàn bộ Luồng Chức năng (Functional Flows)

### 5.1. Phân hệ A — Xác thực, Chống Brute-Force & Quản trị Nhân sự (`core`)

#### Luồng `TK-01`: Đăng nhập & Khóa tạm thời khi sai quá 5 lần
- **Endpoint:** `GET/POST /dang-nhap/` (`CustomLoginView` trong [`core/views.py`](../core/views.py)).
- **Luồng chính & Rẽ nhánh bảo mật:**
  1. Hệ thống tạo khóa định danh bộ đếm trong Cache: `login_fail:<REMOTE_ADDR>:<username_lowercase>`.
  2. **Chốt chặn 1 (Trước xác thực):** Nếu `attempts >= 5`, từ chối ngay lập tức (kể cả khi lần thứ 6 nhập đúng mật khẩu) và trả thông báo: *"Bạn đã đăng nhập sai quá 5 lần. Vui lòng thử lại sau 5 phút."* (`TTL = 300s`).
  3. **Chốt chặn 2 (Sai mật khẩu):** Tăng `attempts + 1` với `timeout=300s`.
  4. **Chốt chặn 3 (Tài khoản bị khóa mềm):** Dù `User` xác thực đúng, nếu hồ sơ `NhanVien.trang_thai == 'DaKhoa'`, chặn đăng nhập và báo *"Tài khoản này đã bị khóa. Vui lòng liên hệ Quản lý."*
  5. **Thành công:** Xóa bộ đếm `login_fail` khỏi cache, tạo Session và chuyển hướng vào `/quan-tri/`.

#### Luồng `TK-03` & `TK-04`: Quản lý Nhân viên & Mật khẩu
- **Tạo nhân viên 1 bước:** Quản lý tạo đồng thời `auth.User` + gán `Group` (`QuanLy` hoặc `NhanVien`) + tạo `core.NhanVien` trong cùng một `transaction.atomic()` (hỗ trợ cả trên `/quan-tri/nhan-vien/them/` lẫn `/admin/core/nhanvien/add/`).
- **Khóa mềm (Soft-Lock):** Nút `Khóa / Mở khóa` tại `/quan-tri/nhan-vien/<pk>/khoa/` đồng bộ cả `NhanVien.trang_thai` (`HoatDong` <-> `DaKhoa`) và `User.is_active` (`True` <-> `False`). Hệ thống **chặn tự khóa chính mình** (`nv.user == request.user`).
- **Đổi mật khẩu cá nhân (`/doi-mat-khau/`):** Bắt buộc nhập mật khẩu cũ, mật khẩu mới >= 8 ký tự, gọi `update_session_auth_hash` để giữ phiên đăng nhập hiện tại không bị đăng xuất.

---

### 5.2. Phân hệ B — Quản lý Danh mục & Chuẩn hóa Nhập liệu (`pawn`)

1. **Chuẩn hóa Ô nhập liệu toàn hệ thống:**
   - **Ô Tiền tệ VNĐ (`VndDecimalField` + `.vnd-input`):** Chặn gõ chữ cái ngay trên bàn phím, tự động chèn dấu chấm phân tách hàng nghìn theo thời gian thực (`20000000` -> `20.000.000`), xử lý phím `Backspace` thông minh khi con trỏ đứng sau dấu `.`, giới hạn trần `100.000.000 đ`. Server tự lọc bỏ dấu `.` trước khi ép kiểu `Decimal`.
   - **Ô Định danh Số (`CCCD` & `SĐT` — `.digit-only`):** Gắn `inputmode="numeric"` mở bàn phím thuần số trên di động; chặn ký tự phi số trên cả 4 sự kiện `beforeinput`, `keydown`, `input`, `compositionend` (chống lọt chữ từ bộ gõ tiếng Việt Telex/Unikey hoặc thao tác dán); kiểm tra Regex hai lớp (`^\d{12}$` cho CCCD duy nhất `unique=True`, `^0\d{8,10}$` cho SĐT).
   - **Ô Tỷ lệ `%` & Kỳ hạn ngày:** Thiết lập bước nhảy `step="5"`.
2. **Bộ chọn Địa chỉ 3 cấp Offline Cần Thơ ([`static/js/vn_address.js`](../static/js/vn_address.js)):**
   - Tích hợp dữ liệu tỉnh/thành và đầy đủ **9 quận/huyện + phường/xã TP. Cần Thơ** chạy hoàn toàn offline.
   - Tự động ghép `Số nhà/Đường + Phường/Xã + Quận/Huyện + Tỉnh/TP` vào ô `dia_chi` ở chế độ khóa `readonly`.

---

### 5.3. Phân hệ C — Vòng đời Hợp đồng Cầm đồ (`pawn`)

```mermaid
stateDiagram-v2
    [*] --> DangCam: Lap hop dong moi (HD-01)
    DangCam --> DangCam: Dong lai / Gia han (HD-04)
    DangCam --> QuaHan: Tu dong quet ngay_den_han < Hom nay (HD-07)
    QuaHan --> DangCam: Khach dong lai gia han lai
    DangCam --> DaChuoc: Chuoc tai san (HD-05)
    QuaHan --> DaChuoc: Chuoc tai san qua han (HD-05)
    QuaHan --> DaThanhLy: Quan ly duyet Thanh ly (HD-08)
    DaChuoc --> [*]
    DaThanhLy --> [*]
```

#### Luồng `HĐ-01` & `HĐ-02`: Lập Hợp đồng Cầm đồ Đa Tài sản (Master – Detail)
- **Endpoint:** `GET/POST /quan-tri/hop-dong/lap-moi/`.
- **Trình tự xử lý trong 1 `transaction.atomic()`:**
  1. **Xác định Khách hàng:** Chọn khách hàng hiện có từ dropdown, **hoặc** điền form tạo nhanh khách hàng mới ngay trên cùng màn hình.
  2. **Thu thập Danh sách Tài sản (`1..N` dòng động):** Thêm nhiều tài sản, giao diện tự động cộng dồn *Tổng định giá* và *Hạn mức vay tối đa* tức thời.
  3. **Kiểm tra Ràng buộc Nghiệp vụ (`lap_hop_dong_cam`):** Ít nhất 1 tài sản; không trùng tài sản; tài sản không nằm trong hợp đồng `DangCam` / `QuaHan` khác; gói lãi `<= 1,64%/tháng`; `so_tien_vay <= han_muc_toi_da`.
  4. **Chốt dữ liệu lịch sử (Snapshot):** Sinh mã `HD<YYMMDD>-<5HEX>`, sao chép cứng `lai_suat_chot` và `ky_han_chot` từ `GoiLai` sang `HopDong`, chuyển toàn bộ tài sản sang `DangCam`.
  5. **Phục hồi trạng thái Form khi lỗi (UX Recovery):** Rollback toàn bộ DB nếu có lỗi nhưng vẫn giữ nguyên danh sách các dòng tài sản `submitted_assets` trên giao diện để nhân viên không phải nhập lại.

#### Luồng `HĐ-04` & `HĐ-06`: Đóng lãi / Gia hạn & Sinh mã VietQR động
- **Endpoint:** `POST /quan-tri/hop-dong/<pk>/dong-lai/` & `GET /quan-tri/hop-dong/<pk>/qr-thanh-toan/`.
- Khi chọn **Chuyển khoản**, sinh ảnh PNG mã QR theo đúng **chuẩn EMVCo NAPAS247 (VietQR + CRC16-CCITT)** offline 100% (`Vietcombank - BIN 970436`, STK `9944006013`, `LE HOANG LONG`, đóng cứng đúng số tiền cần thu và nội dung `<MA_HD> DONG LAI`).
- Lập `PhieuThu(loai_thu='DongLai')` mã `PT<YYMMDD>-<5HEX>`, cập nhật `ngay_tinh_lai_cuoi = hôm nay`, cộng thêm `ky_han_chot` vào `ngay_den_han`.
- **Tự động gạch đơn qua SePay Webhook (`POST /api/sepay/webhook/`) & Dự phòng 2 tầng:** Khi khách quét VietQR thanh toán từ xa, SePay bắn biến động số dư (hỗ trợ cả chuẩn v1 `in`/`transferAmount` và v2 `credit`/`amount`) về hệ thống để tự động lập `PhieuThu` gia hạn (`DongLai`) hoặc tất toán (`ChuocDo`). Đi kèm chế độ mô phỏng bắn Webhook trực tiếp khi `DEBUG=True` (`/tra-cuu/mo-phong-sepay/<pk>/`) phục vụ demo và nút dự phòng báo nhân viên đối soát thủ công (`/tra-cuu/bao-chuyen-khoan/<pk>/`).

#### Luồng `HĐ-05`: Chuộc Tài sản (Tất toán Hợp đồng)
- **Endpoint:** `POST /quan-tri/hop-dong/<pk>/chuoc/`.
- Lập `PhieuThu(loai_thu='ChuocDo')` ghi tách bạch 3 cột (`tien_goc`, `tien_lai`, `phi_dich_vu`), cập nhật `HopDong.trang_thai = 'DaChuoc'`, đồng thời giải phóng toàn bộ tài sản về **`DaTra`**.

#### Luồng `HĐ-08`: Thanh lý Tài sản Quá hạn
- **Endpoints:** `POST /hop-dong/<pk>/bao-khach/` -> `POST /hop-dong/<pk>/thanh-ly/` (**Chỉ Quản lý**).
- **4 Chốt chặn bắt buộc:** (1) Quyền `QuanLy`; (2) Quá hạn `> 7 ngày`; (3) Đã xác nhận báo khách (`da_bao_khach_thanh_ly == True`); (4) `gia_ban <= hop_dong.tong_dinh_gia`.
- Lập biên bản `ThanhLy`, tính tiền thừa trả khách, chuyển `HopDong` và toàn bộ tài sản sang `DaThanhLy`.

#### Luồng `HĐ-09`: Xuất Chứng từ PDF Tiếng Việt + Mã QR
- **Endpoints:** `/quan-tri/hop-dong/<pk>/pdf/` và `/quan-tri/phieu-thu/<pk>/pdf/` ([`pawn/pdf_utils.py`](../pawn/pdf_utils.py)).
- Tự động nhận diện font Unicode tiếng Việt (`Arial` trên Windows, `DejaVuSans` trên Linux/Docker) kèm mã QR hợp đồng.

---

### 5.4. Phân hệ D — Cổng Khách hàng, SEO & Trợ lý AI CSKH Đa Tầng (`support`)

- **Kiểm soát đầu vào & Chống spam (`AI-05`):** Giới hạn tối đa `500 ký tự/tin` và `10 tin nhắn/phút` trên mỗi phiên.
- **Trợ lý AI Google Gemini Function Calling (`AI-01..03`):** Tích hợp 3 công cụ truy xuất dữ liệu thật từ CSDL:
  1. `tool_lay_thong_tin_lai_suat_va_thu_tuc`: Cung cấp biểu phí trọn gói 4,0% – 4,4%/tháng theo 5 bậc ngày và tỷ lệ cho vay từng loại tài sản.
  2. `tool_tinh_chi_phi_cam_do`: Tính chính xác tổng lãi + phí thực đóng cho số tiền vay cụ thể (VD: cầm 10 triệu / 30 ngày = `400.000 VNĐ`).
  3. `tool_uoc_tinh_vay`: Tính hạn mức vay dự kiến và tổng chi phí theo loại tài sản & giá trị tài sản.
- **Chế độ Dự phòng Thông minh (`AI-07`):** Tự động kích hoạt khi thiếu `GEMINI_API_KEY`, mất mạng hoặc hết hạn mức API — tự bóc tách số tiền tiếng Việt (`20tr`, `10 triệu`), nhận diện loại tài sản không dấu từ ngữ cảnh 6 tin gần nhất và đối chiếu bảng `CauHoiThuongGap`.
- **Tra cứu Hợp đồng Bảo mật 3 lớp (`AI-04`):** Xác thực trực tiếp trên máy chủ bằng `Mã HĐ + SĐT + 4 số cuối CCCD` (không gửi CCCD qua mô hình AI), khóa phiên tra cứu sau **3 lần nhập sai**.
- **Chuyển tiếp Nhân viên (`AI-08`, `AI-09`):** Khi chuyển sang `ChoNhanVien`, AI ngừng trả lời tự động để tránh chen ngang; màn hình quản trị CSKH tự động cập nhật `3 giây/lần` và hỗ trợ 6 nút câu trả lời nhanh.

---

### 5.5. Phân hệ E — Dashboard, Báo cáo Doanh thu & Sao lưu (`core`)

1. **Dashboard Tổng quan (`BC-01` — `/quan-tri/`):** Hiển thị 4 KPI thời gian thực (Hợp đồng đang cầm, Tổng dư nợ gốc, Quá hạn / Sắp đến hạn 3 ngày, Thu hôm nay), cảnh báo hội thoại chờ CSKH và 8 hợp đồng mới nhất.
2. **Báo cáo Doanh thu (`BC-02` — `/quan-tri/bao-cao/`):** Biểu đồ **Chart.js** theo Ngày (30 ngày) hoặc Tháng (12 tháng), thống kê tách biệt *Tiền lãi cơ bản*, *Phí dịch vụ*, và *Thanh lý*.
3. **Xuất Báo cáo Excel & PDF (`BC-03` — `/quan-tri/bao-cao/excel/` & `/quan-tri/bao-cao/pdf/`):** Xuất file `.xlsx` gồm 2 sheet `HopDong`, `PhieuThu` và xuất bảng báo cáo doanh thu định dạng `.pdf` tiếng Việt.
4. **Sao lưu CSDL (`BC-04` — `/quan-tri/sao-luu/`):** Tải trực tiếp file bản sao `.sqlite3`.

---

## 6. Nhận định & Đề xuất Cải tiến của System Analyst (SA Onboarding Notes)

1. **Đồng bộ Cache khóa đăng nhập đa tiến trình:** Chuyển từ `LocMemCache` sang `DatabaseCache` khi vận hành nhiều worker Gunicorn để bộ đếm khóa sai 5 lần đồng nhất giữa các worker.
2. **Nhật ký Kiểm toán (Audit Trail):** Bổ sung bảng `NhatKyHeThong` lưu giá trị trước/sau khi thay đổi thông tin Khách hàng hoặc cấu hình Gói lãi / Loại tài sản.
3. **Kênh thông báo CSKH thời gian thực:** Nâng cấp cơ chế HTTP Polling (3s–5s) lên WebSocket / SSE kèm âm báo khi mở rộng quy mô.
4. **Sao lưu & Mở rộng CSDL đa chi nhánh:** Sử dụng SQLite Online Backup API (`Connection.backup()`) hoặc chuyển đổi sang PostgreSQL khi nâng cấp lên mô hình chuỗi cửa hàng.
