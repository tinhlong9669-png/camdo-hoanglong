from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import NhanVien
from pawn.models import GoiLai, KhachHang, LoaiTaiSan, PhieuThu, TaiSan
from pawn.services import dong_lai_gia_han, lap_hop_dong_cam


class BaoCaoDoanhThuPdfTests(TestCase):
    def setUp(self):
        grp_ql, _ = Group.objects.get_or_create(name='QuanLy')
        grp_nv, _ = Group.objects.get_or_create(name='NhanVien')

        self.user_ql = User.objects.create_user(username='ql_bc', password='Password@123')
        self.user_ql.groups.add(grp_ql)
        self.nv_ql = NhanVien.objects.create(user=self.user_ql, ho_ten='Quản Lý Báo Cáo')

        self.user_nv = User.objects.create_user(username='nv_bc', password='Password@123')
        self.user_nv.groups.add(grp_nv)
        self.nv_staff = NhanVien.objects.create(user=self.user_nv, ho_ten='Nhân Viên Báo Cáo')

        loai = LoaiTaiSan.objects.create(ten_loai='Laptop BC', ty_le_cho_vay=Decimal('70.00'))
        goi = GoiLai.objects.create(ten_goi='Gói BC 1.6%', lai_suat_thang=Decimal('1.60'), ky_han_ngay=30)
        kh = KhachHang.objects.create(
            ho_ten='Trần Văn Báo Cáo',
            cccd='092099001234',
            so_dien_thoai='0909888777',
            dia_chi='Q. Ninh Kiều, TP. Cần Thơ',
        )
        ts = TaiSan.objects.create(
            ten_tai_san='Dell XPS Báo Cáo',
            loai_tai_san=loai,
            chu_so_huu=kh,
            trang_thai=TaiSan.TrangThai.DA_TRA,
        )
        self.hd = lap_hop_dong_cam(
            khach_hang=kh,
            nhan_vien=self.nv_staff,
            goi_lai=goi,
            so_tien_vay=Decimal('10000000'),
            ngay_cam=timezone.localdate() - timedelta(days=15),
            items=[{'tai_san': ts, 'gia_dinh_gia': Decimal('20000000')}],
        )
        dong_lai_gia_han(
            hop_dong=self.hd,
            nhan_vien=self.nv_ql,
            phuong_thuc=PhieuThu.PhuongThuc.CHUYEN_KHOAN,
            phi_dich_vu=Decimal('170000'),
            ly_do_phi='Phí quản lý, trượt giá & thẩm định',
        )

    def test_xuat_bao_cao_doanh_thu_pdf_phan_quyen_va_noi_dung(self):
        # Nhân viên thường bị chặn 403
        client_nv = Client(HTTP_HOST='127.0.0.1:8000')
        client_nv.login(username='nv_bc', password='Password@123')
        self.assertEqual(client_nv.get(reverse('core:xuat_bao_cao_pdf')).status_code, 403)

        # Quản lý thấy nút Xuất PDF trên trang báo cáo và tải được PDF hợp lệ
        client_ql = Client(HTTP_HOST='127.0.0.1:8000')
        client_ql.login(username='ql_bc', password='Password@123')

        page_resp = client_ql.get(reverse('core:bao_cao_doanh_thu'))
        self.assertEqual(page_resp.status_code, 200)
        self.assertContains(page_resp, 'Xuất PDF')
        self.assertContains(page_resp, reverse('core:xuat_bao_cao_pdf'))

        for mode in ('month', 'day'):
            pdf_resp = client_ql.get(reverse('core:xuat_bao_cao_pdf') + f'?mode={mode}')
            self.assertEqual(pdf_resp.status_code, 200)
            self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')
            self.assertIn('bao_cao_doanh_thu_', pdf_resp['Content-Disposition'])
            self.assertTrue(pdf_resp.content.startswith(b'%PDF'))
            self.assertGreater(len(pdf_resp.content), 1000)
