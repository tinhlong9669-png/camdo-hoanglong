from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import NhanVien
from pawn.models import GoiLai, HopDong, KhachHang, LoaiTaiSan, TaiSan
from pawn.services import (
    chuoc_tai_san,
    dong_lai_gia_han,
    lap_hop_dong_cam,
    thanh_ly_hop_dong,
    tinh_han_muc_tai_san,
    tinh_tien_lai,
)


class PawnBusinessTests(TestCase):
    def setUp(self):
        grp_ql, _ = Group.objects.get_or_create(name='QuanLy')
        grp_nv, _ = Group.objects.get_or_create(name='NhanVien')

        self.user_ql = User.objects.create_user(username='ql_test', password='Password@123')
        self.user_ql.groups.add(grp_ql)
        self.nv_ql = NhanVien.objects.create(user=self.user_ql, ho_ten='Quản Lý Test')

        self.user_nv = User.objects.create_user(username='nv_test', password='Password@123')
        self.user_nv.groups.add(grp_nv)
        self.nv_staff = NhanVien.objects.create(user=self.user_nv, ho_ten='Nhân Viên Test')

        self.loai = LoaiTaiSan.objects.create(ten_loai='Laptop', ty_le_cho_vay=Decimal('70.00'))
        self.goi = GoiLai.objects.create(ten_goi='Gói 1.5%', lai_suat_thang=Decimal('1.50'), ky_han_ngay=30)
        self.kh = KhachHang.objects.create(
            ho_ten='Nguyễn Văn A',
            cccd='079095001111',
            so_dien_thoai='0909123456',
            dia_chi='TP.HCM',
        )
        self.ts = TaiSan.objects.create(
            ten_tai_san='MacBook Pro',
            loai_tai_san=self.loai,
            chu_so_huu=self.kh,
            trang_thai=TaiSan.TrangThai.DA_TRA,
        )

    def test_goi_lai_khong_vuot_1_64_phan_tram(self):
        goi_sai = GoiLai(ten_goi='Gói Quá Trần', lai_suat_thang=Decimal('1.80'), ky_han_ngay=30)
        with self.assertRaises(ValidationError):
            goi_sai.full_clean()

    def test_tinh_tien_lai_toi_thieu_1_ngay_va_cong_thuc_30_ngay(self):
        today = timezone.localdate()
        lai_0, so_ngay_0 = tinh_tien_lai(Decimal('10000000'), Decimal('1.50'), today, today)
        self.assertEqual(so_ngay_0, 1)
        self.assertEqual(lai_0, Decimal('5000'))  # 10,000,000 * 1.5% * 1 / 30 = 5,000

        lai_30, so_ngay_30 = tinh_tien_lai(
            Decimal('10000000'), Decimal('1.50'), today - timedelta(days=30), today
        )
        self.assertEqual(so_ngay_30, 30)
        self.assertEqual(lai_30, Decimal('150000'))

    def test_han_muc_vay_va_chan_vuot_han_muc(self):
        han_muc = tinh_han_muc_tai_san(Decimal('20000000'), Decimal('70.00'))
        self.assertEqual(han_muc, Decimal('14000000'))

        with self.assertRaises(ValidationError):
            lap_hop_dong_cam(
                khach_hang=self.kh,
                nhan_vien=self.nv_staff,
                goi_lai=self.goi,
                so_tien_vay=Decimal('15000000'),  # > 14,000,000
                ngay_cam=timezone.localdate(),
                items=[{'tai_san': self.ts, 'gia_dinh_gia': Decimal('20000000')}],
            )

    def test_mot_tai_san_chi_thuoc_mot_hop_dong_hieu_luc(self):
        lap_hop_dong_cam(
            khach_hang=self.kh,
            nhan_vien=self.nv_staff,
            goi_lai=self.goi,
            so_tien_vay=Decimal('10000000'),
            ngay_cam=timezone.localdate(),
            items=[{'tai_san': self.ts, 'gia_dinh_gia': Decimal('20000000')}],
        )
        with self.assertRaises(ValidationError):
            lap_hop_dong_cam(
                khach_hang=self.kh,
                nhan_vien=self.nv_staff,
                goi_lai=self.goi,
                so_tien_vay=Decimal('5000000'),
                ngay_cam=timezone.localdate(),
                items=[{'tai_san': self.ts, 'gia_dinh_gia': Decimal('20000000')}],
            )

    def test_dong_lai_va_chuoc_tai_san(self):
        ngay_cam = timezone.localdate() - timedelta(days=10)
        hd = lap_hop_dong_cam(
            khach_hang=self.kh,
            nhan_vien=self.nv_staff,
            goi_lai=self.goi,
            so_tien_vay=Decimal('10000000'),
            ngay_cam=ngay_cam,
            items=[{'tai_san': self.ts, 'gia_dinh_gia': Decimal('20000000')}],
        )
        han_cu = hd.ngay_den_han
        phieu_lai, _ = dong_lai_gia_han(hop_dong=hd, nhan_vien=self.nv_staff)
        hd.refresh_from_db()
        self.assertEqual(phieu_lai.tien_lai, Decimal('50000'))  # 10 ngày * 5000
        self.assertEqual(hd.ngay_den_han, han_cu + timedelta(days=30))

        phieu_chuoc, _ = chuoc_tai_san(hop_dong=hd, nhan_vien=self.nv_staff)
        hd.refresh_from_db()
        self.ts.refresh_from_db()
        self.assertEqual(hd.trang_thai, HopDong.TrangThai.DA_CHUOC)
        self.assertEqual(self.ts.trang_thai, TaiSan.TrangThai.DA_TRA)
        self.assertEqual(phieu_chuoc.tien_goc, Decimal('10000000'))

    def test_thanh_ly_chi_quan_ly_va_tra_tien_thua(self):
        ngay_cam = timezone.localdate() - timedelta(days=40)
        hd = lap_hop_dong_cam(
            khach_hang=self.kh,
            nhan_vien=self.nv_staff,
            goi_lai=self.goi,
            so_tien_vay=Decimal('10000000'),
            ngay_cam=ngay_cam,
            items=[{'tai_san': self.ts, 'gia_dinh_gia': Decimal('20000000')}],
        )
        hd.trang_thai = HopDong.TrangThai.QUA_HAN
        hd.da_bao_khach_thanh_ly = True
        hd.save()

        # Nhân viên thường không được thanh lý
        with self.assertRaises(ValidationError):
            thanh_ly_hop_dong(hop_dong=hd, quan_ly=self.nv_staff, gia_ban=Decimal('15000000'))

        # Không cho thanh lý vượt quá tổng định giá tài sản
        with self.assertRaises(ValidationError):
            thanh_ly_hop_dong(hop_dong=hd, quan_ly=self.nv_ql, gia_ban=Decimal('25000000'))

        tl = thanh_ly_hop_dong(
            hop_dong=hd,
            quan_ly=self.nv_ql,
            gia_ban=Decimal('15000000'),
            chi_phi_thanh_ly=Decimal('500000'),
        )
        hd.refresh_from_db()
        self.ts.refresh_from_db()
        self.assertEqual(hd.trang_thai, HopDong.TrangThai.DA_THANH_LY)
        self.assertEqual(self.ts.trang_thai, TaiSan.TrangThai.DA_THANH_LY)
        # 40 ngày lãi = 200,000 -> thừa = 15,000,000 - 10,000,000 - 200,000 - 500,000 = 4,300,000
        self.assertEqual(tl.tien_tra_khach, Decimal('4300000'))

    def test_phan_quyen_403_nhan_vien_vao_quan_ly_nhan_vien(self):
        client = Client(HTTP_HOST='127.0.0.1:8000')
        client.login(username='nv_test', password='Password@123')
        self.assertEqual(client.get(reverse('core:nhan_vien_list')).status_code, 403)
        self.assertEqual(client.get(reverse('core:bao_cao_doanh_thu')).status_code, 403)
        self.assertEqual(client.get(reverse('pawn:goi_lai_create')).status_code, 403)

    def test_form_khach_hang_chan_cccd_sdt_co_chu(self):
        from pawn.forms import KhachHangForm
        form = KhachHangForm(data={
            'ho_ten': 'Test', 'cccd': '0920abc12345', 'so_dien_thoai': '09xx123456', 'dia_chi': 'Cần Thơ',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('cccd', form.errors)
        self.assertIn('so_dien_thoai', form.errors)
        self.assertEqual(form.fields['cccd'].widget.attrs.get('inputmode'), 'numeric')

    def test_gioi_han_dang_nhap_sai_5_lan(self):
        client = Client(HTTP_HOST='127.0.0.1:8000')
        for _ in range(5):
            client.post(reverse('core:login'), {'username': 'nv_test', 'password': 'WrongPassword'})
        resp = client.post(reverse('core:login'), {'username': 'nv_test', 'password': 'Password@123'})
        self.assertContains(resp, 'quá 5 lần')
