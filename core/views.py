from datetime import timedelta
from decimal import Decimal
import io
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, User
from django.contrib.auth.views import LoginView, LogoutView
from django.core.cache import cache
from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
import openpyxl

from core.decorators import manager_required, staff_required
from core.forms import (
    DoiMatKhauForm,
    NhanVienCreateForm,
    NhanVienUpdateForm,
    ResetPasswordForm,
)
from core.models import NhanVien
from pawn.models import HopDong, PhieuThu, ThanhLy
from pawn.pdf_utils import generate_bao_cao_doanh_thu_pdf
from pawn.services import cap_nhat_trang_thai_qua_han
from support.models import HoiThoai


class CustomLoginView(LoginView):
    template_name = 'core/login.html'
    redirect_authenticated_user = True
    MAX_FAILED_ATTEMPTS = 5
    LOCKOUT_SECONDS = 300

    def _lock_key(self, request):
        ip = request.META.get('REMOTE_ADDR', 'unknown')
        username = (request.POST.get('username') or '').strip().lower()
        return f'login_fail:{ip}:{username}'

    def post(self, request, *args, **kwargs):
        key = self._lock_key(request)
        attempts = cache.get(key, 0)
        if attempts >= self.MAX_FAILED_ATTEMPTS:
            form = self.get_form()
            form.add_error(None, 'Bạn đã đăng nhập sai quá 5 lần. Vui lòng thử lại sau 5 phút.')
            return self.form_invalid(form)
        return super().post(request, *args, **kwargs)

    def form_invalid(self, form):
        key = self._lock_key(self.request)
        attempts = cache.get(key, 0) + 1
        cache.set(key, attempts, timeout=self.LOCKOUT_SECONDS)
        return super().form_invalid(form)

    def form_valid(self, form):
        user = form.get_user()
        nv = getattr(user, 'nhan_vien', None)
        if nv and nv.trang_thai == NhanVien.TrangThai.DA_KHOA:
            form.add_error(None, 'Tài khoản này đã bị khóa. Vui lòng liên hệ Quản lý.')
            return self.form_invalid(form)
        cache.delete(self._lock_key(self.request))
        return super().form_valid(form)


class CustomLogoutView(LogoutView):
    next_page = 'core:login'


@staff_required
def dashboard(request):
    """BC-01: Dashboard tổng quan."""
    cap_nhat_trang_thai_qua_han()
    today = timezone.localdate()
    due_soon_limit = today + timedelta(days=settings.PAWNSHOP_DUE_SOON_DAYS)

    active_qs = HopDong.objects.filter(
        trang_thai__in=[HopDong.TrangThai.DANG_CAM, HopDong.TrangThai.QUA_HAN]
    )
    so_dang_cam = active_qs.count()
    tong_du_no = active_qs.aggregate(total=Sum('so_tien_vay'))['total'] or Decimal('0')
    so_qua_han = HopDong.objects.filter(trang_thai=HopDong.TrangThai.QUA_HAN).count()
    so_sap_den_han = HopDong.objects.filter(
        trang_thai=HopDong.TrangThai.DANG_CAM,
        ngay_den_han__range=(today, due_soon_limit),
    ).count()

    thu_hom_nay = (
        PhieuThu.objects.filter(ngay_thu__date=today).aggregate(total=Sum('so_tien'))['total']
        or Decimal('0')
    )
    hop_dong_moi = HopDong.objects.select_related('khach_hang', 'goi_lai')[:8]
    cho_cskh = HoiThoai.objects.filter(trang_thai=HoiThoai.TrangThai.CHO_NHAN_VIEN).count()

    return render(request, 'core/dashboard.html', {
        'so_dang_cam': so_dang_cam,
        'tong_du_no': tong_du_no,
        'so_qua_han': so_qua_han,
        'so_sap_den_han': so_sap_den_han,
        'thu_hom_nay': thu_hom_nay,
        'hop_dong_moi': hop_dong_moi,
        'cho_cskh': cho_cskh,
    })


def _get_bao_cao_doanh_thu_data(mode: str) -> dict:
    """Tổng hợp dữ liệu doanh thu tiền lãi, phí dịch vụ và thanh lý theo ngày hoặc tháng."""
    mode = 'day' if mode == 'day' else 'month'
    today = timezone.localdate()

    if mode == 'day':
        start_date = today - timedelta(days=29)
        lai_rows = (
            PhieuThu.objects.filter(ngay_thu__date__gte=start_date)
            .annotate(period=TruncDate('ngay_thu'))
            .values('period')
            .annotate(lai=Sum('tien_lai'), phi=Sum('phi_dich_vu'), goc=Sum('tien_goc'))
            .order_by('period')
        )
        tl_rows = (
            ThanhLy.objects.filter(ngay_thanh_ly__date__gte=start_date)
            .annotate(period=TruncDate('ngay_thanh_ly'))
            .values('period')
            .annotate(ban=Sum('gia_ban'))
            .order_by('period')
        )
        fmt = '%d/%m'
    else:
        start_date = today - timedelta(days=365)
        lai_rows = (
            PhieuThu.objects.filter(ngay_thu__date__gte=start_date)
            .annotate(period=TruncMonth('ngay_thu'))
            .values('period')
            .annotate(lai=Sum('tien_lai'), phi=Sum('phi_dich_vu'), goc=Sum('tien_goc'))
            .order_by('period')
        )
        tl_rows = (
            ThanhLy.objects.filter(ngay_thanh_ly__date__gte=start_date)
            .annotate(period=TruncMonth('ngay_thanh_ly'))
            .values('period')
            .annotate(ban=Sum('gia_ban'))
            .order_by('period')
        )
        fmt = '%m/%Y'

    merged = {}
    for r in lai_rows:
        p = r['period']
        key = p.strftime(fmt) if p else ''
        merged.setdefault(key, {'label': key, 'lai': 0, 'phi': 0, 'thanh_ly': 0})
        merged[key]['lai'] = int(r['lai'] or 0)
        merged[key]['phi'] = int(r['phi'] or 0)

    for r in tl_rows:
        p = r['period']
        key = p.strftime(fmt) if p else ''
        merged.setdefault(key, {'label': key, 'lai': 0, 'phi': 0, 'thanh_ly': 0})
        merged[key]['thanh_ly'] = int(r['ban'] or 0)

    rows = list(merged.values())
    return {
        'mode': mode,
        'rows': rows,
        'tong_lai': sum(x['lai'] for x in rows),
        'tong_phi': sum(x['phi'] for x in rows),
        'tong_tl': sum(x['thanh_ly'] for x in rows),
    }


@manager_required
def bao_cao_doanh_thu(request):
    """BC-02: Báo cáo doanh thu tiền lãi và thanh lý theo ngày/tháng + Chart.js."""
    data = _get_bao_cao_doanh_thu_data(request.GET.get('mode', 'month'))
    rows = data['rows']
    return render(request, 'core/bao_cao.html', {
        **data,
        'chart_labels': json.dumps([x['label'] for x in rows]),
        'chart_lai': json.dumps([x['lai'] for x in rows]),
        'chart_tl': json.dumps([x['thanh_ly'] for x in rows]),
    })


@manager_required
def xuat_bao_cao_pdf(request):
    """BC-03B: Xuất báo cáo doanh thu ra file PDF (.pdf)."""
    data = _get_bao_cao_doanh_thu_data(request.GET.get('mode', 'month'))
    nv = getattr(request.user, 'nhan_vien', None)
    nguoi_lap = nv.ho_ten if nv else request.user.username
    now_local = timezone.localtime()
    pdf_bytes = generate_bao_cao_doanh_thu_pdf(
        rows=data['rows'],
        tong_lai=data['tong_lai'],
        tong_phi=data['tong_phi'],
        tong_tl=data['tong_tl'],
        mode=data['mode'],
        nguoi_lap=nguoi_lap,
        ngay_xuat_str=now_local.strftime('%d/%m/%Y %H:%M'),
    )
    filename = f'bao_cao_doanh_thu_{now_local.strftime("%Y%m%d")}.pdf'
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@manager_required
def xuat_bao_cao_excel(request):
    """BC-03: Xuất báo cáo hợp đồng và phiếu thu ra file Excel (.xlsx)."""
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = 'HopDong'
    ws1.append(['Mã HĐ', 'Khách hàng', 'SĐT', 'Số tiền vay', 'Lãi suất (%/tháng)', 'Ngày cầm', 'Đến hạn', 'Trạng thái'])

    for hd in HopDong.objects.select_related('khach_hang').all():
        ws1.append([
            hd.ma_hop_dong,
            hd.khach_hang.ho_ten,
            hd.khach_hang.so_dien_thoai,
            int(hd.so_tien_vay),
            float(hd.lai_suat_chot),
            hd.ngay_cam.strftime('%d/%m/%Y'),
            hd.ngay_den_han.strftime('%d/%m/%Y'),
            hd.get_trang_thai_display(),
        ])

    ws2 = wb.create_sheet('PhieuThu')
    ws2.append(['Mã phiếu', 'Mã HĐ', 'Loại thu', 'Tiền gốc', 'Tiền lãi', 'Phí DV', 'Tổng thu', 'Phương thức', 'Ngày thu'])
    for pt in PhieuThu.objects.select_related('hop_dong').all():
        ws2.append([
            pt.ma_phieu,
            pt.hop_dong.ma_hop_dong,
            pt.get_loai_thu_display(),
            int(pt.tien_goc),
            int(pt.tien_lai),
            int(pt.phi_dich_vu),
            int(pt.so_tien),
            pt.get_phuong_thuc_display(),
            pt.ngay_thu.strftime('%d/%m/%Y %H:%M'),
        ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    filename = f'bao_cao_cam_do_{timezone.localdate().strftime("%Y%m%d")}.xlsx'
    response = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


@manager_required
def sao_luu_csdl(request):
    """BC-04: Xuất bản sao lưu CSDL SQLite."""
    db_path = settings.DATABASES['default']['NAME']
    filename = f'backup_cam_do_{timezone.localtime().strftime("%Y%m%d_%H%M")}.sqlite3'
    return FileResponse(open(db_path, 'rb'), as_attachment=True, filename=filename)


@manager_required
def nhan_vien_list(request):
    """TK-03: Danh sách nhân viên."""
    nhan_viens = NhanVien.objects.select_related('user').prefetch_related('user__groups').all()
    return render(request, 'core/nhan_vien_list.html', {'nhan_viens': nhan_viens})


@manager_required
@transaction.atomic
def nhan_vien_create(request):
    """TK-03: Thêm nhân viên mới."""
    if request.method == 'POST':
        form = NhanVienCreateForm(request.POST)
        if form.is_valid():
            cd = form.cleaned_data
            user = User.objects.create_user(
                username=cd['username'],
                password=cd['password'],
                is_active=True,
            )
            group, _ = Group.objects.get_or_create(name=cd['vai_tro'])
            user.groups.add(group)
            NhanVien.objects.create(
                user=user,
                ho_ten=cd['ho_ten'],
                so_dien_thoai=cd['so_dien_thoai'],
                chuc_vu=cd['chuc_vu'],
                trang_thai=NhanVien.TrangThai.HOAT_DONG,
            )
            messages.success(request, f'Đã tạo tài khoản nhân viên {cd["ho_ten"]}.')
            return redirect('core:nhan_vien_list')
    else:
        form = NhanVienCreateForm()
    return render(request, 'core/nhan_vien_form.html', {'form': form, 'title': 'Thêm nhân viên mới'})


@manager_required
@transaction.atomic
def nhan_vien_edit(request, pk):
    """TK-03: Sửa thông tin nhân viên và phân quyền (không xóa cứng)."""
    nv = get_object_or_404(NhanVien, pk=pk)
    if request.method == 'POST':
        form = NhanVienUpdateForm(request.POST, instance=nv)
        if form.is_valid():
            nv = form.save()
            vai_tro = form.cleaned_data['vai_tro']
            nv.user.groups.clear()
            group, _ = Group.objects.get_or_create(name=vai_tro)
            nv.user.groups.add(group)
            nv.user.is_active = nv.trang_thai == NhanVien.TrangThai.HOAT_DONG
            nv.user.save(update_fields=['is_active'])
            messages.success(request, f'Đã cập nhật nhân viên {nv.ho_ten}.')
            return redirect('core:nhan_vien_list')
    else:
        form = NhanVienUpdateForm(instance=nv)
    return render(request, 'core/nhan_vien_form.html', {'form': form, 'title': f'Sửa nhân viên: {nv.ho_ten}', 'nv': nv})


@manager_required
def nhan_vien_toggle_lock(request, pk):
    """TK-03: Khóa / Mở khóa tài khoản nhân viên."""
    nv = get_object_or_404(NhanVien, pk=pk)
    if request.method == 'POST':
        if nv.user == request.user:
            messages.error(request, 'Không thể tự khóa tài khoản đang đăng nhập.')
        else:
            if nv.trang_thai == NhanVien.TrangThai.HOAT_DONG:
                nv.trang_thai = NhanVien.TrangThai.DA_KHOA
                nv.user.is_active = False
                messages.warning(request, f'Đã khóa tài khoản {nv.ho_ten}.')
            else:
                nv.trang_thai = NhanVien.TrangThai.HOAT_DONG
                nv.user.is_active = True
                messages.success(request, f'Đã mở khóa tài khoản {nv.ho_ten}.')
            nv.save(update_fields=['trang_thai'])
            nv.user.save(update_fields=['is_active'])
    return redirect('core:nhan_vien_list')


@manager_required
def nhan_vien_reset_password(request, pk):
    """TK-03: Đặt lại mật khẩu cho nhân viên."""
    nv = get_object_or_404(NhanVien, pk=pk)
    if request.method == 'POST':
        form = ResetPasswordForm(request.POST)
        if form.is_valid():
            nv.user.set_password(form.cleaned_data['new_password'])
            nv.user.save(update_fields=['password'])
            messages.success(request, f'Đã đặt lại mật khẩu cho {nv.ho_ten}.')
            return redirect('core:nhan_vien_list')
    else:
        form = ResetPasswordForm()
    return render(request, 'core/nhan_vien_reset_pw.html', {'form': form, 'nv': nv})


@login_required
def doi_mat_khau(request):
    """TK-04: Đổi mật khẩu cá nhân (nhập mật khẩu cũ, mới >= 8 ký tự)."""
    if request.method == 'POST':
        form = DoiMatKhauForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Đổi mật khẩu thành công.')
            return redirect('core:dashboard')
    else:
        form = DoiMatKhauForm(request.user)
    return render(request, 'core/doi_mat_khau.html', {'form': form})
