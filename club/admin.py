from django.contrib import admin
from .models import Discount, Administrator, GamingZone, PCSpec, GamingPC, Client, Account, BookingSession


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = ('balance', 'percent')
    ordering = ('balance',)


@admin.register(Administrator)
class AdministratorAdmin(admin.ModelAdmin):
    list_display = ('id', 'last_name', 'first_name', 'phone', 'shift_number', 'user')
    search_fields = ('last_name', 'first_name', 'phone', 'user__username')


@admin.register(GamingZone)
class GamingZoneAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'hourly_rate', 'seats', 'administrator')
    list_filter = ('administrator',)
    search_fields = ('name',)


@admin.register(PCSpec)
class PCSpecAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'cpu', 'gpu', 'ram', 'monitor')
    search_fields = ('name', 'cpu', 'gpu')


@admin.register(GamingPC)
class GamingPCAdmin(admin.ModelAdmin):
    list_display = ('id', 'code', 'place_number', 'zone', 'spec', 'status')
    list_filter = ('zone', 'status')
    search_fields = ('code',)


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('id', 'last_name', 'first_name', 'phone', 'email')
    search_fields = ('last_name', 'first_name', 'phone', 'email')


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ('id', 'login', 'user', 'client', 'balance', 'created_at')
    search_fields = ('login', 'client__last_name', 'client__phone')


@admin.register(BookingSession)
class BookingSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'pc', 'account', 'hours', 'applied_discount', 'total_price', 'status', 'created_at')
    list_filter = ('status', 'pc__zone')
    search_fields = ('pc__code', 'account__client__last_name')