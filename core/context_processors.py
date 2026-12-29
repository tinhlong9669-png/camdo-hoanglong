def role_context(request):
    """Đưa thông tin vai trò (Nhân viên / Quản lý) vào mọi template."""
    is_quan_ly = False
    is_nhan_vien = False
    nhan_vien_obj = None

    if request.user.is_authenticated:
        is_quan_ly = request.user.is_superuser or request.user.groups.filter(name='QuanLy').exists()
        is_nhan_vien = is_quan_ly or request.user.groups.filter(name='NhanVien').exists()
        nhan_vien_obj = getattr(request.user, 'nhan_vien', None)

    return {
        'is_quan_ly': is_quan_ly,
        'is_nhan_vien': is_nhan_vien,
        'current_nhan_vien': nhan_vien_obj,
    }
