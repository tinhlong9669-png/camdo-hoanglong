from django import forms

from support.models import CauHoiThuongGap


class CauHoiThuongGapForm(forms.ModelForm):
    class Meta:
        model = CauHoiThuongGap
        fields = ['cau_hoi', 'tu_khoa', 'cau_tra_loi', 'thu_tu', 'hien_thi']
