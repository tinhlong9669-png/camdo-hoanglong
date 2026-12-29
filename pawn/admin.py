from django.contrib import admin

from pawn.models import (
    ChiTietHopDong,
    GoiLai,
    HopDong,
    KhachHang,
    LoaiTaiSan,
    PhieuThu,
    TaiSan,
    ThanhLy,
)


class ChiTietHopDongInline(admin.TabularInline):
    model = ChiTietHopDong
    extra = 0


@admin.register(LoaiTaiSan)
class LoaiTaiSanAdmin(admin.ModelAdmin):
    list_display = ('ten_loai', 'ty_le_cho_vay')
    search_fields = ('ten_loai',)


@admin.register(GoiLai)
class GoiLaiAdmin(admin.ModelAdmin):
    list_display = ('ten_goi', 'lai_suat_thang', 'ky_han_ngay', 'dang_su_dung')
    list_filter = ('dang_su_dung',)


@admin.register(KhachHang)
class KhachHangAdmin(admin.ModelAdmin):
    list_display = ('ho_ten', 'cccd', 'so_dien_thoai', 'dia_chi', 'ngay_tao')
    search_fields = ('ho_ten', 'cccd', 'so_dien_thoai')


@admin.register(TaiSan)
class TaiSanAdmin(admin.ModelAdmin):
    list_display = ('ten_tai_san', 'loai_tai_san', 'chu_so_huu', 'trang_thai')
    list_filter = ('trang_thai', 'loai_tai_san')
    search_fields = ('ten_tai_san', 'chu_so_huu__ho_ten')


@admin.register(HopDong)
class HopDongAdmin(admin.ModelAdmin):
    list_display = ('ma_hop_dong', 'khach_hang', 'so_tien_vay', 'ngay_cam', 'ngay_den_han', 'trang_thai')
    list_filter = ('trang_thai',)
    search_fields = ('ma_hop_dong', 'khach_hang__ho_ten', 'khach_hang__so_dien_thoai')
    inlines = [ChiTietHopDongInline]


@admin.register(PhieuThu)
class PhieuThuAdmin(admin.ModelAdmin):
    list_display = ('ma_phieu', 'hop_dong', 'loai_thu', 'so_tien', 'phuong_thuc', 'ngay_thu')
    list_filter = ('loai_thu', 'phuong_thuc')
    search_fields = ('ma_phieu', 'hop_dong__ma_hop_dong')


@admin.register(ThanhLy)
class ThanhLyAdmin(admin.ModelAdmin):
    list_display = ('hop_dong', 'quan_ly', 'gia_ban', 'tien_tra_khach', 'ngay_thanh_ly')
