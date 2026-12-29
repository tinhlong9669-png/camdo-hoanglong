from django.urls import path

from pawn import views

app_name = 'pawn'

urlpatterns = [
    path('loai-tai-san/', views.loai_tai_san_list, name='loai_tai_san_list'),
    path('loai-tai-san/them/', views.loai_tai_san_create, name='loai_tai_san_create'),
    path('loai-tai-san/<int:pk>/sua/', views.loai_tai_san_edit, name='loai_tai_san_edit'),
    path('loai-tai-san/<int:pk>/xoa/', views.loai_tai_san_delete, name='loai_tai_san_delete'),

    path('goi-lai/', views.goi_lai_list, name='goi_lai_list'),
    path('goi-lai/them/', views.goi_lai_create, name='goi_lai_create'),
    path('goi-lai/<int:pk>/sua/', views.goi_lai_edit, name='goi_lai_edit'),

    path('khach-hang/', views.khach_hang_list, name='khach_hang_list'),
    path('khach-hang/them/', views.khach_hang_create, name='khach_hang_create'),
    path('khach-hang/<int:pk>/', views.khach_hang_detail, name='khach_hang_detail'),
    path('khach-hang/<int:pk>/sua/', views.khach_hang_edit, name='khach_hang_edit'),

    path('tai-san/', views.tai_san_list, name='tai_san_list'),
    path('tai-san/them/', views.tai_san_create, name='tai_san_create'),
    path('tai-san/<int:pk>/sua/', views.tai_san_edit, name='tai_san_edit'),

    path('hop-dong/', views.hop_dong_list, name='hop_dong_list'),
    path('hop-dong/lap-moi/', views.hop_dong_create, name='hop_dong_create'),
    path('hop-dong/<int:pk>/', views.hop_dong_detail, name='hop_dong_detail'),
    path('hop-dong/<int:pk>/dong-lai/', views.hop_dong_dong_lai, name='hop_dong_dong_lai'),
    path('hop-dong/<int:pk>/chuoc/', views.hop_dong_chuoc, name='hop_dong_chuoc'),
    path('hop-dong/<int:pk>/bao-khach/', views.hop_dong_bao_khach_thanh_ly, name='hop_dong_bao_khach'),
    path('hop-dong/<int:pk>/thanh-ly/', views.hop_dong_thanh_ly, name='hop_dong_thanh_ly'),
    path('hop-dong/<int:pk>/pdf/', views.hop_dong_pdf, name='hop_dong_pdf'),
    path('hop-dong/<int:pk>/qr-thanh-toan/', views.hop_dong_qr_thanh_toan, name='hop_dong_qr_thanh_toan'),
    path('phieu-thu/<int:pk>/pdf/', views.phieu_thu_pdf, name='phieu_thu_pdf'),
    path('canh-bao-den-han/', views.canh_bao_den_han, name='canh_bao_den_han'),
]
