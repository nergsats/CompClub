from django.contrib import admin
from django.urls import path, include

admin.site.site_header = 'CompClub — Администрирование БД'
admin.site.site_title = 'CompClub Admin'
admin.site.index_title = 'Управление таблицами CyberClubDB'

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('club.urls')),
]
