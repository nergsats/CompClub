from decimal import Decimal
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from club.models import (
    Account,
    Administrator,
    BookingSession,
    Client,
    Discount,
    GamingPC,
    GamingZone,
    PCSpec,
)


class Command(BaseCommand):
    help = 'Заполняет базу данных CompClub демонстрационными данными (роли, зоны, ПК, скидки)'

    def handle(self, *args, **options):
        owner, created = User.objects.get_or_create(
            username='owner',
            defaults={'email': 'owner@compclub.ru', 'is_staff': True, 'is_superuser': True},
        )
        if created:
            owner.set_password('owner123')
            owner.save()

        adm1_user, c1 = User.objects.get_or_create(username='admin1', defaults={'email': 'admin1@compclub.ru'})
        if c1:
            adm1_user.set_password('admin123')
            adm1_user.save()
        adm1, _ = Administrator.objects.get_or_create(
            user=adm1_user,
            defaults={'full_name': 'Соколов Максим Игоревич', 'phone': '+7 (922) 111-22-33', 'shift': 'Дневная (09:00–21:00)'},
        )

        adm2_user, c2 = User.objects.get_or_create(username='admin2', defaults={'email': 'admin2@compclub.ru'})
        if c2:
            adm2_user.set_password('admin123')
            adm2_user.save()
        adm2, _ = Administrator.objects.get_or_create(
            user=adm2_user,
            defaults={'full_name': 'Волкова Алина Сергеевна', 'phone': '+7 (922) 444-55-66', 'shift': 'Ночная (21:00–09:00)'},
        )

        d_new, _ = Discount.objects.get_or_create(
            name='Новичок', defaults={'percent': 5, 'description': 'Стартовая скидка после регистрации'}
        )
        d_student, _ = Discount.objects.get_or_create(
            name='Студенческая', defaults={'percent': 15, 'description': 'По студенческому билету'}
        )
        d_vip, _ = Discount.objects.get_or_create(
            name='Постоянный игрок', defaults={'percent': 25, 'description': 'Более 50 часов в клубе (лимит клуба 30%)'}
        )

        z_std, _ = GamingZone.objects.get_or_create(
            name='Standard',
            defaults={
                'hourly_rate': Decimal('150.00'),
                'description': 'Основной зал для комфортной игры в CS2, Dota 2, Deadlock и AAA-проекты.',
                'administrator': adm1,
            },
        )
        z_vip, _ = GamingZone.objects.get_or_create(
            name='VIP',
            defaults={
                'hourly_rate': Decimal('250.00'),
                'description': 'Изолированные места с топовыми видеокартами и 240 Гц мониторами.',
                'administrator': adm2,
            },
        )
        z_boot, _ = GamingZone.objects.get_or_create(
            name='Bootcamp',
            defaults={
                'hourly_rate': Decimal('300.00'),
                'description': 'Командная комната на 5 мест для турнирных тренировок и скримов.',
                'administrator': adm1,
            },
        )

        s_std, _ = PCSpec.objects.get_or_create(
            name='Standard Pro',
            defaults={
                'cpu': 'AMD Ryzen 5 5600',
                'gpu': 'NVIDIA RTX 4060 Ti 8GB',
                'ram': '32 GB DDR4 3600MHz',
                'monitor': '24" IPS 165Hz Full HD',
                'peripherals': 'Logitech G Pro X + HyperX Alloy',
            },
        )
        s_vip, _ = PCSpec.objects.get_or_create(
            name='VIP Ultra',
            defaults={
                'cpu': 'AMD Ryzen 7 7800X3D',
                'gpu': 'NVIDIA RTX 5070 Ti 16GB',
                'ram': '32 GB DDR5 6000MHz',
                'monitor': '27" OLED 240Hz 2K',
                'peripherals': 'Logitech G Pro Superlight 2 + Wooting 60HE',
            },
        )
        s_boot, _ = PCSpec.objects.get_or_create(
            name='Cybersport Arena',
            defaults={
                'cpu': 'Intel Core i7-14700K',
                'gpu': 'NVIDIA RTX 4080 Super 16GB',
                'ram': '64 GB DDR5 6000MHz',
                'monitor': '24.5" ZOWIE 360Hz',
                'peripherals': 'ZOWIE EC2-CW + HyperX Cloud Alpha',
            },
        )

        pcs_plan = [
            ('STD-01', z_std, s_std, GamingPC.STATUS_FREE),
            ('STD-02', z_std, s_std, GamingPC.STATUS_OCCUPIED),
            ('STD-03', z_std, s_std, GamingPC.STATUS_FREE),
            ('STD-04', z_std, s_std, GamingPC.STATUS_BOOKED),
            ('STD-05', z_std, s_std, GamingPC.STATUS_FREE),
            ('STD-06', z_std, s_std, GamingPC.STATUS_MAINTENANCE),
            ('VIP-01', z_vip, s_vip, GamingPC.STATUS_FREE),
            ('VIP-02', z_vip, s_vip, GamingPC.STATUS_OCCUPIED),
            ('VIP-03', z_vip, s_vip, GamingPC.STATUS_FREE),
            ('VIP-04', z_vip, s_vip, GamingPC.STATUS_FREE),
            ('BC-01', z_boot, s_boot, GamingPC.STATUS_FREE),
            ('BC-02', z_boot, s_boot, GamingPC.STATUS_FREE),
            ('BC-03', z_boot, s_boot, GamingPC.STATUS_FREE),
            ('BC-04', z_boot, s_boot, GamingPC.STATUS_FREE),
            ('BC-05', z_boot, s_boot, GamingPC.STATUS_MAINTENANCE),
        ]
        created_pcs = {}
        for code, zone, spec, st in pcs_plan:
            pc, _ = GamingPC.objects.get_or_create(
                code=code, defaults={'zone': zone, 'spec': spec, 'status': st}
            )
            created_pcs[code] = pc

        cl1_user, cu1 = User.objects.get_or_create(username='player1', defaults={'email': 'player1@mail.ru'})
        if cu1:
            cl1_user.set_password('player123')
            cl1_user.save()
        cl1, _ = Client.objects.get_or_create(
            phone='+7 (912) 000-11-22',
            defaults={'full_name': 'Иванов Алексей Дмитриевич', 'email': 'player1@mail.ru', 'discount': d_student},
        )
        acc1, _ = Account.objects.get_or_create(
            user=cl1_user, defaults={'client': cl1, 'balance': Decimal('1850.00')}
        )

        cl2_user, cu2 = User.objects.get_or_create(username='player2', defaults={'email': 'player2@mail.ru'})
        if cu2:
            cl2_user.set_password('player123')
            cl2_user.save()
        cl2, _ = Client.objects.get_or_create(
            phone='+7 (912) 000-33-44',
            defaults={'full_name': 'Петров Дмитрий Андреевич', 'email': 'player2@mail.ru', 'discount': d_vip},
        )
        acc2, _ = Account.objects.get_or_create(
            user=cl2_user, defaults={'client': cl2, 'balance': Decimal('2400.00')}
        )

        if not BookingSession.objects.exists():
            BookingSession.objects.create(
                pc=created_pcs['STD-02'],
                account=acc1,
                hours=3,
                applied_discount=15,
                total_price=Decimal('382.50'),
                status=BookingSession.STATUS_ACTIVE,
                started_at=timezone.now(),
            )
            BookingSession.objects.create(
                pc=created_pcs['STD-04'],
                account=acc2,
                hours=2,
                applied_discount=25,
                total_price=Decimal('225.00'),
                status=BookingSession.STATUS_BOOKED,
            )
            BookingSession.objects.create(
                pc=created_pcs['VIP-02'],
                account=acc2,
                hours=4,
                applied_discount=25,
                total_price=Decimal('750.00'),
                status=BookingSession.STATUS_ACTIVE,
                started_at=timezone.now(),
            )

        self.stdout.write(self.style.SUCCESS('База CompClub успешно заполнена тестовыми данными!'))
