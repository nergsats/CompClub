from django.urls import path
from . import views

app_name = 'club'

urlpatterns = [
    path('', views.index, name='index'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('cabinet/', views.cabinet_view, name='cabinet'),
    path('admin-panel/', views.admin_panel_view, name='admin_panel'),
    path('owner/', views.owner_panel_view, name='owner_panel'),

    # JSON API
    path('api/pcs/', views.api_pcs_status, name='api_pcs_status'),
    path('api/book/', views.api_book_pc, name='api_book_pc'),
    path('api/cancel-booking/', views.api_cancel_my_booking, name='api_cancel_my_booking'),
    path('api/topup/', views.api_topup_balance, name='api_topup_balance'),
    path('api/admin/pc-action/', views.api_admin_pc_action, name='api_admin_pc_action'),
    path('api/owner/update-zone/', views.api_owner_update_zone, name='api_owner_update_zone'),
    path('api/owner/update-discount/', views.api_owner_update_discount, name='api_owner_update_discount'),
]
