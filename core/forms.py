from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import Group, User

from core.models import NhanVien


class NhanVienCreateForm(forms.Form):
    username = forms.CharField(label='Tên đăng nhập', max_length=150)
    password = forms.CharField(label='Mật khẩu ban đầu', min_length=8, widget=forms.PasswordInput)
    ho_ten = forms.CharField(label='Họ và tên', max_length=150)
    so_dien_thoai = forms.CharField(label='Số điện thoại', max_length=15, required=False)
    chuc_vu = forms.CharField(label='Chức vụ', max_length=50, initial='Nhân viên')
    vai_tro = forms.ChoiceField(
        label='Vai trò',
        choices=[('NhanVien', 'Nhân viên'), ('QuanLy', 'Quản lý')],
        initial='NhanVien',
    )

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('Tên đăng nhập này đã tồn tại.')
        return username


class NhanVienUpdateForm(forms.ModelForm):
    vai_tro = forms.ChoiceField(
        label='Vai trò',
        choices=[('NhanVien', 'Nhân viên'), ('QuanLy', 'Quản lý')],
    )

    class Meta:
        model = NhanVien
        fields = ['ho_ten', 'so_dien_thoai', 'chuc_vu', 'trang_thai']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields['vai_tro'].initial = 'QuanLy' if self.instance.is_quan_ly else 'NhanVien'


class ResetPasswordForm(forms.Form):
    new_password = forms.CharField(
        label='Mật khẩu mới (tối thiểu 8 ký tự)',
        min_length=8,
        widget=forms.PasswordInput,
    )


class DoiMatKhauForm(PasswordChangeForm):
    def clean_new_password1(self):
        pw = self.cleaned_data.get('new_password1', '')
        if len(pw) < 8:
            raise forms.ValidationError('Mật khẩu mới phải có tối thiểu 8 ký tự.')
        return pw
