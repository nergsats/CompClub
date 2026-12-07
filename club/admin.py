from django.contrib import admin
from .models import Discount, Administrator, GamingZone, PCSpec, GamingPC, Client, Account, BookingSession


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'percent', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name',)


@admin.register(Administrator)
class AdministratorAdmin(admin.ModelAdmin):
    list_display = ('id', 'full_name', 'phone', 'shift', 'user')
    search_fields = ('full_name', 'phone', 'user__username')


@admin.register(GamingZone)
class GamingZoneAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'hourly_rate', 'administrator')
    list_filter = ('administrator',)
    search_fields = ('name',)


@admin.register(PCSpec)
class PCSpecAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'cpu', 'gpu', 'ram', 'monitor')
    search_fields = ('name', 'cpu', 'gpu')


@admin.register(GamingPC)
class GamingPCAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'zone', 'spec', 'status')
    list_filter = ('zone', 'status')
    search_fields = ('code',)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('id', 'full_name', 'phone', 'email', 'discount')
    list_filter = ('discount',)
    search_fields = ('full_name', 'phone', 'email')


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'client', 'balance', 'created_at')
    search_fields = ('user__username', 'client__full_name', 'client__phone')


@admin.register(BookingSession)
class BookingSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'pc', 'account', 'hours', 'applied_discount', 'total_price', 'status', 'created_at')
    list_filter = ('status', 'pc__zone')
    search_fields = ('pc__code', 'account__client__full_name')
