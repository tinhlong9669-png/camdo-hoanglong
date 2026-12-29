from django.db import models


class CauHoiThuongGap(models.Model):
    """Bảng câu hỏi thường gặp cho AI và chế độ dự phòng khi mất API."""

    cau_hoi = models.CharField('Câu hỏi mẫu', max_length=255)
    tu_khoa = models.CharField(
        'Từ khóa tìm kiếm',
        max_length=255,
        help_text='Các từ khóa cách nhau bởi dấu phẩy, ví dụ: lai suat, giay to, cccd, gio mo cua',
    )
    cau_tra_loi = models.TextField('Câu trả lời')
    thu_tu = models.PositiveIntegerField('Thứ tự', default=0)
    hien_thi = models.BooleanField('Hiển thị', default=True)

    class Meta:
        verbose_name = 'Câu hỏi thường gặp'
        verbose_name_plural = 'Câu hỏi thường gặp'
        ordering = ['thu_tu', 'id']

    def __str__(self):
        return self.cau_hoi


class HoiThoai(models.Model):
    """Phiên hội thoại chăm sóc khách hàng."""

    class TrangThai(models.TextChoices):
        AI = 'AI', 'AI đang hỗ trợ'
        CHO_NHAN_VIEN = 'ChoNhanVien', 'Chờ nhân viên'
        NHAN_VIEN_TRA_LOI = 'NhanVienTraLoi', 'Nhân viên đang trả lời'
        DA_DONG = 'DaDong', 'Đã đóng'

    ma_phien = models.CharField('Mã phiên', max_length=64, unique=True)
    khach_hang_ten = models.CharField('Tên khách', max_length=150, blank=True, default='Khách vãng lai')
    so_dien_thoai = models.CharField('Số điện thoại', max_length=15, blank=True)
    trang_thai = models.CharField(
        'Trạng thái',
        max_length=20,
        choices=TrangThai.choices,
        default=TrangThai.AI,
    )
    so_lan_xac_minh_sai = models.PositiveIntegerField('Số lần xác minh sai', default=0)
    ngay_tao = models.DateTimeField('Ngày tạo', auto_now_add=True)
    cap_nhat_cuoi = models.DateTimeField('Cập nhật cuối', auto_now=True)

    class Meta:
        verbose_name = 'Hội thoại CSKH'
        verbose_name_plural = 'Hội thoại CSKH'
        ordering = ['-cap_nhat_cuoi']

    def __str__(self):
        return f'{self.ma_phien} ({self.get_trang_thai_display()})'


class TinNhan(models.Model):
    """Tin nhắn trong hội thoại CSKH."""

    class NguoiGui(models.TextChoices):
        KHACH = 'Khach', 'Khách hàng'
        AI = 'AI', 'Trợ lý AI'
        NHAN_VIEN = 'NhanVien', 'Nhân viên'

    hoi_thoai = models.ForeignKey(
        HoiThoai,
        on_delete=models.CASCADE,
        related_name='tin_nhans',
        verbose_name='Hội thoại',
    )
    nguoi_gui = models.CharField('Người gửi', max_length=20, choices=NguoiGui.choices)
    noi_dung = models.TextField('Nội dung')
    thoi_gian = models.DateTimeField('Thời gian', auto_now_add=True)

    class Meta:
        verbose_name = 'Tin nhắn'
        verbose_name_plural = 'Tin nhắn'
        ordering = ['thoi_gian', 'id']

    def __str__(self):
        return f'[{self.get_nguoi_gui_display()}] {self.noi_dung[:40]}'
