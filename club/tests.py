import json
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import (
    Account, Administrator, BookingSession, Client, Discount, GamingPC, GamingZone, PCSpec,
    normalize_phone, split_full_name,
)


class BaseData(TestCase):
    def setUp(self):
        for balance, percent in ((1000, 5), (3000, 10), (5000, 15)):
            Discount.objects.create(balance=Decimal(balance), percent=percent)
        admin_user = User.objects.create_user('adm', password='adm12345')
        self.admin = Administrator.objects.create(
            user=admin_user, last_name='Смирнов', first_name='Дмитрий',
            shift_number=1, phone='+7 922 123-45-67',
        )
        self.zone = GamingZone.objects.create(
            name='VIP', hourly_rate=Decimal('250.00'), seats=5, administrator=self.admin,
        )
        self.spec = PCSpec.objects.create(
            name='Test', cpu='CPU', gpu='GPU', ram='32 GB', monitor='27"',
        )
        self.pc = GamingPC.objects.create(code='T-01', place_number=1, zone=self.zone, spec=self.spec)
        self.pc2 = GamingPC.objects.create(
            code='T-02', place_number=2, zone=self.zone, spec=self.spec,
            status=GamingPC.STATUS_MAINTENANCE,
        )

    def make_client(self, username, balance, phone):
        user = User.objects.create_user(username, password='pass1234')
        client = Client.objects.create(last_name='Петров', first_name='Иван', phone=phone)
        account = Account.objects.create(user=user, client=client, balance=Decimal(balance))
        return user, account

    def book(self, pc_id, hours=2):
        return self.client.post(
            reverse('club:api_book_pc'),
            data=json.dumps({'pc_id': pc_id, 'hours': hours}),
            content_type='application/json',
        )


class DiscountTests(BaseData):
    def test_ladder_picks_highest_threshold_not_above_balance(self):
        self.assertIsNone(Discount.for_balance(Decimal('500')))
        self.assertEqual(Discount.for_balance(Decimal('1000')).percent, 5)
        self.assertEqual(Discount.for_balance(Decimal('4999.99')).percent, 10)
        self.assertEqual(Discount.for_balance(Decimal('9000')).percent, 15)

    def test_client_percent_from_account_balance(self):
        _, acc = self.make_client('u1', '3500.00', '+7 900 000-00-01')
        self.assertEqual(acc.client.get_active_discount_percent(), 10)

    def test_no_discount_when_balance_low(self):
        _, acc = self.make_client('u2', '100.00', '+7 900 000-00-02')
        self.assertEqual(acc.client.get_active_discount_percent(), 0)


class HelperTests(TestCase):
    def test_phone(self):
        self.assertEqual(normalize_phone('8 (912) 345-67-89'), '+7 912 345-67-89')
        self.assertIsNone(normalize_phone('12345'))

    def test_split_name(self):
        self.assertEqual(split_full_name('иванов иван петрович'), ('Иванов', 'Иван', 'Петрович'))
        self.assertIsNone(split_full_name('Иванов'))


class BookingTests(BaseData):
    def test_booking_applies_discount_and_charges_balance(self):
        user, acc = self.make_client('u3', '3500.00', '+7 900 000-00-03')
        self.client.login(username='u3', password='pass1234')
        resp = self.book(self.pc.id, 2)
        self.assertEqual(resp.status_code, 200)
        acc.refresh_from_db()
        self.assertEqual(acc.balance, Decimal('3050.00'))
        session = BookingSession.objects.get()
        self.assertEqual(session.applied_discount, 10)
        self.assertEqual(session.total_price, Decimal('450.00'))
        self.pc.refresh_from_db()
        self.assertEqual(self.pc.status, GamingPC.STATUS_BOOKED)

    def test_insufficient_balance(self):
        self.make_client('u4', '100.00', '+7 900 000-00-04')
        self.client.login(username='u4', password='pass1234')
        self.assertEqual(self.book(self.pc.id, 2).status_code, 400)
        self.assertFalse(BookingSession.objects.exists())

    def test_maintenance_pc_cannot_be_booked(self):
        self.make_client('u5', '3500.00', '+7 900 000-00-05')
        self.client.login(username='u5', password='pass1234')
        self.assertEqual(self.book(self.pc2.id, 1).status_code, 400)

    def test_one_pc_one_client(self):
        self.make_client('u6', '3500.00', '+7 900 000-00-06')
        self.make_client('u7', '3500.00', '+7 900 000-00-07')
        self.client.login(username='u6', password='pass1234')
        self.assertEqual(self.book(self.pc.id, 1).status_code, 200)
        self.client.logout()
        self.client.login(username='u7', password='pass1234')
        self.assertEqual(self.book(self.pc.id, 1).status_code, 400)

    def test_status_stored_in_russian_in_db(self):
        from django.db import connection
        with connection.cursor() as cur:
            cur.execute('SELECT "Статус" FROM "Игровой_ПК" WHERE "ID_ПК" = %s', [self.pc2.id])
            self.assertEqual(cur.fetchone()[0], 'Ремонт')
