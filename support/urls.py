from django.urls import path

from support import views

app_name = 'support'

urlpatterns = [
    path('', views.customer_home, name='home'),
    path('gioi-thieu/', views.gioi_thieu, name='gioi_thieu'),
    path('tra-cuu/', views.tra_cuu_hop_dong, name='tra_cuu'),
    path('tra-cuu/qr/<int:pk>/', views.tra_cuu_qr_thanh_toan, name='tra_cuu_qr'),
    path('tra-cuu/trang-thai-thanh-toan/<int:pk>/', views.tra_cuu_trang_thai_thanh_toan, name='tra_cuu_payment_status'),
    path('tra-cuu/mo-phong-sepay/<int:pk>/', views.tra_cuu_mo_phong_sepay, name='tra_cuu_simulate_sepay'),
    path('tra-cuu/bao-chuyen-khoan/<int:pk>/', views.tra_cuu_bao_chuyen_khoan, name='tra_cuu_bao_ck'),
    path('api/sepay/webhook/', views.sepay_webhook, name='sepay_webhook'),
    path('robots.txt', views.robots_txt, name='robots_txt'),
    path('sitemap.xml', views.sitemap_xml, name='sitemap_xml'),
    path('api/chat/send/', views.chat_send, name='chat_send'),
    path('api/chat/verify/', views.chat_verify_contract, name='chat_verify'),
    path('api/chat/staff/', views.chat_request_staff, name='chat_staff'),
    path('api/chat/poll/', views.chat_poll, name='chat_poll'),

    path('quan-tri/cskh/', views.cskh_queue, name='cskh_queue'),
    path('quan-tri/cskh/<int:pk>/', views.cskh_detail, name='cskh_detail'),
    path('quan-tri/cskh/<int:pk>/poll/', views.cskh_detail_poll, name='cskh_detail_poll'),
    path('quan-tri/faq/', views.faq_list, name='faq_list'),
    path('quan-tri/faq/them/', views.faq_create, name='faq_create'),
    path('quan-tri/faq/<int:pk>/sua/', views.faq_edit, name='faq_edit'),
    path('quan-tri/faq/<int:pk>/xoa/', views.faq_delete, name='faq_delete'),
]
