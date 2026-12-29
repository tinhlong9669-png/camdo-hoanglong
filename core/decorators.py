from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from core.models import NhanVien


def staff_required(view_func):
    """Chỉ cho phép Nhân viên hoặc Quản lý đang hoạt động truy cập (trả 403 nếu trái quyền)."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = request.user
        nv = getattr(user, 'nhan_vien', None)
        if nv and nv.trang_thai == NhanVien.TrangThai.DA_KHOA:
            raise PermissionDenied('Tài khoản nhân viên đã bị khóa.')
        if user.is_superuser or user.groups.filter(name__in=['NhanVien', 'QuanLy']).exists():
            return view_func(request, *args, **kwargs)
        raise PermissionDenied('Bạn không có quyền truy cập chức năng này.')

    return _wrapped


def manager_required(view_func):
    """Chỉ cho phép Quản lý truy cập (trả 403 nếu trái quyền)."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = request.user
        nv = getattr(user, 'nhan_vien', None)
        if nv and nv.trang_thai == NhanVien.TrangThai.DA_KHOA:
            raise PermissionDenied('Tài khoản nhân viên đã bị khóa.')
        if user.is_superuser or user.groups.filter(name='QuanLy').exists():
            return view_func(request, *args, **kwargs)
        raise PermissionDenied('Chỉ Quản lý mới có quyền thực hiện thao tác này.')

    return _wrapped
