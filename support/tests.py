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

    @override_settings(SEPAY_WEBHOOK_TOKEN='sepay-secret-2027', DEBUG=False)
    def test_sepay_webhook_dong_lai_tu_dong_gach_don_va_chong_trung(self):
        import json
        from datetime import timedelta
        from pawn.models import PhieuThu
        from pawn.services import tinh_phi_quan_ly_goi_y, tinh_tien_lai

        client = Client(HTTP_HOST='127.0.0.1:8000')
        status_url = reverse('support:tra_cuu_payment_status', args=[self.hd.pk])
        webhook_url = reverse('support:sepay_webhook')

        # Chưa xác minh 3 lớp -> chặn API kiểm tra trạng thái thanh toán (403)
        self.assertEqual(client.get(status_url).status_code, 403)

        # Xác minh 3 lớp hợp lệ: không còn nút báo nhân viên cũ, hiển thị chế độ SePay tự động
        lookup_resp = client.post(reverse('support:tra_cuu'), {
            'ma_hop_dong': self.hd.ma_hop_dong,
            'so_dien_thoai': '0911223344',
            'cccd_4_so': '8888',
        })
        self.assertEqual(lookup_resp.status_code, 200)
        self.assertNotContains(lookup_resp, 'Tôi đã chuyển khoản (Báo nhân viên kiểm tra)')
        self.assertContains(lookup_resp, 'SePay')

        # Trước khi SePay bắn webhook: chưa phát sinh phiếu thu mới
        pre_status = client.get(status_url + '?after_id=0').json()
        self.assertTrue(pre_status['ok'])
        self.assertFalse(pre_status['settled'])

        tien_lai, so_ngay = tinh_tien_lai(self.hd.so_tien_vay, self.hd.lai_suat_chot, self.hd.ngay_tinh_lai_cuoi)
        phi_dv = tinh_phi_quan_ly_goi_y(self.hd.so_tien_vay, tien_lai, so_ngay)
        so_tien_can_dong = int(tien_lai + phi_dv)
        han_cu = self.hd.ngay_den_han

        # Sai token SePay -> bị chặn 403
        bad_auth_resp = client.post(
            webhook_url,
            data=json.dumps({
                'id': 90001,
                'transferType': 'in',
                'transferAmount': so_tien_can_dong,
                'content': f'{self.hd.ma_hop_dong} DONG LAI',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Apikey wrong-token',
        )
        self.assertEqual(bad_auth_resp.status_code, 403)

        # Chuyển thiếu tiền -> từ chối gạch đơn (400), không tạo phiếu thu
        underpay_resp = client.post(
            webhook_url,
            data=json.dumps({
                'id': 90002,
                'transferType': 'in',
                'transferAmount': max(1000, so_tien_can_dong - 10000),
                'content': f'{self.hd.ma_hop_dong} DONG LAI',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Apikey sepay-secret-2027',
        )
        self.assertEqual(underpay_resp.status_code, 400)
        self.assertEqual(PhieuThu.objects.filter(hop_dong=self.hd).count(), 0)

        # Ngân hàng bắn biến động số dư hợp lệ (kể cả khi mất dấu gạch ngang trong mã HĐ)
        ma_hd_khong_gach = self.hd.ma_hop_dong.replace('-', '')
        ok_resp = client.post(
            webhook_url,
            data=json.dumps({
                'id': 92704,
                'gateway': 'Vietcombank',
                'accountNumber': '9944006013',
                'transferType': 'in',
                'transferAmount': so_tien_can_dong,
                'referenceCode': 'MBVCB.3278907687',
                'content': f'MBVCB.3278907687.{ma_hd_khong_gach} DONGLAI',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Apikey sepay-secret-2027',
        )
        self.assertEqual(ok_resp.status_code, 200)
        ok_data = ok_resp.json()
        self.assertTrue(ok_data['success'])
        self.assertEqual(ok_data['action'], 'dong_lai')

        self.hd.refresh_from_db()
        self.assertEqual(self.hd.ngay_den_han, han_cu + timedelta(days=self.hd.ky_han_chot))
        self.assertEqual(PhieuThu.objects.filter(hop_dong=self.hd).count(), 1)
        pt = PhieuThu.objects.get(hop_dong=self.hd)
        self.assertEqual(pt.phuong_thuc, PhieuThu.PhuongThuc.CHUYEN_KHOAN)
        self.assertEqual(pt.loai_thu, PhieuThu.LoaiThu.DONG_LAI)

        # Không đẩy tin nhắn rác vào hàng chờ CSKH
        self.assertFalse(HoiThoai.objects.filter(trang_thai=HoiThoai.TrangThai.CHO_NHAN_VIEN).exists())

        # Trang tra cứu polling nhận diện đã tự gạch đơn thành công
        post_status = client.get(status_url + '?after_id=0').json()
        self.assertTrue(post_status['settled'])
        self.assertEqual(post_status['latest_phieu']['ma_phieu'], pt.ma_phieu)

        # SePay bắn trùng lại cùng id 92704 -> Idempotent (không tạo phiếu thu thứ 2)
        dup_resp = client.post(
            webhook_url,
            data=json.dumps({
                'id': 92704,
                'transferType': 'in',
                'transferAmount': so_tien_can_dong,
                'content': f'{self.hd.ma_hop_dong} DONG LAI',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Apikey sepay-secret-2027',
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertTrue(dup_resp.json()['duplicate'])
        self.assertEqual(PhieuThu.objects.filter(hop_dong=self.hd).count(), 1)

    @override_settings(SEPAY_WEBHOOK_TOKEN='sepay-secret-2027', DEBUG=False)
    def test_sepay_webhook_chuoc_do_tu_dong_tat_toan(self):
        import json
        from pawn.models import HopDong, PhieuThu
        from pawn.services import tinh_phi_quan_ly_goi_y, tinh_tien_lai

        client = Client(HTTP_HOST='127.0.0.1:8000')
        tien_lai, so_ngay = tinh_tien_lai(self.hd.so_tien_vay, self.hd.lai_suat_chot, self.hd.ngay_tinh_lai_cuoi)
        phi_dv = tinh_phi_quan_ly_goi_y(self.hd.so_tien_vay, tien_lai, so_ngay)
        tong_chuoc = int(self.hd.so_tien_vay + tien_lai + phi_dv)

        resp = client.post(
            reverse('support:sepay_webhook'),
            data=json.dumps({
                'id': 92705,
                'gateway': 'Vietcombank',
                'accountNumber': '9944006013',
                'transferType': 'in',
                'transferAmount': tong_chuoc,
                'referenceCode': 'VCB.99887766',
                'content': f'{self.hd.ma_hop_dong} CHUOC DO',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Apikey sepay-secret-2027',
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['action'], 'chuoc_do')

        self.hd.refresh_from_db()
        self.assertEqual(self.hd.trang_thai, HopDong.TrangThai.DA_CHUOC)
        for ct in self.hd.chi_tiets.select_related('tai_san').all():
            self.assertEqual(ct.tai_san.trang_thai, TaiSan.TrangThai.DA_TRA)

        pt = PhieuThu.objects.get(hop_dong=self.hd)
        self.assertEqual(pt.loai_thu, PhieuThu.LoaiThu.CHUOC_DO)
        self.assertEqual(int(pt.so_tien), tong_chuoc)

    @override_settings(SEPAY_WEBHOOK_TOKEN='', DEBUG=True)
    def test_sepay_webhook_ho_tro_dinh_dang_v2_credit_va_debug_khong_token(self):
        import json
        from pawn.models import PhieuThu
        from pawn.services import tinh_phi_quan_ly_goi_y, tinh_tien_lai

        client = Client(HTTP_HOST='127.0.0.1:8000')
        tien_lai, so_ngay = tinh_tien_lai(self.hd.so_tien_vay, self.hd.lai_suat_chot, self.hd.ngay_tinh_lai_cuoi)
        phi_dv = tinh_phi_quan_ly_goi_y(self.hd.so_tien_vay, tien_lai, so_ngay)
        so_tien_can_dong = int(tien_lai + phi_dv)

        # SePay v2 / OneQR gửi snake_case + transfer_type="credit" và có thể kèm header Apikey khi local chưa đặt SEPAY_WEBHOOK_TOKEN
        resp = client.post(
            reverse('support:sepay_webhook'),
            data=json.dumps({
                'id': 99881,
                'gateway': 'Vietcombank',
                'account_number': '9944006013',
                'transfer_type': 'credit',
                'amount': so_tien_can_dong,
                'reference_code': 'FT2700299881',
                'content': f'{self.hd.ma_hop_dong} DONG LAI',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION='Apikey any-sepay-panel-key',
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()['success'])
        self.assertEqual(PhieuThu.objects.filter(hop_dong=self.hd).count(), 1)

    def test_mo_phong_sepay_demo_chi_hoat_dong_khi_debug_va_da_xac_thuc_3_lop(self):
        from pawn.models import PhieuThu

        client = Client(HTTP_HOST='127.0.0.1:8000')
        sim_url = reverse('support:tra_cuu_simulate_sepay', args=[self.hd.pk])
        fallback_url = reverse('support:tra_cuu_bao_ck', args=[self.hd.pk])

        # Chưa xác minh 3 lớp -> chặn cả mô phỏng SePay lẫn báo nhân viên dự phòng (403)
        self.assertEqual(client.post(sim_url, {'loai': 'dong_lai'}).status_code, 403)
        self.assertEqual(client.post(fallback_url, {'loai': 'dong_lai'}).status_code, 403)

        # Xác minh 3 lớp hợp lệ
        with override_settings(DEBUG=True):
            lookup_resp = client.post(reverse('support:tra_cuu'), {
                'ma_hop_dong': self.hd.ma_hop_dong,
                'so_dien_thoai': '0911223344',
                'cccd_4_so': '8888',
            })
            self.assertContains(lookup_resp, 'Mô phỏng SePay bắn Webhook (Demo)')

        # Ở môi trường Production (DEBUG=False) -> chặn cứng API mô phỏng SePay (403) và ẩn nút Demo
        with override_settings(DEBUG=False):
            prod_lookup = client.post(reverse('support:tra_cuu'), {
                'ma_hop_dong': self.hd.ma_hop_dong,
                'so_dien_thoai': '0911223344',
                'cccd_4_so': '8888',
            })
            self.assertNotContains(prod_lookup, 'Mô phỏng SePay bắn Webhook (Demo)')
            self.assertEqual(client.post(sim_url, {'loai': 'dong_lai'}).status_code, 403)

        # Ở môi trường Demo (DEBUG=True) -> bấm Mô phỏng SePay gọi qua luồng sepay_webhook và tự gạch đơn thật
        with override_settings(DEBUG=True, SEPAY_WEBHOOK_TOKEN='demo-secret-key'):
            ok_sim = client.post(sim_url, {'loai': 'dong_lai'})
            self.assertEqual(ok_sim.status_code, 200)
            sim_data = ok_sim.json()
            self.assertTrue(sim_data['success'])
            self.assertEqual(sim_data['action'], 'dong_lai')
            self.assertEqual(PhieuThu.objects.filter(hop_dong=self.hd).count(), 1)

            # Kênh dự phòng báo nhân viên kiểm tra thủ công vẫn hoạt động khi cần
            fb_resp = client.post(fallback_url, {'loai': 'dong_lai'})
            self.assertEqual(fb_resp.status_code, 200)
            self.assertTrue(fb_resp.json()['ok'])
