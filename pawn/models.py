from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


cccd_validator = RegexValidator(
    regex=r'^\d{12}$',
    message='CCCD phải gồm đúng 12 chữ số.',
)
sdt_validator = RegexValidator(
    regex=r'^0\d{8,10}$',
    message='Số điện thoại không hợp lệ (bắt đầu bằng 0, 9-11 số).',
)


class LoaiTaiSan(models.Model):
    """Danh mục loại tài sản cầm cố và tỷ lệ cho vay tối đa."""

    ten_loai = models.CharField('Tên loại tài sản', max_length=100, unique=True)
    ty_le_cho_vay = models.DecimalField(
        'Tỷ lệ cho vay tối đa (%)',
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00')), MaxValueValidator(Decimal('100.00'))],
        help_text='Ví dụ: 70.00 nghĩa là cho vay tối đa 70% giá định giá.',
    )
    mo_ta = models.TextField('Mô tả', blank=True)

    class Meta:
        verbose_name = 'Loại tài sản'
        verbose_name_plural = 'Loại tài sản'
        ordering = ['ten_loai']

    def __str__(self):
        return f'{self.ten_loai} (Tối đa {self.ty_le_cho_vay}%)'


class GoiLai(models.Model):
    """Gói lãi suất tuân thủ trần 20%/năm (tối đa 1.64%/tháng theo 30 ngày)."""

    ten_goi = models.CharField('Tên gói lãi', max_length=100, unique=True)
    lai_suat_thang = models.DecimalField(
        'Lãi suất tháng (%/tháng)',
        max_digits=4,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal('0.01')),
            MaxValueValidator(settings.MAX_MONTHLY_INTEREST_RATE),
        ],
        help_text='Tối đa 1.64%/tháng (20%/năm theo Điều 468 BLDS 2015).',
    )
    ky_han_ngay = models.PositiveIntegerField(
        'Kỳ hạn (ngày)',
        validators=[MinValueValidator(1), MaxValueValidator(365)],
        default=30,
    )
    mo_ta = models.TextField('Mô tả', blank=True)
    dang_su_dung = models.BooleanField('Đang sử dụng', default=True)

    class Meta:
        verbose_name = 'Gói lãi'
        verbose_name_plural = 'Gói lãi'
        ordering = ['lai_suat_thang', 'ky_han_ngay']

    def clean(self):
        super().clean()
        if self.lai_suat_thang is not None and self.lai_suat_thang > settings.MAX_MONTHLY_INTEREST_RATE:
            raise ValidationError({
                'lai_suat_thang': f'Lãi suất không được vượt quá {settings.MAX_MONTHLY_INTEREST_RATE}%/tháng (20%/năm).'
            })

    def __str__(self):
        return f'{self.ten_goi} ({self.lai_suat_thang}%/tháng - {self.ky_han_ngay} ngày)'


class KhachHang(models.Model):
    """Khách hàng cầm cố tài sản."""

    ho_ten = models.CharField('Họ và tên', max_length=150)
    cccd = models.CharField('Số CCCD', max_length=12, unique=True, validators=[cccd_validator])
    so_dien_thoai = models.CharField('Số điện thoại', max_length=15, validators=[sdt_validator])
    dia_chi = models.CharField('Địa chỉ', max_length=255)
    ngay_tao = models.DateTimeField('Ngày tạo', auto_now_add=True)

    class Meta:
        verbose_name = 'Khách hàng'
        verbose_name_plural = 'Khách hàng'
        ordering = ['-ngay_tao']

    def __str__(self):
        return f'{self.ho_ten} - {self.so_dien_thoai}'


class TaiSan(models.Model):
    """Tài sản cầm cố thuộc sở hữu khách hàng."""

    class TrangThai(models.TextChoices):
        DANG_CAM = 'DangCam', 'Đang cầm'
        DA_TRA = 'DaTra', 'Đã trả'
        CHO_THANH_LY = 'ChoThanhLy', 'Chờ thanh lý'
        DA_THANH_LY = 'DaThanhLy', 'Đã thanh lý'

    ten_tai_san = models.CharField('Tên tài sản', max_length=150)
    loai_tai_san = models.ForeignKey(
        LoaiTaiSan,
        on_delete=models.PROTECT,
        related_name='tai_sans',
        verbose_name='Loại tài sản',
    )
    chu_so_huu = models.ForeignKey(
        KhachHang,
        on_delete=models.PROTECT,
        related_name='tai_sans',
        verbose_name='Chủ sở hữu',
    )
    mo_ta = models.TextField('Mô tả chi tiết', blank=True)
    hinh_anh = models.ImageField('Hình ảnh', upload_to='tai_san/', blank=True, null=True)
    trang_thai = models.CharField(
        'Trạng thái',
        max_length=20,
        choices=TrangThai.choices,
        default=TrangThai.DANG_CAM,
    )
    ngay_tao = models.DateTimeField('Ngày tạo', auto_now_add=True)

    class Meta:
        verbose_name = 'Tài sản'
        verbose_name_plural = 'Tài sản'
        ordering = ['-ngay_tao']

    def __str__(self):
        return f'{self.ten_tai_san} ({self.get_trang_thai_display()})'


class HopDong(models.Model):
    """Hợp đồng cầm đồ (form chính)."""

    class TrangThai(models.TextChoices):
        DANG_CAM = 'DangCam', 'Đang cầm'
        QUA_HAN = 'QuaHan', 'Quá hạn'
        DA_CHUOC = 'DaChuoc', 'Đã chuộc'
        DA_THANH_LY = 'DaThanhLy', 'Đã thanh lý'

    ma_hop_dong = models.CharField('Mã hợp đồng', max_length=30, unique=True)
    khach_hang = models.ForeignKey(
        KhachHang,
        on_delete=models.PROTECT,
        related_name='hop_dongs',
        verbose_name='Khách hàng',
    )
    nhan_vien = models.ForeignKey(
        'core.NhanVien',
        on_delete=models.PROTECT,
        related_name='hop_dongs',
        verbose_name='Nhân viên lập',
    )
    goi_lai = models.ForeignKey(
        GoiLai,
        on_delete=models.PROTECT,
        related_name='hop_dongs',
        verbose_name='Gói lãi',
    )
    lai_suat_chot = models.DecimalField(
        'Lãi suất chốt (%/tháng)',
        max_digits=4,
        decimal_places=2,
        help_text='Chốt tại ngày lập hợp đồng.',
    )
    ky_han_chot = models.PositiveIntegerField('Kỳ hạn chốt (ngày)', default=30)
    tong_dinh_gia = models.DecimalField('Tổng định giá (VNĐ)', max_digits=14, decimal_places=0, default=0)
    han_muc_toi_da = models.DecimalField('Hạn mức vay tối đa (VNĐ)', max_digits=14, decimal_places=0, default=0)
    so_tien_vay = models.DecimalField(
        'Số tiền vay (VNĐ)',
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(Decimal('10000'))],
    )
    ngay_cam = models.DateField('Ngày cầm', default=timezone.localdate)
    ngay_den_han = models.DateField('Ngày đến hạn')
    ngay_tinh_lai_cuoi = models.DateField('Ngày tính lãi cuối', default=timezone.localdate)
    trang_thai = models.CharField(
        'Trạng thái',
        max_length=20,
        choices=TrangThai.choices,
        default=TrangThai.DANG_CAM,
    )
    da_bao_khach_thanh_ly = models.BooleanField('Đã báo khách trước khi thanh lý', default=False)
    ghi_chu = models.TextField('Ghi chú', blank=True)
    ngay_tao = models.DateTimeField('Ngày tạo', auto_now_add=True)

    class Meta:
        verbose_name = 'Hợp đồng cầm đồ'
        verbose_name_plural = 'Hợp đồng cầm đồ'
        ordering = ['-ngay_tao']

    def __str__(self):
        return f'{self.ma_hop_dong} - {self.khach_hang.ho_ten}'

    @property
    def is_active(self):
        return self.trang_thai in (self.TrangThai.DANG_CAM, self.TrangThai.QUA_HAN)

    def so_ngay_qua_han(self, ref_date=None):
        ref_date = ref_date or timezone.localdate()
        if not self.is_active or ref_date <= self.ngay_den_han:
            return 0
        return (ref_date - self.ngay_den_han).days


class ChiTietHopDong(models.Model):
    """Chi tiết tài sản trong hợp đồng (form phụ)."""

    hop_dong = models.ForeignKey(
        HopDong,
        on_delete=models.CASCADE,
        related_name='chi_tiets',
        verbose_name='Hợp đồng',
    )
    tai_san = models.ForeignKey(
        TaiSan,
        on_delete=models.PROTECT,
        related_name='chi_tiet_hop_dongs',
        verbose_name='Tài sản',
    )
    gia_dinh_gia = models.DecimalField(
        'Giá định giá (VNĐ)',
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(Decimal('10000'))],
    )
    han_muc_tai_san = models.DecimalField(
        'Hạn mức cho vay (VNĐ)',
        max_digits=14,
        decimal_places=0,
        default=0,
    )
    ghi_chu = models.CharField('Ghi chú', max_length=255, blank=True)

    class Meta:
        verbose_name = 'Chi tiết hợp đồng'
        verbose_name_plural = 'Chi tiết hợp đồng'
        unique_together = ('hop_dong', 'tai_san')

    def clean(self):
        super().clean()
        if self.tai_san_id and self.hop_dong_id:
            active_exists = ChiTietHopDong.objects.filter(
                tai_san=self.tai_san,
                hop_dong__trang_thai__in=[HopDong.TrangThai.DANG_CAM, HopDong.TrangThai.QUA_HAN],
            ).exclude(hop_dong=self.hop_dong).exists()
            if active_exists:
                raise ValidationError('Tài sản này đang thuộc một hợp đồng khác còn hiệu lực.')

    def __str__(self):
        return f'{self.hop_dong.ma_hop_dong} - {self.tai_san.ten_tai_san}'


class PhieuThu(models.Model):
    """Phiếu thu đóng lãi, chuộc đồ, hoặc phí dịch vụ thực tế."""

    class LoaiThu(models.TextChoices):
        DONG_LAI = 'DongLai', 'Đóng lãi / Gia hạn'
        CHUOC_DO = 'ChuocDo', 'Chuộc tài sản'
        PHI_DICH_VU = 'PhiDichVu', 'Phí dịch vụ riêng'

    class PhuongThuc(models.TextChoices):
        TIEN_MAT = 'TienMat', 'Tiền mặt'
        CHUYEN_KHOAN = 'ChuyenKhoan', 'Chuyển khoản'

    ma_phieu = models.CharField('Mã phiếu thu', max_length=30, unique=True)
    hop_dong = models.ForeignKey(
        HopDong,
        on_delete=models.PROTECT,
        related_name='phieu_thus',
        verbose_name='Hợp đồng',
    )
    nhan_vien = models.ForeignKey(
        'core.NhanVien',
        on_delete=models.PROTECT,
        related_name='phieu_thus',
        verbose_name='Nhân viên thu',
    )
    loai_thu = models.CharField('Loại thu', max_length=20, choices=LoaiThu.choices)
    tien_goc = models.DecimalField('Tiền gốc (VNĐ)', max_digits=14, decimal_places=0, default=0)
    tien_lai = models.DecimalField('Tiền lãi (VNĐ)', max_digits=14, decimal_places=0, default=0)
    phi_dich_vu = models.DecimalField('Phí dịch vụ (VNĐ)', max_digits=14, decimal_places=0, default=0)
    ly_do_phi = models.CharField('Lý do phí dịch vụ', max_length=255, blank=True)
    so_tien = models.DecimalField('Tổng tiền thu (VNĐ)', max_digits=14, decimal_places=0)
    phuong_thuc = models.CharField(
        'Phương thức',
        max_length=20,
        choices=PhuongThuc.choices,
        default=PhuongThuc.TIEN_MAT,
    )
    ngay_thu = models.DateTimeField('Ngày thu', default=timezone.now)
    ghi_chu = models.TextField('Ghi chú', blank=True)

    class Meta:
        verbose_name = 'Phiếu thu'
        verbose_name_plural = 'Phiếu thu'
        ordering = ['-ngay_thu']

    def __str__(self):
        return f'{self.ma_phieu} - {self.get_loai_thu_display()} ({self.so_tien:,.0f} đ)'


class ThanhLy(models.Model):
    """Biên bản thanh lý tài sản quá hạn."""

    hop_dong = models.OneToOneField(
        HopDong,
        on_delete=models.PROTECT,
        related_name='thanh_ly',
        verbose_name='Hợp đồng',
    )
    quan_ly = models.ForeignKey(
        'core.NhanVien',
        on_delete=models.PROTECT,
        related_name='thanh_lys',
        verbose_name='Quản lý duyệt',
    )
    ngay_thanh_ly = models.DateTimeField('Ngày thanh lý', default=timezone.now)
    gia_ban = models.DecimalField(
        'Giá bán thanh lý (VNĐ)',
        max_digits=14,
        decimal_places=0,
        validators=[MinValueValidator(Decimal('0'))],
    )
    tong_no_goc = models.DecimalField('Nợ gốc (VNĐ)', max_digits=14, decimal_places=0, default=0)
    tong_lai_chua_thu = models.DecimalField('Lãi chưa thu (VNĐ)', max_digits=14, decimal_places=0, default=0)
    chi_phi_thanh_ly = models.DecimalField('Chi phí thanh lý (VNĐ)', max_digits=14, decimal_places=0, default=0)
    tien_tra_khach = models.DecimalField('Tiền thừa trả khách (VNĐ)', max_digits=14, decimal_places=0, default=0)
    ghi_chu = models.TextField('Ghi chú thỏa thuận', blank=True)

    class Meta:
        verbose_name = 'Thanh lý'
        verbose_name_plural = 'Thanh lý'
        ordering = ['-ngay_thanh_ly']

    def __str__(self):
        return f'Thanh lý {self.hop_dong.ma_hop_dong} - {self.gia_ban:,.0f} đ'
