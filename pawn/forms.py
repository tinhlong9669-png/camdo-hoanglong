from decimal import Decimal

from django import forms
from django.conf import settings
from django.utils import timezone

from pawn.models import (
    GoiLai, HopDong, KhachHang, LoaiTaiSan, PhieuThu, TaiSan, cccd_validator, sdt_validator,
)


class VndDecimalField(forms.DecimalField):
    """Ô nhập tiền VNĐ cho phép gõ tự do có dấu chấm ngăn cách hàng nghìn (vd: 10.000.000)."""

    def to_python(self, value):
        if isinstance(value, str):
            value = value.replace('.', '').replace(',', '').replace(' ', '').strip()
        return super().to_python(value)


class LoaiTaiSanForm(forms.ModelForm):
    class Meta:
        model = LoaiTaiSan
        fields = ['ten_loai', 'ty_le_cho_vay', 'mo_ta']
        widgets = {
            'ty_le_cho_vay': forms.NumberInput(attrs={'step': '5', 'min': '5', 'max': '100'}),
        }


class GoiLaiForm(forms.ModelForm):
    class Meta:
        model = GoiLai
        fields = ['ten_goi', 'lai_suat_thang', 'ky_han_ngay', 'mo_ta', 'dang_su_dung']
        widgets = {
            'lai_suat_thang': forms.TextInput(attrs={'inputmode': 'decimal', 'placeholder': 'VD: 1.60 (tối đa 1.64)'}),
            'ky_han_ngay': forms.NumberInput(attrs={'step': '5', 'min': '5', 'max': '365'}),
        }

    def clean_lai_suat_thang(self):
        val = self.cleaned_data['lai_suat_thang']
        if val > settings.MAX_MONTHLY_INTEREST_RATE:
            raise forms.ValidationError(
                f'Lãi suất không được vượt quá {settings.MAX_MONTHLY_INTEREST_RATE}%/tháng (20%/năm theo BLDS 2015).'
            )
        return val


CCCD_ATTRS = {
    'inputmode': 'numeric',
    'maxlength': '12',
    'pattern': r'\d{12}',
    'class': 'form-control digit-only',
    'placeholder': 'CCCD 12 chữ số',
    'title': 'CCCD phải gồm đúng 12 chữ số',
}
SDT_ATTRS = {
    'inputmode': 'numeric',
    'maxlength': '11',
    'pattern': r'0\d{8,10}',
    'class': 'form-control digit-only',
    'placeholder': 'VD: 0912345678',
    'title': 'Số điện thoại bắt đầu bằng 0, gồm 9-11 chữ số',
}


class KhachHangForm(forms.ModelForm):
    class Meta:
        model = KhachHang
        fields = ['ho_ten', 'cccd', 'so_dien_thoai', 'dia_chi']
        widgets = {
            'cccd': forms.TextInput(attrs=CCCD_ATTRS),
            'so_dien_thoai': forms.TextInput(attrs=SDT_ATTRS),
        }


class TaiSanForm(forms.ModelForm):
    class Meta:
        model = TaiSan
        fields = ['ten_tai_san', 'loai_tai_san', 'chu_so_huu', 'mo_ta', 'hinh_anh']


class HopDongMasterForm(forms.Form):
    khach_hang = forms.ModelChoiceField(
        label='Khách hàng',
        queryset=KhachHang.objects.all(),
        required=False,
    )
    # Tùy chọn tạo nhanh khách mới nếu chưa có
    kh_ho_ten = forms.CharField(label='Họ tên khách mới', max_length=150, required=False)
    kh_cccd = forms.CharField(
        label='CCCD (12 số)', max_length=12, required=False,
        validators=[cccd_validator], widget=forms.TextInput(attrs=CCCD_ATTRS),
    )
    kh_sdt = forms.CharField(
        label='Số điện thoại', max_length=11, required=False,
        validators=[sdt_validator], widget=forms.TextInput(attrs=SDT_ATTRS),
    )
    kh_dia_chi = forms.CharField(label='Địa chỉ', max_length=255, required=False)

    goi_lai = forms.ModelChoiceField(
        label='Gói lãi suất',
        queryset=GoiLai.objects.filter(dang_su_dung=True),
    )
    so_tien_vay = VndDecimalField(
        label='Số tiền vay (VNĐ)',
        max_digits=14,
        decimal_places=0,
        min_value=Decimal('10000'),
        max_value=Decimal('100000000'),
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric',
            'class': 'form-control vnd-input',
            'placeholder': 'VD: 10.000.000 (tối đa 100 triệu)',
        }),
    )
    ngay_cam = forms.DateField(
        label='Ngày cầm',
        initial=timezone.localdate,
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    ghi_chu = forms.CharField(label='Ghi chú', required=False, widget=forms.Textarea(attrs={'rows': 2}))


class DongLaiForm(forms.Form):
    phuong_thuc = forms.ChoiceField(label='Phương thức thanh toán', choices=PhieuThu.PhuongThuc.choices)
    phi_dich_vu = VndDecimalField(
        label='Phí dịch vụ riêng (VNĐ)',
        max_digits=14,
        decimal_places=0,
        min_value=Decimal('0'),
        initial=Decimal('0'),
        required=False,
        widget=forms.TextInput(attrs={
            'inputmode': 'numeric',
            'class': 'form-control vnd-input',
            'placeholder': 'VD: 100.000',
        }),
    )
    ly_do_phi = forms.CharField(label='Lý do thu phí dịch vụ (nếu có)', max_length=255, required=False)
    ghi_chu = forms.CharField(label='Ghi chú', required=False)


class ThanhLyForm(forms.Form):
    gia_ban = VndDecimalField(
        label='Giá bán thanh lý (VNĐ)',
        max_digits=14,
        decimal_places=0,
        min_value=Decimal('0'),
        max_value=Decimal('100000000'),
        widget=forms.TextInput(attrs={'inputmode': 'numeric', 'class': 'form-control vnd-input'}),
    )
    chi_phi_thanh_ly = VndDecimalField(
        label='Chi phí thanh lý (VNĐ)',
        max_digits=14,
        decimal_places=0,
        min_value=Decimal('0'),
        initial=Decimal('0'),
        required=False,
        widget=forms.TextInput(attrs={'inputmode': 'numeric', 'class': 'form-control vnd-input'}),
    )
    ghi_chu = forms.CharField(label='Ghi chú thỏa thuận', required=False, widget=forms.Textarea(attrs={'rows': 2}))
