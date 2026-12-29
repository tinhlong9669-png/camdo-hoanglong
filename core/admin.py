from django import forms
from django.contrib import admin
from django.contrib.auth.models import Group, User

from core.models import NhanVien
from pawn.forms import SDT_ATTRS
from pawn.models import sdt_validator


class NhanVienAddForm(forms.ModelForm):
    """Form thêm nhân viên trong /admin/: tạo luôn tài khoản đăng nhập trong 1 bước."""

    username = forms.CharField(label='Tên đăng nhập', max_length=150)
    password = forms.CharField(label='Mật khẩu (tối thiểu 8 ký tự)', min_length=8, widget=forms.PasswordInput)
    vai_tro = forms.ChoiceField(
        label='Vai trò',
        choices=[('NhanVien', 'Nhân viên'), ('QuanLy', 'Quản lý')],
        initial='NhanVien',
    )

    class Meta:
        model = NhanVien
        fields = ['ho_ten', 'so_dien_thoai', 'chuc_vu', 'trang_thai', 'ngay_vao_lam']
        widgets = {'so_dien_thoai': forms.TextInput(attrs=SDT_ATTRS)}

    def clean_so_dien_thoai(self):
        sdt = (self.cleaned_data.get('so_dien_thoai') or '').strip()
        if sdt:
            sdt_validator(sdt)
        return sdt

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError('Tên đăng nhập này đã tồn tại, vui lòng chọn tên khác.')
        return username

    def save(self, commit=True):
        nv = super().save(commit=False)
        cd = self.cleaned_data
        user = User.objects.create_user(username=cd['username'], password=cd['password'])
        group, _ = Group.objects.get_or_create(name=cd['vai_tro'])
        user.groups.add(group)
        nv.user = user
        if commit:
            nv.save()
        return nv


@admin.register(NhanVien)
class NhanVienAdmin(admin.ModelAdmin):
    list_display = ('ho_ten', 'user', 'so_dien_thoai', 'chuc_vu', 'trang_thai', 'ngay_vao_lam')
    list_filter = ('trang_thai', 'chuc_vu')
    search_fields = ('ho_ten', 'user__username', 'so_dien_thoai')

    add_fields = ('username', 'password', 'vai_tro', 'ho_ten', 'so_dien_thoai', 'chuc_vu', 'trang_thai', 'ngay_vao_lam')

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs['form'] = NhanVienAddForm
            kwargs['fields'] = self.add_fields
        return super().get_form(request, obj, **kwargs)

    def get_fields(self, request, obj=None):
        if obj is None:
            return self.add_fields
        return super().get_fields(request, obj)

    def get_readonly_fields(self, request, obj=None):
        # Khi sửa: không cho đổi tài khoản gắn với hồ sơ để tránh lỗi trùng
        return ('user',) if obj else ()
