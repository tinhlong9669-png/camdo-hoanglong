from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class NhanVien(models.Model):
    """Hồ sơ nhân viên / quản lý gắn với tài khoản Django User."""

    class TrangThai(models.TextChoices):
        HOAT_DONG = 'HoatDong', 'Hoạt động'
        DA_KHOA = 'DaKhoa', 'Đã khóa'

    user = models.OneToOneField(
        User,
        on_delete=models.PROTECT,
        related_name='nhan_vien',
        verbose_name='Tài khoản',
    )
    ho_ten = models.CharField('Họ và tên', max_length=150)
    so_dien_thoai = models.CharField('Số điện thoại', max_length=15, blank=True)
    chuc_vu = models.CharField('Chức vụ', max_length=50, default='Nhân viên')
    trang_thai = models.CharField(
        'Trạng thái',
        max_length=20,
        choices=TrangThai.choices,
        default=TrangThai.HOAT_DONG,
    )
    ngay_vao_lam = models.DateField('Ngày vào làm', default=timezone.localdate)

    class Meta:
        verbose_name = 'Nhân viên'
        verbose_name_plural = 'Nhân viên'
        ordering = ['ho_ten']

    def __str__(self):
        return f'{self.ho_ten} ({self.user.username})'

    @property
    def is_quan_ly(self):
        return self.user.is_superuser or self.user.groups.filter(name='QuanLy').exists()
