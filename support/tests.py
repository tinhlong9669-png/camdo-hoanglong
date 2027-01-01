from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import NhanVien
from pawn.models import GoiLai, KhachHang, LoaiTaiSan, TaiSan
from pawn.services import lap_hop_dong_cam
from support.ai_service import (
    kiem_tra_xac_minh_hop_dong,
    process_customer_message,
    tool_tinh_chi_phi_cam_do,
    tool_uoc_tinh_vay,
)
from support.models import CauHoiThuongGap, HoiThoai


@override_settings(GEMINI_API_KEY='')
class SupportAITests(TestCase):
    def setUp(self):
        grp_nv, _ = Group.objects.get_or_create(name='NhanVien')
        u = User.objects.create_user(username='nv_ai', password='Password@123')
        u.groups.add(grp_nv)
        nv = NhanVien.objects.create(user=u, ho_ten='NV AI')
        loai = LoaiTaiSan.objects.create(ten_loai='Điện thoại', ty_le_cho_vay=Decimal('75.00'))
        goi = GoiLai.objects.create(ten_goi='Chuẩn', lai_suat_thang=Decimal('1.50'), ky_han_ngay=30)
        kh = KhachHang.objects.create(
            ho_ten='Khách Test',
            cccd='079095008888',
            so_dien_thoai='0911223344',
            dia_chi='HCM',
        )
        ts = TaiSan.objects.create(
            ten_tai_san='iPhone 15',
            loai_tai_san=loai,
            chu_so_huu=kh,
            trang_thai=TaiSan.TrangThai.DA_TRA,
        )
        self.hd = lap_hop_dong_cam(
            khach_hang=kh,
            nhan_vien=nv,
            goi_lai=goi,
            so_tien_vay=Decimal('10000000'),
            ngay_cam=timezone.localdate(),
            items=[{'tai_san': ts, 'gia_dinh_gia': Decimal('20000000')}],
        )
        CauHoiThuongGap.objects.create(
            cau_hoi='Lãi suất bao nhiêu?',
            tu_khoa='lai suat, bao nhieu',
            cau_tra_loi='Lãi suất tối đa 1.64%/tháng.',
            hien_thi=True,
        )
        self.ht = HoiThoai.objects.create(ma_phien='test-session-1')

    def test_fallback_faq_va_luu_lich_su(self):
        res = process_customer_message(self.ht, 'Lãi suất hiện tại bao nhiêu?')
        self.assertIn('1.64%', res['reply'])
        self.assertEqual(self.ht.tin_nhans.count(), 2)

    def test_xac_minh_hop_dong_va_gioi_han_3_lan(self):
        ok, msg = kiem_tra_xac_minh_hop_dong(self.ht, self.hd.ma_hop_dong, '0911223344', '8888')
        self.assertTrue(ok)
        self.assertIn(self.hd.ma_hop_dong, msg)

        for _ in range(3):
            ok_fail, _ = kiem_tra_xac_minh_hop_dong(self.ht, self.hd.ma_hop_dong, '0911223344', '0000')
            self.assertFalse(ok_fail)

        ok_locked, lock_msg = kiem_tra_xac_minh_hop_dong(self.ht, self.hd.ma_hop_dong, '0911223344', '8888')
        self.assertFalse(ok_locked)
        self.assertIn('quá 3 lần', lock_msg)

    def test_fallback_uoc_tinh_khoan_vay_va_tu_viet_tat(self):
        res1 = process_customer_message(self.ht, 'đt 15 pro max cầm được nhiêu')
        self.assertIn('75.00%', res1['reply'])

        res2 = process_customer_message(self.ht, 'điện thoại giá 20 triệu cầm được bao nhiêu')
        self.assertIn('15,000,000', res2['reply'])

        est = tool_uoc_tinh_vay('điện thoại', 20000000, 30)
        self.assertEqual(est['ty_le_cho_vay_phan_tram'], 75.0)
        self.assertEqual(est['han_muc_du_kien_vnd'], 15000000)
        self.assertEqual(est['tong_lai_va_phi_du_kien_vnd'], 600000)

        cp10 = tool_tinh_chi_phi_cam_do(10000000, 30)
        self.assertEqual(cp10['tong_lai_va_phi_thuc_dong_vnd'], 400000)
        res_lai_10 = process_customer_message(self.ht, 'cầm 10tr lãi suất bao nhiêu')
        self.assertIn('400,000', res_lai_10['reply'])

    def test_trang_tra_cuu_khach_hang_va_vietqr(self):
        client = Client(HTTP_HOST='127.0.0.1:8000')
        self.assertEqual(client.get(reverse('support:tra_cuu')).status_code, 200)
        # Chưa xác minh thì chặn ảnh VietQR (403)
        self.assertEqual(client.get(reverse('support:tra_cuu_qr', args=[self.hd.pk])).status_code, 403)

        resp = client.post(reverse('support:tra_cuu'), {
            'ma_hop_dong': self.hd.ma_hop_dong,
            'so_dien_thoai': '0911223344',
            'cccd_4_so': '8888',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.hd.ma_hop_dong)
        self.assertContains(resp, 'iPhone 15')

        qr_resp = client.get(reverse('support:tra_cuu_qr', args=[self.hd.pk]) + '?loai=chuoc_do')
        self.assertEqual(qr_resp.status_code, 200)
        self.assertEqual(qr_resp['Content-Type'], 'image/png')

        # Kiểm tra khóa sau 3 lần sai
        c_fail = Client(HTTP_HOST='127.0.0.1:8000')
        for _ in range(3):
            c_fail.post(reverse('support:tra_cuu'), {
                'ma_hop_dong': self.hd.ma_hop_dong,
                'so_dien_thoai': '0911223344',
                'cccd_4_so': '0000',
            })
        locked_resp = c_fail.post(reverse('support:tra_cuu'), {
            'ma_hop_dong': self.hd.ma_hop_dong,
            'so_dien_thoai': '0911223344',
            'cccd_4_so': '8888',
        })
        self.assertContains(locked_resp, 'quá 3 lần')

    def test_bao_da_chuyen_khoan_tu_trang_tra_cuu_vao_hang_cho_cskh(self):
        client = Client(HTTP_HOST='127.0.0.1:8000')
        notify_url = reverse('support:tra_cuu_bao_ck', args=[self.hd.pk])

        # Chưa xác minh 3 lớp -> chặn 403
        unauth_resp = client.post(notify_url, {'loai': 'dong_lai'})
        self.assertEqual(unauth_resp.status_code, 403)

        # Xác minh 3 lớp hợp lệ
        lookup_resp = client.post(reverse('support:tra_cuu'), {
            'ma_hop_dong': self.hd.ma_hop_dong,
            'so_dien_thoai': '0911223344',
            'cccd_4_so': '8888',
        })
        self.assertContains(lookup_resp, 'Tôi đã chuyển khoản (Báo nhân viên kiểm tra)')

        # Bấm báo đã chuyển khoản đóng lãi -> đẩy thẳng vào hàng chờ CSKH
        ok_resp = client.post(notify_url, {'loai': 'dong_lai'})
        self.assertEqual(ok_resp.status_code, 200)
        data = ok_resp.json()
        self.assertTrue(data['ok'])

        ht_queued = HoiThoai.objects.filter(
            trang_thai=HoiThoai.TrangThai.CHO_NHAN_VIEN,
            so_dien_thoai='0911223344',
        ).first()
        self.assertIsNotNone(ht_queued)
        self.assertIn(self.hd.ma_hop_dong, ht_queued.khach_hang_ten)
        self.assertTrue(
            ht_queued.tin_nhans.filter(noi_dung__icontains=self.hd.ma_hop_dong).exists()
        )
