from datetime import timedelta
from decimal import Decimal
import io
import json

import qrcode

from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.decorators import manager_required, staff_required
from pawn.forms import (
    DongLaiForm,
    GoiLaiForm,
    HopDongMasterForm,
    KhachHangForm,
    LoaiTaiSanForm,
    TaiSanForm,
    ThanhLyForm,
)
from pawn.models import GoiLai, HopDong, KhachHang, LoaiTaiSan, PhieuThu, TaiSan
from pawn.pdf_utils import generate_hop_dong_pdf, generate_phieu_thu_pdf
from pawn.services import (
    cap_nhat_trang_thai_qua_han,
    chuoc_tai_san,
    dong_lai_gia_han,
    lap_hop_dong_cam,
    thanh_ly_hop_dong,
    tinh_phi_quan_ly_goi_y,
    tinh_tien_lai,
)


# ---------------- DM-01: Loại tài sản ----------------
@staff_required
def loai_tai_san_list(request):
    q = request.GET.get('q', '').strip()
    items = LoaiTaiSan.objects.all()
    if q:
        items = items.filter(ten_loai__icontains=q)
    return render(request, 'pawn/loai_tai_san_list.html', {'items': items, 'q': q})


@manager_required
def loai_tai_san_create(request):
    if request.method == 'POST':
        form = LoaiTaiSanForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã thêm loại tài sản mới.')
            return redirect('pawn:loai_tai_san_list')
    else:
        form = LoaiTaiSanForm()
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': 'Thêm loại tài sản', 'back_url': 'pawn:loai_tai_san_list'})


@manager_required
def loai_tai_san_edit(request, pk):
    obj = get_object_or_404(LoaiTaiSan, pk=pk)
    if request.method == 'POST':
        form = LoaiTaiSanForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã cập nhật loại tài sản.')
            return redirect('pawn:loai_tai_san_list')
    else:
        form = LoaiTaiSanForm(instance=obj)
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': f'Sửa loại tài sản: {obj.ten_loai}', 'back_url': 'pawn:loai_tai_san_list'})


@manager_required
def loai_tai_san_delete(request, pk):
    obj = get_object_or_404(LoaiTaiSan, pk=pk)
    if request.method == 'POST':
        if obj.tai_sans.exists():
            messages.error(request, f'Không thể xóa "{obj.ten_loai}" vì đang có tài sản thuộc loại này.')
        else:
            obj.delete()
            messages.success(request, f'Đã xóa loại tài sản "{obj.ten_loai}".')
    return redirect('pawn:loai_tai_san_list')


# ---------------- DM-02: Gói lãi ----------------
@staff_required
def goi_lai_list(request):
    items = GoiLai.objects.all()
    return render(request, 'pawn/goi_lai_list.html', {'items': items, 'max_rate': settings.MAX_MONTHLY_INTEREST_RATE})


@manager_required
def goi_lai_create(request):
    if request.method == 'POST':
        form = GoiLaiForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã thêm gói lãi suất mới.')
            return redirect('pawn:goi_lai_list')
    else:
        form = GoiLaiForm()
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': 'Thêm gói lãi suất', 'back_url': 'pawn:goi_lai_list'})


@manager_required
def goi_lai_edit(request, pk):
    obj = get_object_or_404(GoiLai, pk=pk)
    if request.method == 'POST':
        form = GoiLaiForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã cập nhật gói lãi suất.')
            return redirect('pawn:goi_lai_list')
    else:
        form = GoiLaiForm(instance=obj)
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': f'Sửa gói lãi: {obj.ten_goi}', 'back_url': 'pawn:goi_lai_list'})


# ---------------- DM-03: Khách hàng ----------------
@staff_required
def khach_hang_list(request):
    q = request.GET.get('q', '').strip()
    items = KhachHang.objects.all()
    if q:
        items = items.filter(Q(ho_ten__icontains=q) | Q(cccd__icontains=q) | Q(so_dien_thoai__icontains=q))
    return render(request, 'pawn/khach_hang_list.html', {'items': items, 'q': q})


@staff_required
def khach_hang_create(request):
    if request.method == 'POST':
        form = KhachHangForm(request.POST)
        if form.is_valid():
            kh = form.save()
            messages.success(request, f'Đã thêm khách hàng {kh.ho_ten}.')
            return redirect('pawn:khach_hang_list')
    else:
        form = KhachHangForm()
    return render(request, 'pawn/khach_hang_form.html', {'form': form, 'title': 'Thêm khách hàng'})


@staff_required
def khach_hang_edit(request, pk):
    obj = get_object_or_404(KhachHang, pk=pk)
    if request.method == 'POST':
        form = KhachHangForm(request.POST, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã cập nhật thông tin khách hàng.')
            return redirect('pawn:khach_hang_detail', pk=obj.pk)
    else:
        form = KhachHangForm(instance=obj)
    return render(request, 'pawn/khach_hang_form.html', {'form': form, 'title': f'Sửa khách hàng: {obj.ho_ten}'})


@staff_required
def khach_hang_detail(request, pk):
    kh = get_object_or_404(KhachHang, pk=pk)
    hop_dongs = kh.hop_dongs.select_related('goi_lai').all()
    tai_sans = kh.tai_sans.select_related('loai_tai_san').all()
    return render(request, 'pawn/khach_hang_detail.html', {'kh': kh, 'hop_dongs': hop_dongs, 'tai_sans': tai_sans})


# ---------------- DM-04: Tài sản ----------------
@staff_required
def tai_san_list(request):
    q = request.GET.get('q', '').strip()
    trang_thai = request.GET.get('trang_thai', '').strip()
    items = TaiSan.objects.select_related('loai_tai_san', 'chu_so_huu').all()
    if q:
        items = items.filter(Q(ten_tai_san__icontains=q) | Q(chu_so_huu__ho_ten__icontains=q))
    if trang_thai:
        items = items.filter(trang_thai=trang_thai)
    return render(request, 'pawn/tai_san_list.html', {
        'items': items,
        'q': q,
        'trang_thai': trang_thai,
        'trang_thai_choices': TaiSan.TrangThai.choices,
    })


@staff_required
def tai_san_create(request):
    if request.method == 'POST':
        form = TaiSanForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã thêm tài sản mới.')
            return redirect('pawn:tai_san_list')
    else:
        form = TaiSanForm()
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': 'Thêm tài sản', 'back_url': 'pawn:tai_san_list'})


@staff_required
def tai_san_edit(request, pk):
    obj = get_object_or_404(TaiSan, pk=pk)
    if request.method == 'POST':
        form = TaiSanForm(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            form.save()
            messages.success(request, 'Đã cập nhật tài sản.')
            return redirect('pawn:tai_san_list')
    else:
        form = TaiSanForm(instance=obj)
    return render(request, 'pawn/generic_form.html', {'form': form, 'title': f'Sửa tài sản: {obj.ten_tai_san}', 'back_url': 'pawn:tai_san_list'})


# ---------------- HĐ-01..HĐ-09: Hợp đồng cầm đồ ----------------
@staff_required
def hop_dong_list(request):
    cap_nhat_trang_thai_qua_han()
    q = request.GET.get('q', '').strip()
    trang_thai = request.GET.get('trang_thai', '').strip()
    tu_ngay = request.GET.get('tu_ngay', '').strip()
    den_ngay = request.GET.get('den_ngay', '').strip()

    items = HopDong.objects.select_related('khach_hang', 'goi_lai', 'nhan_vien').all()
    if q:
        items = items.filter(
            Q(ma_hop_dong__icontains=q)
            | Q(khach_hang__ho_ten__icontains=q)
            | Q(khach_hang__so_dien_thoai__icontains=q)
        )
    if trang_thai:
        items = items.filter(trang_thai=trang_thai)
    if tu_ngay:
        items = items.filter(ngay_cam__gte=tu_ngay)
    if den_ngay:
        items = items.filter(ngay_cam__lte=den_ngay)

    return render(request, 'pawn/hop_dong_list.html', {
        'items': items,
        'q': q,
        'trang_thai': trang_thai,
        'tu_ngay': tu_ngay,
        'den_ngay': den_ngay,
        'trang_thai_choices': HopDong.TrangThai.choices,
    })


@staff_required
def hop_dong_create(request):
    """HĐ-01 & HĐ-02: Lập hợp đồng cầm (form chính - phụ nhiều tài sản)."""
    loai_tai_sans = LoaiTaiSan.objects.all()
    loai_rates_json = json.dumps({str(l.id): float(l.ty_le_cho_vay) for l in loai_tai_sans})
    submitted_assets = []

    if request.method == 'POST':
        ten_list = request.POST.getlist('asset_ten')
        loai_list = request.POST.getlist('asset_loai')
        gia_list = request.POST.getlist('asset_gia')
        mota_list = request.POST.getlist('asset_mota')
        for ten, loai_id, gia, mota in zip(ten_list, loai_list, gia_list, mota_list):
            submitted_assets.append({
                'ten': ten,
                'loai': str(loai_id),
                'gia': gia,
                'mota': mota,
            })

        form = HopDongMasterForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            try:
                with transaction.atomic():
                    kh = cd['khach_hang']
                    if not kh:
                        if not (cd['kh_ho_ten'] and cd['kh_cccd'] and cd['kh_sdt'] and cd['kh_dia_chi']):
                            raise ValidationError('Vui lòng chọn khách hàng có sẵn hoặc nhập đầy đủ thông tin khách mới.')
                        kh_form = KhachHangForm({
                            'ho_ten': cd['kh_ho_ten'],
                            'cccd': cd['kh_cccd'],
                            'so_dien_thoai': cd['kh_sdt'],
                            'dia_chi': cd['kh_dia_chi'],
                        })
                        if not kh_form.is_valid():
                            raise ValidationError('; '.join(str(e) for errs in kh_form.errors.values() for e in errs))
                        kh = kh_form.save()

                    items = []
                    for ten, loai_id, gia, mota in zip(ten_list, loai_list, gia_list, mota_list):
                        if not ten.strip():
                            continue
                        gia_clean = gia.replace('.', '').replace(',', '').replace(' ', '').strip()
                        loai = get_object_or_404(LoaiTaiSan, pk=loai_id)
                        ts = TaiSan.objects.create(
                            ten_tai_san=ten.strip(),
                            loai_tai_san=loai,
                            chu_so_huu=kh,
                            mo_ta=mota.strip(),
                            trang_thai=TaiSan.TrangThai.DA_TRA,  # lap_hop_dong_cam sẽ chuyển sang DangCam
                        )
                        items.append({
                            'tai_san': ts,
                            'gia_dinh_gia': Decimal(gia_clean),
                            'ghi_chu': mota.strip(),
                        })

                    nv = getattr(request.user, 'nhan_vien', None)
                    if not nv:
                        raise ValidationError('Tài khoản hiện tại chưa gắn hồ sơ Nhân viên.')

                    hd = lap_hop_dong_cam(
                        khach_hang=kh,
                        nhan_vien=nv,
                        goi_lai=cd['goi_lai'],
                        so_tien_vay=cd['so_tien_vay'],
                        ngay_cam=cd['ngay_cam'],
                        items=items,
                        ghi_chu=cd['ghi_chu'],
                    )
                messages.success(request, f'Đã lập hợp đồng {hd.ma_hop_dong} thành công!')
                return redirect('pawn:hop_dong_detail', pk=hd.pk)
            except (ValidationError, ValueError) as e:
                messages.error(request, str(e))
    else:
        form = HopDongMasterForm()

    return render(request, 'pawn/hop_dong_create.html', {
        'form': form,
        'loai_tai_sans': loai_tai_sans,
        'loai_rates_json': loai_rates_json,
        'submitted_assets': submitted_assets,
    })


@staff_required
def hop_dong_detail(request, pk):
    cap_nhat_trang_thai_qua_han()
    hd = get_object_or_404(
        HopDong.objects.select_related('khach_hang', 'goi_lai', 'nhan_vien'),
        pk=pk,
    )
    chi_tiets = hd.chi_tiets.select_related('tai_san', 'tai_san__loai_tai_san').all()
    phieu_thus = hd.phieu_thus.select_related('nhan_vien').all()
    tien_lai_hien_tai, so_ngay_tinh = tinh_tien_lai(
        hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi
    ) if hd.is_active else (Decimal('0'), 0)

    phi_goi_y = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, tien_lai_hien_tai, so_ngay_tinh) if hd.is_active else Decimal('0')
    tong_lai_va_phi = tien_lai_hien_tai + phi_goi_y
    tong_chuoc = hd.so_tien_vay + tien_lai_hien_tai if hd.is_active else Decimal('0')
    tong_chuoc_ca_phi = hd.so_tien_vay + tong_lai_va_phi if hd.is_active else Decimal('0')
    so_ngay_qh = hd.so_ngay_qua_han()
    du_dieu_kien_thanh_ly = (
        hd.is_active
        and so_ngay_qh > settings.PAWNSHOP_LIQUIDATION_OVERDUE_DAYS
        and hd.da_bao_khach_thanh_ly
    )

    return render(request, 'pawn/hop_dong_detail.html', {
        'hd': hd,
        'chi_tiets': chi_tiets,
        'phieu_thus': phieu_thus,
        'tien_lai_hien_tai': tien_lai_hien_tai,
        'phi_goi_y': phi_goi_y,
        'tong_lai_va_phi': tong_lai_va_phi,
        'so_ngay_tinh': so_ngay_tinh,
        'tong_chuoc': tong_chuoc,
        'tong_chuoc_ca_phi': tong_chuoc_ca_phi,
        'so_ngay_qh': so_ngay_qh,
        'nguong_thanh_ly': settings.PAWNSHOP_LIQUIDATION_OVERDUE_DAYS,
        'du_dieu_kien_thanh_ly': du_dieu_kien_thanh_ly,
        'dong_lai_form': DongLaiForm(initial={
            'phi_dich_vu': phi_goi_y,
            'ly_do_phi': 'Phí quản lý, trượt giá & thẩm định' if phi_goi_y > 0 else '',
        }),
        'thanh_ly_form': ThanhLyForm(initial={'gia_ban': hd.tong_dinh_gia}),
        'bank_bin': settings.SHOP_BANK_BIN,
        'bank_name': settings.SHOP_BANK_NAME,
        'bank_account': settings.SHOP_BANK_ACCOUNT,
        'bank_account_name': settings.SHOP_BANK_ACCOUNT_NAME,
    })


@staff_required
def hop_dong_dong_lai(request, pk):
    hd = get_object_or_404(HopDong, pk=pk)
    if request.method == 'POST':
        form = DongLaiForm(request.POST)
        if form.is_valid():
            nv = getattr(request.user, 'nhan_vien', None)
            lai_ht, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi)
            phi_dv = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, lai_ht, so_ngay)
            ly_do = 'Phí quản lý, trượt giá & thẩm định' if phi_dv > 0 else ''
            try:
                phieu, canh_bao = dong_lai_gia_han(
                    hop_dong=hd,
                    nhan_vien=nv,
                    phuong_thuc=form.cleaned_data['phuong_thuc'],
                    phi_dich_vu=phi_dv,
                    ly_do_phi=ly_do,
                    ghi_chu=form.cleaned_data['ghi_chu'],
                )
                messages.success(request, f'Đã đóng lãi & gia hạn. Mã phiếu thu: {phieu.ma_phieu} ({phieu.so_tien:,.0f} đ).')
                if canh_bao:
                    messages.warning(request, 'Cảnh báo Quản lý: Tổng lãi + phí dịch vụ kỳ này vượt ngưỡng 20%/năm!')
            except ValidationError as e:
                messages.error(request, str(e))
    return redirect('pawn:hop_dong_detail', pk=pk)


@staff_required
def hop_dong_chuoc(request, pk):
    hd = get_object_or_404(HopDong, pk=pk)
    if request.method == 'POST':
        form = DongLaiForm(request.POST)
        if form.is_valid():
            nv = getattr(request.user, 'nhan_vien', None)
            lai_ht, so_ngay = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi)
            phi_dv = tinh_phi_quan_ly_goi_y(hd.so_tien_vay, lai_ht, so_ngay)
            ly_do = 'Phí quản lý, trượt giá & thẩm định' if phi_dv > 0 else ''
            try:
                phieu, canh_bao = chuoc_tai_san(
                    hop_dong=hd,
                    nhan_vien=nv,
                    phuong_thuc=form.cleaned_data['phuong_thuc'],
                    phi_dich_vu=phi_dv,
                    ly_do_phi=ly_do,
                    ghi_chu=form.cleaned_data['ghi_chu'],
                )
                messages.success(request, f'Đã chuộc tài sản thành công! Phiếu thu: {phieu.ma_phieu} ({phieu.so_tien:,.0f} đ).')
                if canh_bao:
                    messages.warning(request, 'Cảnh báo Quản lý: Tổng lãi + phí dịch vụ vượt ngưỡng 20%/năm!')
            except ValidationError as e:
                messages.error(request, str(e))
    return redirect('pawn:hop_dong_detail', pk=pk)


@staff_required
def hop_dong_bao_khach_thanh_ly(request, pk):
    hd = get_object_or_404(HopDong, pk=pk)
    if request.method == 'POST':
        hd.da_bao_khach_thanh_ly = True
        hd.save(update_fields=['da_bao_khach_thanh_ly'])
        messages.info(request, f'Đã ghi nhận thông báo khách hàng trước khi thanh lý cho {hd.ma_hop_dong}.')
    return redirect('pawn:hop_dong_detail', pk=pk)


@manager_required
def hop_dong_thanh_ly(request, pk):
    hd = get_object_or_404(HopDong, pk=pk)
    if request.method == 'POST':
        form = ThanhLyForm(request.POST)
        if form.is_valid():
            nv = getattr(request.user, 'nhan_vien', None)
            try:
                tl = thanh_ly_hop_dong(
                    hop_dong=hd,
                    quan_ly=nv,
                    gia_ban=form.cleaned_data['gia_ban'],
                    chi_phi_thanh_ly=form.cleaned_data['chi_phi_thanh_ly'] or Decimal('0'),
                    ghi_chu=form.cleaned_data['ghi_chu'],
                )
                messages.success(
                    request,
                    f'Đã thanh lý hợp đồng {hd.ma_hop_dong}. Tiền thừa trả khách: {tl.tien_tra_khach:,.0f} đ.',
                )
            except ValidationError as e:
                messages.error(request, str(e))
    return redirect('pawn:hop_dong_detail', pk=pk)


@staff_required
def hop_dong_pdf(request, pk):
    hd = get_object_or_404(HopDong, pk=pk)
    pdf_bytes = generate_hop_dong_pdf(hd)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{hd.ma_hop_dong}.pdf"'
    return response


@staff_required
def phieu_thu_pdf(request, pk):
    phieu = get_object_or_404(PhieuThu, pk=pk)
    pdf_bytes = generate_phieu_thu_pdf(phieu)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{phieu.ma_phieu}.pdf"'
    return response


def _emv_tlv(tag: str, val: str) -> str:
    return f'{tag}{len(val):02d}{val}'


def _crc16_ccitt(data: str) -> str:
    crc = 0xFFFF
    for b in data.encode('utf-8'):
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if (crc & 0x8000) else (crc << 1) & 0xFFFF
    return f'{crc:04X}'


def _build_vietqr_emv(bank_bin: str, account: str, amount: int, memo: str) -> str:
    """Tạo chuỗi chuẩn VietQR (EMVCo + CRC16) để app ngân hàng quét được cả khi không gọi API ngoài."""
    beneficiary = _emv_tlv('00', bank_bin) + _emv_tlv('01', account)
    merchant_info = _emv_tlv('00', 'A000000727') + _emv_tlv('01', beneficiary) + _emv_tlv('02', 'QRIBFTTA')
    parts = [
        _emv_tlv('00', '01'),
        _emv_tlv('01', '12' if amount > 0 else '11'),
        _emv_tlv('38', merchant_info),
        _emv_tlv('53', '704'),
    ]
    if amount > 0:
        parts.append(_emv_tlv('54', str(amount)))
    parts.append(_emv_tlv('58', 'VN'))
    if memo:
        parts.append(_emv_tlv('62', _emv_tlv('08', memo[:50])))
    raw = ''.join(parts) + '6304'
    return raw + _crc16_ccitt(raw)


@staff_required
def hop_dong_qr_thanh_toan(request, pk):
    """Sinh ảnh QR thanh toán chuẩn VietQR đúng số tiền cần thu."""
    hd = get_object_or_404(HopDong, pk=pk)
    loai = request.GET.get('loai', 'dong_lai')
    try:
        phi = max(Decimal(request.GET.get('phi', '0') or '0'), Decimal('0'))
    except Exception:
        phi = Decimal('0')

    tien_lai, _ = tinh_tien_lai(hd.so_tien_vay, hd.lai_suat_chot, hd.ngay_tinh_lai_cuoi)
    if loai == 'chuoc_do':
        so_tien = int(hd.so_tien_vay + tien_lai + phi)
        noi_dung = f'{hd.ma_hop_dong} CHUOC DO'
    else:
        so_tien = int(tien_lai + phi)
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


@staff_required
def canh_bao_den_han(request):
    """HĐ-07: Danh sách hợp đồng sắp đến hạn (3 ngày) và quá hạn."""
    cap_nhat_trang_thai_qua_han()
    today = timezone.localdate()
    due_soon_limit = today + timedelta(days=settings.PAWNSHOP_DUE_SOON_DAYS)

    sap_den_han = HopDong.objects.select_related('khach_hang', 'goi_lai').filter(
        trang_thai=HopDong.TrangThai.DANG_CAM,
        ngay_den_han__range=(today, due_soon_limit),
    ).order_by('ngay_den_han')

    qua_han = HopDong.objects.select_related('khach_hang', 'goi_lai').filter(
        trang_thai=HopDong.TrangThai.QUA_HAN,
    ).order_by('ngay_den_han')

    return render(request, 'pawn/canh_bao_den_han.html', {
        'sap_den_han': sap_den_han,
        'qua_han': qua_han,
        'due_days': settings.PAWNSHOP_DUE_SOON_DAYS,
    })
