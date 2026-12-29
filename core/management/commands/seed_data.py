from datetime import timedelta
from decimal import Decimal
import os
import secrets

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.models import NhanVien
from pawn.models import GoiLai, HopDong, KhachHang, LoaiTaiSan, TaiSan
from pawn.services import (
    chuoc_tai_san,
    dong_lai_gia_han,
    lap_hop_dong_cam,
    thanh_ly_hop_dong,
    tinh_phi_quan_ly_goi_y,
    tinh_tien_lai,
)
from support.models import CauHoiThuongGap


CAN_THO_CUSTOMERS = [
    ('Lê Minh Tuấn', '079095001234', '0912345678', '12 Đường 30/4, P. Xuân Khánh, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Phạm Thu Hà', '079198005678', '0987654321', '45 Nguyễn Văn Cừ, P. An Hòa, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Ngô Hoàng Nam', '079092009999', '0933445566', '88 Mậu Thân, P. An Nghiệp, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Nguyễn Hoàng Anh', '079095100001', '0903111001', '102 Đường 3/2, P. Hưng Lợi, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Trần Minh Khôi', '079096100002', '0903111002', '27 Trần Hưng Đạo, P. An Cư, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Lê Thị Ngọc Hân', '079197100003', '0903111003', '19 Lý Tự Trọng, P. An Phú, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Phạm Quốc Bảo', '079094100004', '0903111004', '56 Hùng Vương, P. Thới Bình, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Võ Thanh Tùng', '079093100005', '0903111005', '340 Nguyễn Văn Linh, P. An Khánh, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Đặng Thùy Linh', '079199100006', '0903111006', '77 Trần Phú, P. Cái Khế, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Bùi Văn Phúc', '079091100007', '0903111007', '15 Cách Mạng Tháng 8, P. An Thới, Q. Bình Thủy, TP. Cần Thơ'),
    ('Huỳnh Gia Huy', '079098100008', '0903111008', '63 Lê Hồng Phong, P. Trà Nóc, Q. Bình Thủy, TP. Cần Thơ'),
    ('Đỗ Phương Thảo', '079195100009', '0903111009', '210 Võ Nguyên Giáp, P. Phú Thứ, Q. Cái Răng, TP. Cần Thơ'),
    ('Ngô Đức Mạnh', '079092100010', '0903111010', '91 Phạm Hùng, P. Lê Bình, Q. Cái Răng, TP. Cần Thơ'),
    ('Lý Mỹ Duyên', '079196100011', '0903111011', '144 Trần Quang Diệu, P. Bình Thủy, Q. Bình Thủy, TP. Cần Thơ'),
    ('Phan Tấn Phát', '079095100012', '0903111012', '33 Nguyễn Đệ, P. An Hòa, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Trịnh Bảo Ngọc', '079198100013', '0903111013', '18 Hoàng Quốc Việt, P. An Bình, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Dương Văn Tài', '079090100014', '0903111014', '50 Tầm Vu, P. Hưng Lợi, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Mai Xuân Trường', '079097100015', '0903111015', '221 QL91, P. Châu Văn Liêm, Q. Ô Môn, TP. Cần Thơ'),
    ('Hồ Thị Kim Chi', '079194100016', '0903111016', '75 Phan Đình Phùng, P. Tân An, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Tạ Quang Vinh', '079093100017', '0903111017', '11 Trần Văn Khéo, P. Cái Khế, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Châu Ngọc Ánh', '079199100018', '0903111018', '28 Phạm Ngũ Lão, P. Thới Bình, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Lâm Quốc Hưng', '079096100019', '0903111019', '135 Đường 3/2, P. Hưng Lợi, Q. Ninh Kiều, TP. Cần Thơ'),
    ('Vương Thúy Vy', '079195100020', '0903111020', '64 Lý Thường Kiệt, P. Tân An, Q. Ninh Kiều, TP. Cần Thơ'),
]

# (ten_tai_san, loai_key, mo_ta, gia_dinh_gia, so_tien_vay, days_ago, action)
# action: 'active', 'extend', 'due_soon', 'overdue', 'redeem', 'liquidate'
SAMPLE_CONTRACTS = [
    ('iPhone 15 Pro Max 256GB', 'dt', 'Màu Titan tự nhiên, pin 96%, kèm hộp', 22000000, 15000000, 11, 'extend'),
    ('MacBook Air M2 2023', 'lt', 'RAM 16GB, SSD 256GB', 20000000, 12000000, 28, 'due_soon'),
    ('Honda Vision 2022', 'xm', 'Biển số 65B1-123.45, kèm cavet gốc', 25000000, 18000000, 40, 'overdue'),
    ('iPhone 15 Pro 128GB', 'dt', 'Màu Đen Titan, ngoại hình 99%', 21000000, 14000000, 6, 'active'),
    ('MacBook Pro M3 14 inch', 'lt', 'RAM 18GB, SSD 512GB, sạc zin', 35000000, 22000000, 13, 'extend'),
    ('Nhẫn vàng 9999 2 chỉ', 'vg', 'Vàng 9999 có giấy đảm bảo', 16000000, 12000000, 21, 'redeem'),
    ('Lenovo LOQ 15IAX9 RTX 3050', 'lt', 'Core i5-12450HX, RAM 16GB', 18000000, 11000000, 9, 'active'),
    ('Honda Air Blade 2023', 'xm', 'Biển số 65C1-456.78, chính chủ', 36000000, 25000000, 29, 'due_soon'),
    ('Samsung Galaxy S24 Ultra', 'dt', 'Bản 256GB, bút S-Pen đầy đủ', 22000000, 15000000, 36, 'overdue'),
    ('iPad Pro M2 11 inch', 'dt', 'Bản WiFi 128GB, màu Xám', 17000000, 9000000, 15, 'extend'),
    ('Yamaha Exciter 155 VVA', 'xm', 'Biển số 65E1-789.01, ODO 8.000km', 34000000, 20000000, 18, 'active'),
    ('Dây chuyền vàng 18K 3 chỉ', 'vg', 'Vàng 18K kèm hóa đơn tiệm vàng', 15000000, 11000000, 25, 'redeem'),
    ('Dell XPS 13 9315', 'lt', 'Core i7-1250U, RAM 16GB, SSD 512GB', 24000000, 15000000, 19, 'active'),
    ('iPhone 14 Pro 256GB', 'dt', 'Màu Tím Deep Purple, pin 91%', 14000000, 8500000, 8, 'active'),
    ('Honda SH Mode 2022', 'xm', 'Biển số 65B2-333.88, phanh ABS', 45000000, 32000000, 30, 'due_soon'),
    ('MacBook Air M1 256GB', 'lt', 'Màu Bạc, RAM 8GB, máy đẹp', 13000000, 8000000, 12, 'extend'),
    ('Lắc tay vàng 9999 1.5 chỉ', 'vg', 'Vàng 24K nguyên chất', 12000000, 9500000, 17, 'redeem'),
    ('Asus ROG Strix G15', 'lt', 'Ryzen 7, RTX 3060, màn 144Hz', 20000000, 13000000, 5, 'active'),
    ('iPhone 13 128GB', 'dt', 'Màu Hồng, pin 88%, nguyên áp', 10000000, 6500000, 42, 'liquidate'),
    ('Honda Wave Alpha 2023', 'xm', 'Biển số 65G1-246.80, xe mới', 14000000, 9000000, 10, 'active'),
    ('Apple Watch Ultra 2', 'dt', 'Viền Titan 49mm, dây Alpine Loop', 15000000, 9500000, 23, 'redeem'),
    ('ThinkPad X1 Carbon Gen 10', 'lt', 'Core i7-1260P, RAM 16GB, siêu nhẹ', 23000000, 14000000, 28, 'due_soon'),
    ('Nhẫn kim cương PNJ 14K', 'vg', 'Kèm giấy kiểm định PNJ gốc', 28000000, 20000000, 20, 'extend'),
]


class Command(BaseCommand):
    help = 'Khởi tạo dữ liệu mẫu Cần Thơ (23 khách hàng, 23 hợp đồng) để demo Đồ án 2.'

    @transaction.atomic
    def handle(self, *args, **options):
        grp_ql, _ = Group.objects.get_or_create(name='QuanLy')
        grp_nv, _ = Group.objects.get_or_create(name='NhanVien')

        ql_password = os.getenv('DEMO_MANAGER_PASSWORD', '').strip()
        nv_password = os.getenv('DEMO_STAFF_PASSWORD', '').strip()

        # Tài khoản Quản lý
        u_ql, created = User.objects.get_or_create(username='quanly')
        if created or ql_password:
            u_ql.set_password(ql_password or secrets.token_urlsafe(12))
            u_ql.is_staff = True
            u_ql.is_superuser = True
            u_ql.save()
        u_ql.groups.add(grp_ql)
        nv_ql, _ = NhanVien.objects.get_or_create(
            user=u_ql,
            defaults={
                'ho_ten': 'Nguyễn Văn Quản Lý',
                'so_dien_thoai': '0901000001',
                'chuc_vu': 'Chủ cửa hàng',
            },
        )

        # Tài khoản Nhân viên
        u_nv, created = User.objects.get_or_create(username='nhanvien')
        if created or nv_password:
            u_nv.set_password(nv_password or secrets.token_urlsafe(12))
            u_nv.save()
        u_nv.groups.add(grp_nv)
        nv_staff, _ = NhanVien.objects.get_or_create(
            user=u_nv,
            defaults={
                'ho_ten': 'Trần Thị Nhân Viên',
                'so_dien_thoai': '0901000002',
                'chuc_vu': 'Nhân viên quầy',
            },
        )

        # Loại tài sản
        loai_dt, _ = LoaiTaiSan.objects.get_or_create(
            ten_loai='Điện thoại / Tablet',
            defaults={'ty_le_cho_vay': Decimal('75.00'), 'mo_ta': 'iPhone, Samsung, iPad nguyên bản'},
        )
        loai_lt, _ = LoaiTaiSan.objects.get_or_create(
            ten_loai='Laptop',
            defaults={'ty_le_cho_vay': Decimal('70.00'), 'mo_ta': 'MacBook, Dell, ThinkPad, Asus'},
        )
        loai_xm, _ = LoaiTaiSan.objects.get_or_create(
            ten_loai='Xe máy',
            defaults={'ty_le_cho_vay': Decimal('80.00'), 'mo_ta': 'Xe máy chính chủ kèm cavet gốc'},
        )
        loai_vg, _ = LoaiTaiSan.objects.get_or_create(
            ten_loai='Vàng / Trang sức',
            defaults={'ty_le_cho_vay': Decimal('85.00'), 'mo_ta': 'Vàng 9999, vàng 18K có hóa đơn'},
        )
        loai_map = {'dt': loai_dt, 'lt': loai_lt, 'xm': loai_xm, 'vg': loai_vg}

        # Gói lãi (lãi suất cơ bản tối đa 1.64%/tháng, phí quản lý tách riêng)
        goi_tren_10, _ = GoiLai.objects.get_or_create(
            ten_goi='Từ 10 triệu (Lãi 1,60% + Phí 2,40% = 4,0%/tháng)',
            defaults={
                'lai_suat_thang': Decimal('1.60'),
                'ky_han_ngay': 30,
                'mo_ta': 'Áp dụng cho khoản vay từ 10.000.000 đ trở lên',
            },
        )
        goi_duoi_10, _ = GoiLai.objects.get_or_create(
            ten_goi='Dưới 10 triệu (Lãi 1,60% + Phí 2,80% = 4,4%/tháng)',
            defaults={
                'lai_suat_thang': Decimal('1.60'),
                'ky_han_ngay': 30,
                'mo_ta': 'Áp dụng cho khoản vay dưới 10.000.000 đ',
            },
        )

        # 23 Khách hàng & 23 Hợp đồng mẫu tại Cần Thơ (chỉ tạo nếu CSDL chưa có hợp đồng)
        if not HopDong.objects.exists():
            today = timezone.localdate()
            for idx, (ho_ten, cccd, sdt, dia_chi) in enumerate(CAN_THO_CUSTOMERS):
                kh, _ = KhachHang.objects.get_or_create(
                    cccd=cccd,
                    defaults={
                        'ho_ten': ho_ten,
                        'so_dien_thoai': sdt,
                        'dia_chi': dia_chi,
                    },
                )
                ten_ts, loai_key, mo_ta, dinh_gia, tien_vay, days_ago, action = SAMPLE_CONTRACTS[idx]
                ts = TaiSan.objects.create(
                    ten_tai_san=ten_ts,
                    loai_tai_san=loai_map[loai_key],
                    chu_so_huu=kh,
                    mo_ta=mo_ta,
                    trang_thai=TaiSan.TrangThai.DA_TRA,
                )
                goi = goi_tren_10 if tien_vay >= 10000000 else goi_duoi_10
                nv = nv_ql if idx % 2 == 0 else nv_staff
                ngay_cam = today - timedelta(days=days_ago)

                hd = lap_hop_dong_cam(
                    khach_hang=kh,
                    nhan_vien=nv,
                    goi_lai=goi,
                    so_tien_vay=Decimal(str(tien_vay)),
                    ngay_cam=ngay_cam,
                    items=[{
                        'tai_san': ts,
                        'gia_dinh_gia': Decimal(str(dinh_gia)),
                        'ghi_chu': 'Niêm phong tại quầy' if idx == 0 else '',
                    }],
                )

                if action == 'extend':
                    ngay_thu = today - timedelta(days=2)
                    lai, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi, ngay_thu)
                    phi = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, lai, so_ngay)
                    dong_lai_gia_han(
                        hop_dong=hd,
                        nhan_vien=nv,
                        phi_dich_vu=phi,
                        ly_do_phi='Phí quản lý, bảo quản kho & thẩm định',
                        ngay_thu=ngay_thu,
                    )
                elif action == 'redeem':
                    ngay_thu = today - timedelta(days=1)
                    lai, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi, ngay_thu)
                    phi = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, lai, so_ngay)
                    chuoc_tai_san(
                        hop_dong=hd,
                        nhan_vien=nv,
                        phi_dich_vu=phi,
                        ly_do_phi='Phí quản lý, bảo quản kho & thẩm định',
                        ngay_thu=ngay_thu,
                    )
                elif action == 'overdue':
                    hd.trang_thai = HopDong.TrangThai.QUA_HAN
                    hd.save(update_fields=['trang_thai'])
                elif action == 'liquidate':
                    hd.trang_thai = HopDong.TrangThai.QUA_HAN
                    hd.da_bao_khach_thanh_ly = True
                    hd.save(update_fields=['trang_thai', 'da_bao_khach_thanh_ly'])
                    thanh_ly_hop_dong(
                        hop_dong=hd,
                        quan_ly=nv_ql,
                        gia_ban=Decimal('8500000'),
                        chi_phi_thanh_ly=Decimal('200000'),
                        ghi_chu='Đã thông báo khách và thanh lý đúng quy định',
                    )

        # Câu hỏi thường gặp (AI-06 & AI-07)
        faqs = [
            (
                'Lãi suất cầm đồ tại cửa hàng là bao nhiêu?',
                'lai suat, bao nhieu, phan tram, goi lai',
                'Cửa hàng áp dụng mức lãi suất cơ bản không quá 1,60%/tháng (tuân thủ trần 1,64%/tháng ~ 20%/năm theo Điều 468 Bộ luật Dân sự 2015). Tổng lãi + phí quản lý trọn gói từ 4,0%/tháng (khoản vay từ 10 triệu) đến 4,4%/tháng (dưới 10 triệu).',
                1,
            ),
            (
                'Cần mang theo giấy tờ gì khi đi cầm đồ?',
                'giay to, thu tuc, cccd, cmnd, can gi',
                'Bạn chỉ cần mang theo CCCD gắn chip bản gốc còn hiệu lực và tài sản cần cầm (kèm cavet gốc/hóa đơn nếu có). Thủ tục định giá và giải ngân hoàn tất trong khoảng 15 phút.',
                2,
            ),
            (
                'Giờ mở cửa và địa chỉ của cửa hàng như thế nào?',
                'gio mo cua, may gio, thu may, chu nhat, dia chi',
                'Cầm Đồ Hoàng Long tại 02 Đường A2, KDC 91B, P. Ninh Kiều, TP. Cần Thơ (Hotline: 0944.006.013) mở cửa từ 08:00 đến 20:00 tất cả các ngày trong tuần (kể cả Thứ 7 và Chủ Nhật).',
                3,
            ),
            (
                'Tài sản cầm cố có được bảo quản an toàn không?',
                'bao quan, niem phong, an toan, mat mat',
                '100% tài sản được niêm phong bằng tem vỡ trước mặt khách hàng, có chữ ký xác nhận và bảo quản trong kho chuyên dụng có camera an ninh 24/7.',
                4,
            ),
        ]
        for q, kw, ans, order in faqs:
            CauHoiThuongGap.objects.get_or_create(
                cau_hoi=q,
                defaults={'tu_khoa': kw, 'cau_tra_loi': ans, 'thu_tu': order, 'hien_thi': True},
            )

        self.stdout.write(self.style.SUCCESS('Đã khởi tạo dữ liệu mẫu Cần Thơ (23 KH, 23 HĐ) thành công!'))
