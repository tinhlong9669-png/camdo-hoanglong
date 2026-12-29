from django.contrib import admin

from support.models import CauHoiThuongGap, HoiThoai, TinNhan


class TinNhanInline(admin.TabularInline):
    model = TinNhan
    extra = 0
    readonly_fields = ('thoi_gian',)


@admin.register(CauHoiThuongGap)
class CauHoiThuongGapAdmin(admin.ModelAdmin):
    list_display = ('cau_hoi', 'tu_khoa', 'thu_tu', 'hien_thi')
    list_filter = ('hien_thi',)
    search_fields = ('cau_hoi', 'tu_khoa')


@admin.register(HoiThoai)
class HoiThoaiAdmin(admin.ModelAdmin):
    list_display = ('ma_phien', 'khach_hang_ten', 'so_dien_thoai', 'trang_thai', 'cap_nhat_cuoi')
    list_filter = ('trang_thai',)
    inlines = [TinNhanInline]
