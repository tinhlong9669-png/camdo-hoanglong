---
title: Cam Do Hoang Long - AI CSKH
emoji: 💎
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 8000
pinned: false
---

# Website Quản Lý Cửa Hàng Cầm Đồ Hoàng Long — Tích Hợp AI CSKH

Đồ án 2 — Chuyên ngành Công nghệ Thông tin.

- **Đơn vị mô phỏng:** Cầm Đồ Hoàng Long — 02 Đường A2, KDC 91B, P. Ninh Kiều, TP. Cần Thơ (`0944.006.013`).
- **Ngân hàng VietQR:** Vietcombank — `9944006013` (`LE HOANG LONG`).

## Công nghệ sử dụng
- **Backend:** Python 3.12+, Django 5.2 (MVT), SQLite (`Asia/Ho_Chi_Minh`, VNĐ), Gunicorn, WhiteNoise.
- **Frontend:** Django Template, Bootstrap 5, JavaScript, Chart.js.
- **Xuất file & Thanh toán tự động:** ReportLab (in Hợp đồng, Phiếu thu & Báo cáo doanh thu PDF tiếng Việt + QR), openpyxl (Excel), VietQR EMVCo + SePay Webhook (`/api/sepay/webhook/`) tự động gạch đơn.
- **Trợ lý AI CSKH:** Google Gemini API (`google-genai`, Function Calling) + Chế độ dự phòng thông minh theo từ khóa (`CauHoiThuongGap`).
- **DevOps & Triển khai:** GitHub + GitHub Actions CI/CD + Docker / Docker Hub + Render Blueprint (`render.yaml`).

## Phân quyền hệ thống
- **Quản lý (`QuanLy`):** Toàn quyền nghiệp vụ, duyệt thanh lý tài sản quá hạn, xem báo cáo doanh thu, cấu hình gói lãi / danh mục tài sản, quản lý nhân viên và sao lưu CSDL.
- **Nhân viên (`NhanVien`):** Quản lý khách hàng, lập hợp đồng cầm đồ, thu lãi/gia hạn, chuộc đồ, in hợp đồng PDF/QR và trực hàng chờ chat CSKH.
- *(Mật khẩu tài khoản khởi tạo được cấu hình riêng qua biến môi trường `DEMO_MANAGER_PASSWORD` và `DEMO_STAFF_PASSWORD` trong file `.env` hoặc trên bảng điều khiển Render, không lưu công khai trong mã nguồn).*

---

## 1. Chạy trực tiếp trên máy Local (Windows PowerShell)
```powershell
cd D:\DOAN2\camdo_hoanglong
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_data
.\.venv\Scripts\python.exe manage.py runserver
```
Truy cập:
- **Trang khách hàng & Chat AI:** `http://127.0.0.1:8000/`
- **Trang giới thiệu & bản đồ:** `http://127.0.0.1:8000/gioi-thieu/`
- **Trang đăng nhập quản trị:** `http://127.0.0.1:8000/dang-nhap/`

## 2. Chạy bằng Docker / Docker Compose
```powershell
cd D:\DOAN2\camdo_hoanglong
docker compose up --build -d
```
Container sẽ tự động `migrate`, nạp 23 khách hàng & 23 hợp đồng mẫu tại Cần Thơ và chạy Gunicorn tại `http://localhost:8000/`.

## 3. Triển khai CI/CD (GitHub → Docker Hub → Render)
- **GitHub Actions** (`.github/workflows/ci-cd.yml`): Tự động kiểm tra cấu hình Django, chạy bộ test `18/18` và build Docker image trên mỗi lần push/PR vào nhánh `main`.
  - Nếu cấu hình thêm GitHub Secrets `DOCKERHUB_USERNAME` và `DOCKERHUB_TOKEN`, workflow sẽ tự động push image `<user>/camdo-hoanglong:latest` lên **Docker Hub**.
  - Nếu thêm `RENDER_DEPLOY_HOOK_URL`, workflow tự gọi webhook cập nhật trên **Render**.
- **Render** (`render.yaml`): Hỗ trợ triển khai 1 chạm qua **Blueprint** từ GitHub hoặc kéo trực tiếp từ Docker Hub image. Chỉ cần điền thêm biến môi trường `GEMINI_API_KEY` trên bảng điều khiển Render.

## 4. Chạy kiểm thử tự động
```powershell
.\.venv\Scripts\python.exe manage.py test
```
