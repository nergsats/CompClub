from decimal import Decimal
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db.models import Max
from django.utils import timezone

from club.models import (
    Account, Administrator, BookingSession, Client, Discount, GamingPC, GamingZone, PCSpec,
)


def ensure_user(username, password, email='', **extra):
    user, created = User.objects.get_or_create(username=username, defaults={'email': email, **extra})
    if created:
        user.set_password(password)
        user.save()
    return user


def ensure_admin(user, last, first, patr, shift, phone):
    existing = Administrator.objects.filter(user=user).first()
    if existing:
        return existing
    free = Administrator.objects.filter(user__isnull=True).order_by('id').first()
    if free:
        free.user = user
        free.save()
        return free
    return Administrator.objects.create(
        user=user, last_name=last, first_name=first, patronymic=patr, shift_number=shift, phone=phone,
    )


class Command(BaseCommand):
    help = 'Заполняет базу CompClub демонстрационными данными, не дублируя то, что уже есть в SQL-базе'

    def handle(self, *args, **options):
        ensure_user('owner', 'owner123', 'owner@compclub.ru', is_staff=True, is_superuser=True)

        adm1 = ensure_admin(ensure_user('admin1', 'admin123', 'admin1@compclub.ru'),
                            'Соколов', 'Максим', 'Игоревич', 1, '+7 922 111-22-33')
        adm2 = ensure_admin(ensure_user('admin2', 'admin123', 'admin2@compclub.ru'),
                            'Волкова', 'Алина', 'Сергеевна', 2, '+7 922 444-55-66')

        for balance, percent in ((1000, 5), (3000, 10), (5000, 15)):
            Discount.objects.get_or_create(balance=Decimal(balance), defaults={'percent': percent})

        z_std, _ = GamingZone.objects.get_or_create(name='Стандарт', defaults={
            'hourly_rate': Decimal('150.00'), 'seats': 10, 'administrator': adm1,
            'description': 'Основной зал для комфортной игры в CS2, Dota 2 и AAA-проекты.'})
        z_vip, _ = GamingZone.objects.get_or_create(name='VIP', defaults={
            'hourly_rate': Decimal('250.00'), 'seats': 5, 'administrator': adm2,
            'description': 'Изолированные места с топовыми видеокартами и 240 Гц мониторами.'})
        z_boot, _ = GamingZone.objects.get_or_create(name='Bootcamp', defaults={
            'hourly_rate': Decimal('300.00'), 'seats': 5, 'administrator': adm1,
            'description': 'Командная комната на 5 мест для турнирных тренировок.'})
        for zone, text in ((z_std, 'Основной зал для комфортной игры в CS2, Dota 2 и AAA-проекты.'),
                           (z_vip, 'Изолированные места с топовыми видеокартами и 240 Гц мониторами.'),
                           (z_boot, 'Командная комната на 5 мест для турнирных тренировок.')):
            if not zone.description:
                zone.description = text
                zone.save()

        s_std, _ = PCSpec.objects.get_or_create(name='Конфигурация 1', defaults={
            'cpu': 'AMD Ryzen 5 5600', 'gpu': 'GeForce RTX 5070 Ti', 'ram': '32 GB DDR4',
            'monitor': '27" 240Hz IPS'})
        s_vip, _ = PCSpec.objects.get_or_create(name='Конфигурация 2', defaults={
            'cpu': 'Intel Core i9-13900K', 'gpu': 'GeForce RTX 4090', 'ram': '64 GB DDR5',
            'monitor': '32" 4K 144Hz OLED'})
        s_boot = s_vip

        F, B, O, M = (GamingPC.STATUS_FREE, GamingPC.STATUS_BOOKED,
                      GamingPC.STATUS_OCCUPIED, GamingPC.STATUS_MAINTENANCE)
        plan = [
            ('STD', z_std, s_std, [F, O, F, B, F, M]),
            ('VIP', z_vip, s_vip, [F, O, F, F]),
            ('BC', z_boot, s_boot, [F, F, F, F, M]),
        ]
        for prefix, zone, spec, statuses in plan:
            next_place = (GamingPC.objects.filter(zone=zone).aggregate(m=Max('place_number'))['m'] or 0) + 1
            for i, st in enumerate(statuses, start=1):
                code = f'{prefix}-{i:02d}'
                if GamingPC.objects.filter(code=code).exists():
                    continue
                GamingPC.objects.create(code=code, place_number=next_place, zone=zone, spec=spec, status=st)
                next_place += 1

        def ensure_client(username, password, last, first, patr, phone, balance):
            user = ensure_user(username, password, f'{username}@mail.ru')
            client, _ = Client.objects.get_or_create(phone=phone, defaults={
                'last_name': last, 'first_name': first, 'patronymic': patr, 'email': f'{username}@mail.ru'})
            account, _ = Account.objects.get_or_create(user=user, defaults={'client': client, 'balance': balance})
            return account

        acc1 = ensure_client('player1', 'player123', 'Иванов', 'Алексей', 'Дмитриевич',
                             '+7 912 000-11-22', Decimal('3850.00'))
        acc2 = ensure_client('player2', 'player123', 'Петров', 'Дмитрий', 'Андреевич',
                             '+7 912 000-33-44', Decimal('5400.00'))

        if not BookingSession.objects.exists():
            def demo(code, account, hours, status, started=False):
                pc = GamingPC.objects.filter(code=code).first()
                if not pc:
                    return
                pct = account.client.get_active_discount_percent()
                price = (pc.zone.hourly_rate * hours * (100 - pct) / 100).quantize(Decimal('0.01'))
                BookingSession.objects.create(
                    pc=pc, account=account, hours=hours, applied_discount=pct, total_price=price,
                    status=status, started_at=timezone.now() if started else None)

            demo('STD-02', acc1, 3, BookingSession.STATUS_ACTIVE, True)
            demo('STD-04', acc2, 2, BookingSession.STATUS_BOOKED)
            demo('VIP-02', acc2, 4, BookingSession.STATUS_ACTIVE, True)

        self.stdout.write(self.style.SUCCESS('База CompClub успешно заполнена тестовыми данными!'))
