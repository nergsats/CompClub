# Generated for CompClub (Django 5.1+)
from decimal import Decimal
from django.conf import settings
import django.core.validators
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Administrator',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('full_name', models.CharField(max_length=150, verbose_name='ФИО администратора')),
                ('phone', models.CharField(max_length=25, verbose_name='Телефон')),
                ('shift', models.CharField(default='Дневная (09:00–21:00)', max_length=50, verbose_name='Смена')),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='admin_profile', to=settings.AUTH_USER_MODEL, verbose_name='Логин (auth_user)')),
            ],
            options={
                'verbose_name': 'Администратор',
                'verbose_name_plural': 'Администраторы',
            },
        ),
        migrations.CreateModel(
            name='Discount',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True, verbose_name='Название скидки')),
                ('percent', models.PositiveSmallIntegerField(help_text='Максимум 30% по бизнес-правилу клуба', validators=[django.core.validators.MinValueValidator(0), django.core.validators.MaxValueValidator(30)], verbose_name='Процент скидки (%)')),
                ('description', models.TextField(blank=True, verbose_name='Условия предоставления')),
                ('is_active', models.BooleanField(default=True, verbose_name='Активна')),
            ],
            options={
                'verbose_name': 'Скидка',
                'verbose_name_plural': 'Скидки',
            },
        ),
        migrations.CreateModel(
            name='PCSpec',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True, verbose_name='Конфигурация')),
                ('cpu', models.CharField(max_length=100, verbose_name='Процессор')),
                ('gpu', models.CharField(max_length=100, verbose_name='Видеокарта')),
                ('ram', models.CharField(max_length=50, verbose_name='Оперативная память')),
                ('monitor', models.CharField(max_length=100, verbose_name='Монитор')),
                ('peripherals', models.CharField(max_length=150, verbose_name='Периферия')),
            ],
            options={
                'verbose_name': 'Характеристики ПК',
                'verbose_name_plural': 'Характеристики ПК',
            },
        ),
        migrations.CreateModel(
            name='Client',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('full_name', models.CharField(max_length=150, verbose_name='ФИО клиента')),
                ('phone', models.CharField(max_length=25, unique=True, verbose_name='Телефон')),
                ('email', models.EmailField(blank=True, max_length=254, verbose_name='Email')),
                ('discount', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='clients', to='club.discount', verbose_name='Активная скидка')),
            ],
            options={
                'verbose_name': 'Клиент',
                'verbose_name_plural': 'Клиенты',
            },
        ),
        migrations.CreateModel(
            name='Account',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('balance', models.DecimalField(decimal_places=2, default=Decimal('0.00'), max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal('0.00'))], verbose_name='Баланс (₽)')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Дата регистрации')),
                ('client', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='account', to='club.client', verbose_name='Клиент')),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='client_account', to=settings.AUTH_USER_MODEL, verbose_name='Логин (auth_user)')),
            ],
            options={
                'verbose_name': 'Учётная запись',
                'verbose_name_plural': 'Учётные записи',
            },
        ),
        migrations.CreateModel(
            name='GamingZone',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=80, unique=True, verbose_name='Название зоны')),
                ('hourly_rate', models.DecimalField(decimal_places=2, max_digits=8, validators=[django.core.validators.MinValueValidator(Decimal('0.00'))], verbose_name='Тариф (₽/час)')),
                ('description', models.TextField(blank=True, verbose_name='Описание зоны')),
                ('administrator', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='zones', to='club.administrator', verbose_name='Закреплённый администратор')),
            ],
            options={
                'verbose_name': 'Игровая зона',
                'verbose_name_plural': 'Игровые зоны',
            },
        ),
        migrations.CreateModel(
            name='GamingPC',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('code', models.CharField(max_length=20, unique=True, verbose_name='Номер ПК')),
                ('status', models.CharField(choices=[('free', 'Свободен'), ('booked', 'Забронирован'), ('occupied', 'Занят'), ('maintenance', 'На ремонте')], default='free', max_length=20, verbose_name='Статус')),
                ('spec', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='pcs', to='club.pcspec', verbose_name='Характеристики')),
                ('zone', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='pcs', to='club.gamingzone', verbose_name='Игровая зона')),
            ],
            options={
                'verbose_name': 'Игровой ПК',
                'verbose_name_plural': 'Игровые ПК',
                'ordering': ['zone__id', 'code'],
            },
        ),
        migrations.CreateModel(
            name='BookingSession',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('hours', models.PositiveSmallIntegerField(validators=[django.core.validators.MinValueValidator(1), django.core.validators.MaxValueValidator(12)], verbose_name='Часов')),
                ('applied_discount', models.PositiveSmallIntegerField(default=0, verbose_name='Применённая скидка (%)')),
                ('total_price', models.DecimalField(decimal_places=2, max_digits=10, validators=[django.core.validators.MinValueValidator(Decimal('0.00'))], verbose_name='Итоговая сумма (₽)')),
                ('status', models.CharField(choices=[('booked', 'Забронировано'), ('active', 'Идёт сессия'), ('completed', 'Завершена'), ('cancelled', 'Отменена')], default='booked', max_length=20, verbose_name='Статус')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Создано')),
                ('started_at', models.DateTimeField(blank=True, null=True, verbose_name='Начало сессии')),
                ('ended_at', models.DateTimeField(blank=True, null=True, verbose_name='Окончание сессии')),
                ('account', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='sessions', to='club.account', verbose_name='Учётная запись')),
                ('pc', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='sessions', to='club.gamingpc', verbose_name='Игровой ПК')),
            ],
            options={
                'verbose_name': 'Бронирование / Сессия',
                'verbose_name_plural': 'Бронирования и сессии',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddConstraint(
            model_name='discount',
            constraint=models.CheckConstraint(condition=models.Q(('percent__gte', 0), ('percent__lte', 30)), name='discount_percent_range_check'),
        ),
        migrations.AddConstraint(
            model_name='account',
            constraint=models.CheckConstraint(condition=models.Q(('balance__gte', 0)), name='account_balance_non_negative'),
        ),
        migrations.AddConstraint(
            model_name='bookingsession',
            constraint=models.UniqueConstraint(condition=models.Q(('status__in', ['booked', 'active'])), fields=('pc',), name='unique_active_booking_per_pc'),
        ),
    ]
