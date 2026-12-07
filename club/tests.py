import json
from decimal import Decimal
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from .models import Account, Administrator, BookingSession, Client, Discount, GamingPC, GamingZone, PCSpec


class CompClubBusinessRulesTest(TestCase):
    def setUp(self):
        self.adm_user = User.objects.create_user(username='adm', password='pass1234')
        self.admin = Administrator.objects.create(user=self.adm_user, full_name='Админ Тест', phone='+79000000001')
        self.zone = GamingZone.objects.create(name='Standard', hourly_rate=Decimal('200.00'), administrator=self.admin)
        self.spec = PCSpec.objects.create(name='Base', cpu='Ryzen 5', gpu='RTX 4060', ram='32GB', monitor='165Hz', peripherals='Logitech')
        self.pc_free = GamingPC.objects.create(code='PC-1', zone=self.zone, spec=self.spec, status=GamingPC.STATUS_FREE)
        self.pc_broken = GamingPC.objects.create(code='PC-2', zone=self.zone, spec=self.spec, status=GamingPC.STATUS_MAINTENANCE)
        self.discount = Discount.objects.create(name='Студенческая', percent=10)

        self.client_user = User.objects.create_user(username='gamer', password='pass1234')
        self.client_obj = Client.objects.create(full_name='Игрок Тест', phone='+79000000002', discount=self.discount)
        self.account = Account.objects.create(user=self.client_user, client=self.client_obj, balance=Decimal('300.00'))

    def test_registration_saves_to_three_tables(self):
        resp = self.client.post(reverse('club:register'), {
            'full_name': 'Новый Игрок',
            'phone': '+79009998877',
            'email': 'new@test.ru',
            'username': 'newgamer',
            'password': 'secret',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(User.objects.filter(username='newgamer').exists())
        self.assertTrue(Client.objects.filter(phone='+79009998877').exists())
        self.assertTrue(Account.objects.filter(user__username='newgamer', balance=Decimal('500.00')).exists())

    def test_booking_applies_discount_and_prevents_double_booking(self):
        self.client.force_login(self.client_user)
        # 1 час * 200 ₽ - 10% = 180 ₽
        resp = self.client.post(
            reverse('club:api_book_pc'),
            data=json.dumps({'pc_id': self.pc_free.id, 'hours': 1}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal('120.00'))

        # Повторная бронь того же ПК должна быть отклонена
        resp2 = self.client.post(
            reverse('club:api_book_pc'),
            data=json.dumps({'pc_id': self.pc_free.id, 'hours': 1}),
            content_type='application/json',
        )
        self.assertEqual(resp2.status_code, 400)

    def test_cannot_book_maintenance_pc(self):
        self.client.force_login(self.client_user)
        resp = self.client.post(
            reverse('club:api_book_pc'),
            data=json.dumps({'pc_id': self.pc_broken.id, 'hours': 1}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)

    def test_balance_cannot_go_negative(self):
        self.client.force_login(self.client_user)
        # 5 часов * 200 * 0.9 = 900 ₽ > 300 ₽
        resp = self.client.post(
            reverse('club:api_book_pc'),
            data=json.dumps({'pc_id': self.pc_free.id, 'hours': 5}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 400)
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance, Decimal('300.00'))

    def test_discount_db_constraint_max_30(self):
        with self.assertRaises(IntegrityError):
            Discount.objects.create(name='Слишком большая', percent=50)
