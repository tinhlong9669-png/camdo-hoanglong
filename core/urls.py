from django.urls import path

from core import views

app_name = 'core'

urlpatterns = [
    path('dang-nhap/', views.CustomLoginView.as_view(), name='login'),
    path('dang-xuat/', views.CustomLogoutView.as_view(), name='logout'),
    path('doi-mat-khau/', views.doi_mat_khau, name='doi_mat_khau'),
    path('quan-tri/', views.dashboard, name='dashboard'),
    path('quan-tri/bao-cao/', views.bao_cao_doanh_thu, name='bao_cao_doanh_thu'),
    path('quan-tri/bao-cao/excel/', views.xuat_bao_cao_excel, name='xuat_bao_cao_excel'),
    path('quan-tri/bao-cao/pdf/', views.xuat_bao_cao_pdf, name='xuat_bao_cao_pdf'),
    path('quan-tri/sao-luu/', views.sao_luu_csdl, name='sao_luu_csdl'),
    path('quan-tri/nhan-vien/', views.nhan_vien_list, name='nhan_vien_list'),
    path('quan-tri/nhan-vien/them/', views.nhan_vien_create, name='nhan_vien_create'),
    path('quan-tri/nhan-vien/<int:pk>/sua/', views.nhan_vien_edit, name='nhan_vien_edit'),
    path('quan-tri/nhan-vien/<int:pk>/khoa/', views.nhan_vien_toggle_lock, name='nhan_vien_toggle_lock'),
    path('quan-tri/nhan-vien/<int:pk>/dat-lai-mat-khau/', views.nhan_vien_reset_password, name='nhan_vien_reset_password'),
]
