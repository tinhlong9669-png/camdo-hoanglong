-- =============================================================================
-- KỊCH BẢN CƠ SỞ DỮ LIỆU SQL (DDL — CHUẨN HÓA 3NF)
-- Dự án   : Website Quản lý Cửa hàng Cầm đồ Hoàng Long — Tích hợp AI CSKH
-- Sinh viên: Lê Hoàng Long | MSSV: 237900 | Khoa CNTT — ĐH Nam Cần Thơ
-- Hệ QTCSDL: SQLite 3 (Django 5.2 ORM / Múi giờ Asia/Ho_Chi_Minh / Tiền tệ VNĐ)
-- Cấu trúc : Nhóm Xác thực & Phân quyền (auth_*) + 12 Bảng Nghiệp vụ Cốt lõi
--            (1 bảng core + 8 bảng pawn + 3 bảng support)
-- =============================================================================

PRAGMA foreign_keys = ON;

BEGIN TRANSACTION;

-- =============================================================================
-- PHẦN 1: NHÓM XÁC THỰC & PHÂN QUYỀN VAI TRÒ (QuanLy / NhanVien)
-- =============================================================================

-- 1. Bảng Tài khoản đăng nhập nội bộ (mật khẩu băm PBKDF2-SHA256)
CREATE TABLE IF NOT EXISTS "auth_user" (
    "id"           INTEGER      NOT NULL PRIMARY KEY AUTOINCREMENT,
    "password"     VARCHAR(128) NOT NULL,
    "last_login"   DATETIME     NULL,
    "is_superuser" BOOL         NOT NULL DEFAULT 0,
    "username"     VARCHAR(150) NOT NULL UNIQUE,
    "first_name"   VARCHAR(150) NOT NULL DEFAULT '',
    "last_name"    VARCHAR(150) NOT NULL DEFAULT '',
    "email"        VARCHAR(254) NOT NULL DEFAULT '',
    "is_staff"     BOOL         NOT NULL DEFAULT 0,
    "is_active"    BOOL         NOT NULL DEFAULT 1,
    "date_joined"  DATETIME     NOT NULL
);

-- 2. Bảng Nhóm quyền hệ thống (QuanLy, NhanVien) + Bảng liên kết N-N chuẩn 3NF
CREATE TABLE IF NOT EXISTS "auth_group" (
    "id"   INTEGER      NOT NULL PRIMARY KEY AUTOINCREMENT,
    "name" VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS "auth_user_groups" (
    "id"       INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    "user_id"  INTEGER NOT NULL REFERENCES "auth_user" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED,
    "group_id" INTEGER NOT NULL REFERENCES "auth_group" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED,
    UNIQUE ("user_id", "group_id")
);

-- =============================================================================
-- PHẦN 2: PHÂN HỆ CORE — QUẢN LÝ NHÂN SỰ (1 BẢNG)
-- =============================================================================

-- 3. Bảng Hồ sơ Nhân viên / Quản lý (Liên kết 1-1 PROTECT với auth_user)
CREATE TABLE IF NOT EXISTS "core_nhanvien" (
    "id"            INTEGER      NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ho_ten"        VARCHAR(150) NOT NULL,
    "so_dien_thoai" VARCHAR(15)  NOT NULL DEFAULT '',
    "chuc_vu"       VARCHAR(50)  NOT NULL DEFAULT 'Nhân viên',
    "trang_thai"    VARCHAR(20)  NOT NULL DEFAULT 'HoatDong' CHECK ("trang_thai" IN ('HoatDong', 'DaKhoa')),
    "ngay_vao_lam"  DATE         NOT NULL,
    "user_id"       INTEGER      NOT NULL UNIQUE REFERENCES "auth_user" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED
);

-- =============================================================================
-- PHẦN 3: PHÂN HỆ PAWN — NGHIỆP VỤ CẦM ĐỒ, THU CHI & THANH LÝ (8 BẢNG)
-- =============================================================================

-- 4. Bảng Danh mục Loại tài sản cầm cố và Tỷ lệ cho vay tối đa (1% - 100%)
CREATE TABLE IF NOT EXISTS "pawn_loaitaisan" (
    "id"            INTEGER       NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ten_loai"      VARCHAR(100)  NOT NULL UNIQUE,
    "ty_le_cho_vay" DECIMAL(5, 2) NOT NULL CHECK ("ty_le_cho_vay" >= 1.00 AND "ty_le_cho_vay" <= 100.00),
    "mo_ta"         TEXT          NOT NULL DEFAULT ''
);

-- 5. Bảng Gói lãi suất (Tuân thủ trần <= 1.64%/tháng ~ 20%/năm theo Điều 468 BLDS 2015)
CREATE TABLE IF NOT EXISTS "pawn_goilai" (
    "id"             INTEGER          NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ten_goi"        VARCHAR(100)     NOT NULL UNIQUE,
    "lai_suat_thang" DECIMAL(4, 2)    NOT NULL CHECK ("lai_suat_thang" >= 0.01 AND "lai_suat_thang" <= 1.64),
    "ky_han_ngay"    INTEGER UNSIGNED NOT NULL DEFAULT 30 CHECK ("ky_han_ngay" >= 1 AND "ky_han_ngay" <= 365),
    "mo_ta"          TEXT             NOT NULL DEFAULT '',
    "dang_su_dung"   BOOL             NOT NULL DEFAULT 1
);

-- 6. Bảng Hồ sơ Khách hàng cầm cố (CCCD đúng 12 chữ số duy nhất)
CREATE TABLE IF NOT EXISTS "pawn_khachhang" (
    "id"            INTEGER      NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ho_ten"        VARCHAR(150) NOT NULL,
    "cccd"          VARCHAR(12)  NOT NULL UNIQUE CHECK (length("cccd") = 12),
    "so_dien_thoai" VARCHAR(15)  NOT NULL,
    "dia_chi"       VARCHAR(255) NOT NULL,
    "ngay_tao"      DATETIME     NOT NULL
);

-- 7. Bảng Tài sản cầm cố (Quản lý trạng thái kho: DangCam, DaTra, ChoThanhLy, DaThanhLy)
CREATE TABLE IF NOT EXISTS "pawn_taisan" (
    "id"              INTEGER      NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ten_tai_san"     VARCHAR(150) NOT NULL,
    "mo_ta"           TEXT         NOT NULL DEFAULT '',
    "hinh_anh"        VARCHAR(100) NULL,
    "trang_thai"      VARCHAR(20)  NOT NULL DEFAULT 'DangCam' CHECK ("trang_thai" IN ('DangCam', 'DaTra', 'ChoThanhLy', 'DaThanhLy')),
    "ngay_tao"        DATETIME     NOT NULL,
    "chu_so_huu_id"   BIGINT       NOT NULL REFERENCES "pawn_khachhang" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED,
    "loai_tai_san_id" BIGINT       NOT NULL REFERENCES "pawn_loaitaisan" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED
);

-- 8. Bảng Hợp đồng cầm đồ (Master — Chốt cứng lãi suất và kỳ hạn tại thời điểm lập)
CREATE TABLE IF NOT EXISTS "pawn_hopdong" (
    "id"                    INTEGER          NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ma_hop_dong"           VARCHAR(30)      NOT NULL UNIQUE,
    "lai_suat_chot"         DECIMAL(4, 2)    NOT NULL,
    "ky_han_chot"           INTEGER UNSIGNED NOT NULL DEFAULT 30 CHECK ("ky_han_chot" >= 0),
    "tong_dinh_gia"         DECIMAL(14, 0)   NOT NULL DEFAULT 0,
    "han_muc_toi_da"        DECIMAL(14, 0)   NOT NULL DEFAULT 0,
    "so_tien_vay"           DECIMAL(14, 0)   NOT NULL CHECK ("so_tien_vay" >= 10000),
    "ngay_cam"              DATE             NOT NULL,
    "ngay_den_han"          DATE             NOT NULL,
    "ngay_tinh_lai_cuoi"    DATE             NOT NULL,
    "trang_thai"            VARCHAR(20)      NOT NULL DEFAULT 'DangCam' CHECK ("trang_thai" IN ('DangCam', 'QuaHan', 'DaChuoc', 'DaThanhLy')),
    "da_bao_khach_thanh_ly" BOOL             NOT NULL DEFAULT 0,
    "ghi_chu"               TEXT             NOT NULL DEFAULT '',
    "ngay_tao"              DATETIME         NOT NULL,
    "goi_lai_id"            BIGINT           NOT NULL REFERENCES "pawn_goilai" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED,
    "nhan_vien_id"          BIGINT           NOT NULL REFERENCES "core_nhanvien" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED,
    "khach_hang_id"         BIGINT           NOT NULL REFERENCES "pawn_khachhang" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED
);

-- 9. Bảng Chi tiết tài sản trong hợp đồng (Detail 1..N — Chống trùng tài sản trong cùng HĐ)
CREATE TABLE IF NOT EXISTS "pawn_chitiethopdong" (
    "id"              INTEGER        NOT NULL PRIMARY KEY AUTOINCREMENT,
    "gia_dinh_gia"    DECIMAL(14, 0) NOT NULL CHECK ("gia_dinh_gia" >= 10000),
    "han_muc_tai_san" DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "ghi_chu"         VARCHAR(255)   NOT NULL DEFAULT '',
    "hop_dong_id"     BIGINT         NOT NULL REFERENCES "pawn_hopdong" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED,
    "tai_san_id"      BIGINT         NOT NULL REFERENCES "pawn_taisan" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED,
    UNIQUE ("hop_dong_id", "tai_san_id")
);

-- 10. Bảng Phiếu thu (Đóng lãi / Gia hạn, Chuộc tài sản, đối soát tự động qua SePay Webhook)
CREATE TABLE IF NOT EXISTS "pawn_phieuthu" (
    "id"           INTEGER        NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ma_phieu"     VARCHAR(30)    NOT NULL UNIQUE,
    "loai_thu"     VARCHAR(20)    NOT NULL CHECK ("loai_thu" IN ('DongLai', 'ChuocDo', 'PhiDichVu')),
    "tien_goc"     DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "tien_lai"     DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "phi_dich_vu"  DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "ly_do_phi"    VARCHAR(255)   NOT NULL DEFAULT '',
    "so_tien"      DECIMAL(14, 0) NOT NULL,
    "phuong_thuc"  VARCHAR(20)    NOT NULL DEFAULT 'TienMat' CHECK ("phuong_thuc" IN ('TienMat', 'ChuyenKhoan')),
    "ngay_thu"     DATETIME       NOT NULL,
    "ghi_chu"      TEXT           NOT NULL DEFAULT '',
    "hop_dong_id"  BIGINT         NOT NULL REFERENCES "pawn_hopdong" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED,
    "nhan_vien_id" BIGINT         NOT NULL REFERENCES "core_nhanvien" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED
);

-- 11. Bảng Biên bản Thanh lý tài sản quá hạn (Liên kết 1-1 với Hợp đồng, chỉ Quản lý duyệt)
CREATE TABLE IF NOT EXISTS "pawn_thanhly" (
    "id"                INTEGER        NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ngay_thanh_ly"     DATETIME       NOT NULL,
    "gia_ban"           DECIMAL(14, 0) NOT NULL CHECK ("gia_ban" >= 0),
    "tong_no_goc"       DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "tong_lai_chua_thu" DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "chi_phi_thanh_ly"  DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "tien_tra_khach"    DECIMAL(14, 0) NOT NULL DEFAULT 0,
    "ghi_chu"           TEXT           NOT NULL DEFAULT '',
    "hop_dong_id"       BIGINT         NOT NULL UNIQUE REFERENCES "pawn_hopdong" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED,
    "quan_ly_id"        BIGINT         NOT NULL REFERENCES "core_nhanvien" ("id") ON DELETE RESTRICT DEFERRABLE INITIALLY DEFERRED
);

-- =============================================================================
-- PHẦN 4: PHÂN HỆ SUPPORT — CỔNG KHÁCH HÀNG & TRỢ LÝ AI CSKH (3 BẢNG)
-- =============================================================================

-- 12. Bảng Kho tri thức Câu hỏi thường gặp (FAQ cho AI Gemini & Fallback từ khóa)
CREATE TABLE IF NOT EXISTS "support_cauhoithuonggap" (
    "id"          INTEGER          NOT NULL PRIMARY KEY AUTOINCREMENT,
    "cau_hoi"     VARCHAR(255)     NOT NULL,
    "tu_khoa"     VARCHAR(255)     NOT NULL,
    "cau_tra_loi" TEXT             NOT NULL,
    "thu_tu"      INTEGER UNSIGNED NOT NULL DEFAULT 0 CHECK ("thu_tu" >= 0),
    "hien_thi"    BOOL             NOT NULL DEFAULT 1
);

-- 13. Bảng Phiên Hội thoại CSKH (AI đang hỗ trợ / Chờ nhân viên / Nhân viên trả lời / Đã đóng)
CREATE TABLE IF NOT EXISTS "support_hoithoai" (
    "id"                   INTEGER          NOT NULL PRIMARY KEY AUTOINCREMENT,
    "ma_phien"             VARCHAR(64)      NOT NULL UNIQUE,
    "khach_hang_ten"       VARCHAR(150)     NOT NULL DEFAULT 'Khách vãng lai',
    "so_dien_thoai"        VARCHAR(15)      NOT NULL DEFAULT '',
    "trang_thai"           VARCHAR(20)      NOT NULL DEFAULT 'AI' CHECK ("trang_thai" IN ('AI', 'ChoNhanVien', 'NhanVienTraLoi', 'DaDong')),
    "so_lan_xac_minh_sai"  INTEGER UNSIGNED NOT NULL DEFAULT 0 CHECK ("so_lan_xac_minh_sai" >= 0),
    "ngay_tao"             DATETIME         NOT NULL,
    "cap_nhat_cuoi"        DATETIME         NOT NULL
);

-- 14. Bảng Lịch sử Tin nhắn trong từng phiên hội thoại CSKH
CREATE TABLE IF NOT EXISTS "support_tinnhan" (
    "id"           INTEGER     NOT NULL PRIMARY KEY AUTOINCREMENT,
    "nguoi_gui"    VARCHAR(20) NOT NULL CHECK ("nguoi_gui" IN ('Khach', 'AI', 'NhanVien')),
    "noi_dung"     TEXT        NOT NULL,
    "thoi_gian"    DATETIME    NOT NULL,
    "hoi_thoai_id" BIGINT      NOT NULL REFERENCES "support_hoithoai" ("id") ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
);

-- =============================================================================
-- PHẦN 5: CHỈ MỤC TỐI ƯU HÓA TRUY VẤN (INDEXES)
-- =============================================================================

CREATE INDEX IF NOT EXISTS "idx_pawn_taisan_chu_so_huu"       ON "pawn_taisan" ("chu_so_huu_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_taisan_loai_tai_san"     ON "pawn_taisan" ("loai_tai_san_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_hopdong_khach_hang"      ON "pawn_hopdong" ("khach_hang_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_hopdong_nhan_vien"       ON "pawn_hopdong" ("nhan_vien_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_hopdong_goi_lai"         ON "pawn_hopdong" ("goi_lai_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_hopdong_trang_thai_han"  ON "pawn_hopdong" ("trang_thai", "ngay_den_han");
CREATE INDEX IF NOT EXISTS "idx_pawn_cthd_hop_dong"           ON "pawn_chitiethopdong" ("hop_dong_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_cthd_tai_san"            ON "pawn_chitiethopdong" ("tai_san_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_phieuthu_hop_dong"       ON "pawn_phieuthu" ("hop_dong_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_phieuthu_nhan_vien"      ON "pawn_phieuthu" ("nhan_vien_id");
CREATE INDEX IF NOT EXISTS "idx_pawn_phieuthu_ngay_thu"       ON "pawn_phieuthu" ("ngay_thu");
CREATE INDEX IF NOT EXISTS "idx_pawn_thanhly_quan_ly"         ON "pawn_thanhly" ("quan_ly_id");
CREATE INDEX IF NOT EXISTS "idx_support_tinnhan_hoi_thoai"    ON "support_tinnhan" ("hoi_thoai_id");

COMMIT;
