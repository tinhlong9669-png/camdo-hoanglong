from decimal import Decimal
import io
import json
import uuid

import qrcode
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.decorators import staff_required
from pawn.models import GoiLai, HopDong, LoaiTaiSan
from pawn.services import cap_nhat_trang_thai_qua_han, tinh_phi_quan_ly_goi_y, tinh_tien_lai
from pawn.views import _build_vietqr_emv
from support.ai_service import kiem_tra_xac_minh_hop_dong, process_customer_message
from support.forms import CauHoiThuongGapForm
from support.models import CauHoiThuongGap, HoiThoai, TinNhan


def _get_or_create_hoi_thoai(request) -> HoiThoai:
    ma_phien = request.session.get('cskh_session_id')
    if ma_phien:
        ht = HoiThoai.objects.filter(ma_phien=ma_phien).first()
        if ht:
            return ht
    ma_phien = uuid.uuid4().hex
    request.session['cskh_session_id'] = ma_phien
    ht = HoiThoai.objects.create(ma_phien=ma_phien)
    TinNhan.objects.create(
        hoi_thoai=ht,
        nguoi_gui=TinNhan.NguoiGui.AI,
        noi_dung='Xin chào! Tôi là trợ lý AI của Cầm đồ Hoàng Long. Tôi có thể giúp bạn xem lãi suất, thủ tục, ước tính khoản vay hoặc tra cứu hợp đồng.',
    )
    return ht


def customer_home(request):
    """Trang khách hàng (không cần đăng nhập): xem lãi suất, thủ tục, ước tính vay, bong bóng chat AI."""
    goi_lais = GoiLai.objects.filter(dang_su_dung=True)
    loai_tai_sans = LoaiTaiSan.objects.all()
    loai_rates_json = json.dumps([
        {'id': l.id, 'ten': l.ten_loai, 'ty_le': float(l.ty_le_cho_vay)}
        for l in loai_tai_sans
    ])
    faqs = CauHoiThuongGap.objects.filter(hien_thi=True)
    ht = _get_or_create_hoi_thoai(request)
    tin_nhans = ht.tin_nhans.all()

    return render(request, 'support/home.html', {
        'goi_lais': goi_lais,
        'loai_tai_sans': loai_tai_sans,
        'loai_rates_json': loai_rates_json,
        'faqs': faqs,
        'hoi_thoai': ht,
        'tin_nhans': tin_nhans,
    })


def gioi_thieu(request):
    """Trang giới thiệu Cầm Đồ Hoàng Long và bản đồ Google Maps chỉ đường."""
    ht = _get_or_create_hoi_thoai(request)
    return render(request, 'support/gioi_thieu.html', {
        'hoi_thoai': ht,
        'tin_nhans': ht.tin_nhans.all(),
    })


def robots_txt(request):
    lines = [
        'User-agent: *',
        'Allow: /',
        'Disallow: /quan-tri/',
        'Disallow: /admin/',
        'Disallow: /dang-nhap/',
        f'Sitemap: {request.build_absolute_uri("/sitemap.xml")}',
    ]
    return HttpResponse('\n'.join(lines), content_type='text/plain; charset=utf-8')


def sitemap_xml(request):
    home_url = request.build_absolute_uri('/')
    about_url = request.build_absolute_uri('/gioi-thieu/')
    lookup_url = request.build_absolute_uri('/tra-cuu/')
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'  <url><loc>{home_url}</loc><changefreq>weekly</changefreq><priority>1.0</priority></url>\n'
        f'  <url><loc>{about_url}</loc><changefreq>monthly</changefreq><priority>0.8</priority></url>\n'
        f'  <url><loc>{lookup_url}</loc><changefreq>monthly</changefreq><priority>0.8</priority></url>\n'
        '</urlset>'
    )
    return HttpResponse(xml, content_type='application/xml; charset=utf-8')


def tra_cuu_hop_dong(request):
    """Trang tra cứu hợp đồng bảo mật 3 lớp cho khách hàng (không cần đăng nhập)."""
    ma_prefill = (request.GET.get('ma') or '').strip()
    sdt_prefill = ''
    cccd_prefill = ''
    error_msg = ''
    hd = None
    chi_tiets = []
    phieu_thus = []
    tien_lai = Decimal('0')
    phi_ql = Decimal('0')
    tong_lai_phi = Decimal('0')
    tong_chuoc = Decimal('0')
    so_ngay = 0

    if request.method == 'POST':
        ma_prefill = (request.POST.get('ma_hop_dong') or '').strip()
        sdt_prefill = (request.POST.get('so_dien_thoai') or '').strip()
        cccd_prefill = (request.POST.get('cccd_4_so') or '').strip()

        ip = request.META.get('REMOTE_ADDR', 'unknown')
        lock_key = f'tra_cuu_fail:{ip}'
        session_fails = request.session.get('tra_cuu_fail_count', 0)
        cache_fails = cache.get(lock_key, 0)
        if session_fails >= 3 or cache_fails >= 3:
            error_msg = 'Bạn đã nhập sai thông tin xác minh quá 3 lần. Vui lòng thử lại sau 5 phút hoặc liên hệ Hotline 0944.006.013.'
        else:
            hd_found = HopDong.objects.select_related('khach_hang', 'goi_lai').filter(
                ma_hop_dong__iexact=ma_prefill
            ).first()
            sdt_ok = bool(hd_found and hd_found.khach_hang.so_dien_thoai.strip() == sdt_prefill)
            cccd_ok = bool(hd_found and len(cccd_prefill) == 4 and hd_found.khach_hang.cccd.strip()[-4:] == cccd_prefill)

            if not (hd_found and sdt_ok and cccd_ok):
                request.session['tra_cuu_fail_count'] = session_fails + 1
                cache.set(lock_key, cache_fails + 1, timeout=300)
                error_msg = 'Thông tin xác minh không khớp. Vui lòng kiểm tra lại Mã hợp đồng, Số điện thoại và 4 số cuối CCCD.'
            else:
                cap_nhat_trang_thai_qua_han()
                hd_found.refresh_from_db()
                hd = hd_found
                request.session['tra_cuu_fail_count'] = 0
                cache.delete(lock_key)

                verified_ids = list(request.session.get('tra_cuu_verified_ids', []))
                if hd.pk not in verified_ids:
                    verified_ids.append(hd.pk)
                    request.session['tra_cuu_verified_ids'] = verified_ids[-10:]

                chi_tiets = list(hd.chi_tiets.select_related('tai_san', 'tai_san__loai_tai_san').all())
                phieu_thus = list(hd.phieu_thus.all()[:8])
                if hd.is_active:
                    tien_lai, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi)
                    phi_ql = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, tien_lai, so_ngay)
                    tong_lai_phi = tien_lai + phi_ql
                    tong_chuoc = hd.so_tien_vay + tong_lai_phi

    return render(request, 'support/tra_cuu.html', {
        'ma_prefill': ma_prefill,
        'sdt_prefill': sdt_prefill,
        'cccd_prefill': cccd_prefill,
        'error_msg': error_msg,
        'hd': hd,
        'chi_tiets': chi_tiets,
        'phieu_thus': phieu_thus,
        'tien_lai': tien_lai,
        'phi_ql': phi_ql,
        'tong_lai_phi': tong_lai_phi,
        'tong_chuoc': tong_chuoc,
        'so_ngay': so_ngay,
        'bank_name': settings.SHOP_BANK_NAME,
        'bank_account': settings.SHOP_BANK_ACCOUNT,
        'bank_account_name': settings.SHOP_BANK_ACCOUNT_NAME,
    })


def tra_cuu_qr_thanh_toan(request, pk):
    """Sinh ảnh VietQR cho khách hàng sau khi đã xác minh hợp đồng hợp lệ trong phiên."""
    verified_ids = request.session.get('tra_cuu_verified_ids', [])
    if pk not in verified_ids:
        return HttpResponse('Chưa xác minh quyền tra cứu hợp đồng.', status=403)

    hd = get_object_or_404(HopDong, pk=pk)
    if not hd.is_active:
        return HttpResponse('Hợp đồng đã tất toán.', status=400)

    loai = request.GET.get('loai', 'dong_lai')
    tien_lai, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi)
    phi_ql = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, tien_lai, so_ngay)
    if loai == 'chuoc_do':
        so_tien = int(hd.so_tien_vay + tien_lai + phi_ql)
        noi_dung = f'{hd.ma_hop_dong} CHUOC DO'
    else:
        so_tien = int(tien_lai + phi_ql)
        noi_dung = f'{hd.ma_hop_dong} DONG LAI'

    qr_payload = _build_vietqr_emv(
        settings.SHOP_BANK_BIN,
        settings.SHOP_BANK_ACCOUNT,
        so_tien,
        noi_dung,
    )
    img = qrcode.make(qr_payload)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return HttpResponse(buf.getvalue(), content_type='image/png')


@require_POST
def tra_cuu_bao_chuyen_khoan(request, pk):
    """Khách hàng bấm báo đã chuyển khoản VietQR từ trang /tra-cuu/ -> đẩy vào hàng chờ nhân viên."""
    verified_ids = request.session.get('tra_cuu_verified_ids', [])
    if pk not in verified_ids:
        return JsonResponse({'ok': False, 'error': 'Chưa xác minh quyền tra cứu hợp đồng.'}, status=403)

    hd = get_object_or_404(HopDong.objects.select_related('khach_hang'), pk=pk)
    if not hd.is_active:
        return JsonResponse({'ok': False, 'error': 'Hợp đồng này đã kết thúc.'}, status=400)

    try:
        payload = json.loads(request.body.decode('utf-8')) if request.body else {}
    except Exception:
        payload = {}
    loai = (payload.get('loai') or request.POST.get('loai') or 'dong_lai').strip()
    if loai not in ('dong_lai', 'chuoc_do'):
        loai = 'dong_lai'

    tien_lai, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi)
    phi_ql = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, tien_lai, so_ngay)
    if loai == 'chuoc_do':
        so_tien = int(hd.so_tien_vay + tien_lai + phi_ql)
        noi_dung_ck = f'{hd.ma_hop_dong} CHUOC DO'
        ten_loai = 'Chuộc đồ (tất toán)'
    else:
        so_tien = int(tien_lai + phi_ql)
        noi_dung_ck = f'{hd.ma_hop_dong} DONG LAI'
        ten_loai = 'Đóng lãi / gia hạn'

    so_tien_fmt = f'{so_tien:,}'.replace(',', '.')
    dedup_key = f'bao_ck:{hd.pk}:{loai}'
    reply_msg = (
        f'Đã gửi thông báo chuyển khoản {ten_loai} ({so_tien_fmt} đ — nội dung "{noi_dung_ck}") '
        f'vào hàng chờ nhân viên trực. Nhân viên sẽ đối soát ngân hàng và lập phiếu thu ngay cho bạn!'
    )
    if cache.get(dedup_key):
        return JsonResponse({'ok': True, 'already_sent': True, 'message': reply_msg})

    ht = _get_or_create_hoi_thoai(request)
    ht.khach_hang_ten = f'{hd.khach_hang.ho_ten} ({hd.khach_hang.so_dien_thoai}) - {hd.ma_hop_dong}'[:150]
    ht.so_dien_thoai = hd.khach_hang.so_dien_thoai[:15]
    ht.trang_thai = HoiThoai.TrangThai.CHO_NHAN_VIEN
    ht.save(update_fields=['khach_hang_ten', 'so_dien_thoai', 'trang_thai', 'cap_nhat_cuoi'])

    TinNhan.objects.create(
        hoi_thoai=ht,
        nguoi_gui=TinNhan.NguoiGui.KHACH,
        noi_dung=(
            f'[BÁO ĐÃ CHUYỂN KHOẢN VIETQR] Hợp đồng {hd.ma_hop_dong} — {ten_loai}: '
            f'{so_tien_fmt} đ (Nội dung CK: {noi_dung_ck}). Nhờ nhân viên kiểm tra biến động số dư và xác nhận phiếu thu.'
        ),
    )
    TinNhan.objects.create(
        hoi_thoai=ht,
        nguoi_gui=TinNhan.NguoiGui.AI,
        noi_dung=reply_msg,
    )
    cache.set(dedup_key, True, timeout=60)
    return JsonResponse({'ok': True, 'message': reply_msg})


@require_POST
def chat_send(request):
    """API gửi tin nhắn chat từ khách hàng."""
    ht = _get_or_create_hoi_thoai(request)
    try:
        payload = json.loads(request.body.decode('utf-8'))
        message = payload.get('message', '')
    except Exception:
        message = request.POST.get('message', '')

    res = process_customer_message(ht, message)
    if 'error' in res:
        return JsonResponse(res, status=400)
    return JsonResponse(res)


@require_POST
def chat_verify_contract(request):
    """AI-04: Xác minh hợp đồng từ biểu mẫu trong khung chat."""
    ht = _get_or_create_hoi_thoai(request)
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except Exception:
        payload = request.POST

    ma_hd = payload.get('ma_hop_dong', '')
    sdt = payload.get('so_dien_thoai', '')
    cccd_4 = payload.get('cccd_4_so', '')

    ok, msg = kiem_tra_xac_minh_hop_dong(ht, ma_hd, sdt, cccd_4)
    TinNhan.objects.create(hoi_thoai=ht, nguoi_gui=TinNhan.NguoiGui.AI, noi_dung=msg)
    return JsonResponse({'ok': ok, 'reply': msg})


@require_POST
def chat_request_staff(request):
    """AI-09: Khách yêu cầu gặp nhân viên trực tiếp."""
    ht = _get_or_create_hoi_thoai(request)
    ht.trang_thai = HoiThoai.TrangThai.CHO_NHAN_VIEN
    ht.save(update_fields=['trang_thai'])
    msg = 'Đã chuyển yêu cầu của bạn đến nhân viên trực quầy. Vui lòng đợi trong giây lát!'
    TinNhan.objects.create(hoi_thoai=ht, nguoi_gui=TinNhan.NguoiGui.AI, noi_dung=msg)
    return JsonResponse({'reply': msg})


def chat_poll(request):
    """Lấy tin nhắn mới nhất (khi nhân viên trả lời)."""
    ht = _get_or_create_hoi_thoai(request)
    messages_data = [
        {
            'id': t.id,
            'nguoi_gui': t.nguoi_gui,
            'noi_dung': t.noi_dung,
            'thoi_gian': t.thoi_gian.strftime('%H:%M'),
        }
        for t in ht.tin_nhans.all()
    ]
    return JsonResponse({'trang_thai': ht.trang_thai, 'messages': messages_data})


# ---------------- Quản trị CSKH (AI-06, AI-08, AI-09) ----------------
@staff_required
def cskh_queue(request):
    hoi_thoais = HoiThoai.objects.all()
    return render(request, 'support/cskh_queue.html', {'hoi_thoais': hoi_thoais})


@staff_required
def cskh_detail(request, pk):
    ht = get_object_or_404(HoiThoai, pk=pk)
    if request.method == 'POST':
        action = request.POST.get('action', 'reply')
        if action == 'close':
            ht.trang_thai = HoiThoai.TrangThai.DA_DONG
            ht.save(update_fields=['trang_thai'])
            messages.info(request, 'Đã đóng hội thoại.')
        else:
            noi_dung = request.POST.get('noi_dung', '').strip()
            if noi_dung:
                TinNhan.objects.create(
                    hoi_thoai=ht,
                    nguoi_gui=TinNhan.NguoiGui.NHAN_VIEN,
                    noi_dung=noi_dung,
                )
                ht.trang_thai = HoiThoai.TrangThai.NHAN_VIEN_TRA_LOI
                ht.save(update_fields=['trang_thai'])
                messages.success(request, 'Đã gửi phản hồi cho khách hàng.')
        return redirect('support:cskh_detail', pk=pk)

    return render(request, 'support/cskh_detail.html', {'ht': ht, 'tin_nhans': ht.tin_nhans.all()})


@staff_required
def cskh_detail_poll(request, pk):
    """API cập nhật tin nhắn mới tự động cho trang quản trị CSKH."""
    ht = get_object_or_404(HoiThoai, pk=pk)
    messages_data = [
        {
            'id': t.id,
            'nguoi_gui': t.nguoi_gui,
            'nguoi_gui_display': t.get_nguoi_gui_display(),
            'noi_dung': t.noi_dung,
            'thoi_gian': t.thoi_gian.strftime('%H:%M %d/%m'),
        }
        for t in ht.tin_nhans.all()
    ]
    return JsonResponse({'trang_thai': ht.get_trang_thai_display(), 'messages': messages_data})


@staff_required
def faq_list(request):
    items = CauHoiThuongGap.objects.all()
    return render(request, 'support/faq_list.html', {'items': items})


@staff_required
def faq_create(request):
    if request.method == 'POST':
        form = CauHoiThuongGapForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã thêm câu hỏi thường gặp.')
            return redirect('support:faq_list')
    else:
        form = CauHoiThuongGapForm()
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': 'Thêm câu hỏi thường gặp', 'back_url': 'support:faq_list'})


@staff_required
def faq_edit(request, pk):
    obj = get_object_or_404(CauHoiThuongGap, pk=pk)
    if request.method == 'POST':
        form = CauHoiThuongGapForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã cập nhật câu hỏi thường gặp.')
            return redirect('support:faq_list')
    else:
        form = CauHoiThuongGapForm(instance=obj)
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': 'Sửa câu hỏi thường gặp', 'back_url': 'support:faq_list'})


@staff_required
def faq_delete(request, pk):
    obj = get_object_or_404(CauHoiThuongGap, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, 'Đã xóa câu hỏi thường gặp.')
    return redirect('support:faq_list')
