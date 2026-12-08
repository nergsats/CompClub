import re
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q

MAX_DISCOUNT_PERCENT = 30

PHONE_VALIDATOR = RegexValidator(
    r'^\+7 [0-9]{3} [0-9]{3}-[0-9]{2}-[0-9]{2}$',
    'Телефон должен быть в формате +7 900 000-00-00',
)


def normalize_phone(raw):
    digits = re.sub(r'\D', '', raw or '')
    if len(digits) == 11 and digits[0] in '78':
        digits = digits[1:]
    if len(digits) != 10:
        return None
    return f'+7 {digits[0:3]} {digits[3:6]}-{digits[6:8]}-{digits[8:10]}'


def split_full_name(full_name):
    parts = [p[:1].upper() + p[1:] for p in (full_name or '').split()]
    if len(parts) < 2:
        return None
    if not all(re.fullmatch(r'[А-ЯЁ][А-Яа-яЁё-]*', p) for p in parts):
        return None
    return parts[0], parts[1], ' '.join(parts[2:]) or None


class MappedChoiceField(models.CharField):
    """В коде используются английские ключи (free, booked...), в БД хранятся русские значения."""

    def __init__(self, *args, db_map=None, **kwargs):
        self.db_map = db_map or {}
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs['db_map'] = self.db_map
        return name, path, args, kwargs

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        return self.db_map.get(value, value)

    def from_db_value(self, value, expression, connection):
        reverse = {v: k for k, v in self.db_map.items()}
        return reverse.get(value, value)


PC_STATUS_DB = {
    'free': 'Свободен',
    'booked': 'Забронирован',
    'occupied': 'Занят',
    'maintenance': 'Ремонт',
}

SESSION_STATUS_DB = {
    'booked': 'Забронировано',
    'active': 'Идёт сессия',
    'completed': 'Завершена',
    'cancelled': 'Отменена',
}


class Discount(models.Model):
    """Таблица «Скидки»: ступенчатая скидка. Применяется наибольший порог «Баланс», не превышающий баланс клиента."""
    balance = models.DecimalField(
        'Баланс (порог, ₽)', max_digits=10, decimal_places=2,
        primary_key=True, db_column='Баланс',
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    percent = models.PositiveSmallIntegerField(
        'Процент скидки (%)', db_column='Скидки',
        validators=[MinValueValidator(0), MaxValueValidator(MAX_DISCOUNT_PERCENT)],
        help_text='Максимум 30% по бизнес-правилу клуба',
    )

    class Meta:
        db_table = 'Скидки'
        ordering = ['balance']
        verbose_name = 'Скидка'
        verbose_name_plural = 'Скидки'
        constraints = [
            models.CheckConstraint(
                condition=Q(percent__gte=0) & Q(percent__lte=MAX_DISCOUNT_PERCENT),
                name='discount_percent_range_check',
            )
        ]

    @property
    def name(self):
        return f'От {self.balance:.0f} ₽'

    @property
    def description(self):
        return f'Действует при балансе от {self.balance:.0f} ₽'

    @property
    def is_active(self):
        return True

    @classmethod
    def for_balance(cls, balance):
        return cls.objects.filter(balance__lte=balance).order_by('-balance').first()

    def __str__(self):
        return f'{self.name} (-{self.percent}%)'


class Administrator(models.Model):
    """Таблица «Администратор»."""
    id = models.AutoField(primary_key=True, db_column='ID_администратора')
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='admin_profile', verbose_name='Логин (auth_user)', db_column='ID_пользователя',
    )
    last_name = models.CharField('Фамилия', max_length=50, db_column='Фамилия')
    first_name = models.CharField('Имя', max_length=50, db_column='Имя')
    patronymic = models.CharField('Отчество', max_length=50, null=True, blank=True, db_column='Отчество')
    shift_number = models.PositiveSmallIntegerField('Номер смены', default=1, db_column='Номер_смены')
    phone = models.CharField(
        'Телефон', max_length=20, unique=True, db_column='Номер_телефона', validators=[PHONE_VALIDATOR],
    )

    class Meta:
        db_table = 'Администратор'
        verbose_name = 'Администратор'
        verbose_name_plural = 'Администраторы'

    @property
    def full_name(self):
        return ' '.join(p for p in (self.last_name, self.first_name, self.patronymic) if p)

    @property
    def shift(self):
        return 'Дневная (09:00–21:00)' if self.shift_number == 1 else 'Ночная (21:00–09:00)'

    def __str__(self):
        return self.full_name


class GamingZone(models.Model):
    """Таблица «Игровая_зона»."""
    id = models.AutoField(primary_key=True, db_column='ID_зоны')
    name = models.CharField('Название зоны', max_length=50, unique=True, db_column='Название_зоны')
    hourly_rate = models.DecimalField(
        'Тариф (₽/час)', max_digits=8, decimal_places=2, db_column='Стоимость_часа',
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    seats = models.PositiveSmallIntegerField('Количество мест', default=5, db_column='Количество_мест')
    description = models.TextField('Описание зоны', blank=True, default='', db_column='Описание')
    administrator = models.ForeignKey(
        Administrator, on_delete=models.PROTECT, related_name='zones',
        verbose_name='Закреплённый администратор', db_column='ID_администратора',
    )

    class Meta:
        db_table = 'Игровая_зона'
        verbose_name = 'Игровая зона'
        verbose_name_plural = 'Игровые зоны'

    def __str__(self):
        return f'{self.name} ({self.hourly_rate} ₽/ч)'


class PCSpec(models.Model):
    """Таблица «Характеристики»."""
    id = models.AutoField(primary_key=True, db_column='ID_характеристики')
    name = models.CharField('Конфигурация', max_length=100, unique=True, db_column='Название')
    cpu = models.CharField('Процессор', max_length=100, db_column='Процессор')
    gpu = models.CharField('Видеокарта', max_length=100, db_column='Видеокарта')
    ram = models.CharField('Оперативная память', max_length=100, db_column='Память')
    monitor = models.CharField('Монитор', max_length=100, db_column='Монитор')
    peripherals = models.CharField('Периферия', max_length=150, blank=True, default='', db_column='Периферия')

    class Meta:
        db_table = 'Характеристики'
        verbose_name = 'Характеристики ПК'
        verbose_name_plural = 'Характеристики ПК'

    def __str__(self):
        return f'{self.name} ({self.gpu})'


class GamingPC(models.Model):
    """Таблица «Игровой_ПК»."""
    STATUS_FREE = 'free'
    STATUS_BOOKED = 'booked'
    STATUS_OCCUPIED = 'occupied'
    STATUS_MAINTENANCE = 'maintenance'

    STATUS_CHOICES = [
        (STATUS_FREE, 'Свободен'),
        (STATUS_BOOKED, 'Забронирован'),
        (STATUS_OCCUPIED, 'Занят'),
        (STATUS_MAINTENANCE, 'На ремонте'),
    ]

    id = models.AutoField(primary_key=True, db_column='ID_ПК')
    code = models.CharField('Код ПК', max_length=20, unique=True, db_column='Код_ПК')
    place_number = models.PositiveIntegerField('Номер места', db_column='Номер_места')
    zone = models.ForeignKey(
        GamingZone, on_delete=models.PROTECT, related_name='pcs',
        verbose_name='Игровая зона', db_column='ID_зоны',
    )
    spec = models.ForeignKey(
        PCSpec, on_delete=models.PROTECT, related_name='pcs',
        verbose_name='Характеристики', db_column='ID_характеристики',
    )
    status = MappedChoiceField(
        'Статус', max_length=30, choices=STATUS_CHOICES, default=STATUS_FREE,
        db_column='Статус', db_map=PC_STATUS_DB,
    )

    class Meta:
        db_table = 'Игровой_ПК'
        verbose_name = 'Игровой ПК'
        verbose_name_plural = 'Игровые ПК'
        ordering = ['zone__id', 'code']
        constraints = [
            models.UniqueConstraint(fields=['zone', 'place_number'], name='unique_place_in_zone'),
        ]

    def __str__(self):
        return f'{self.code} [{self.zone.name}] — {self.get_status_display()}'


class Client(models.Model):
    """Таблица «Клиент»."""
    id = models.AutoField(primary_key=True, db_column='ID_клиента')
    last_name = models.CharField('Фамилия', max_length=50, db_column='Фамилия')
    first_name = models.CharField('Имя', max_length=50, db_column='Имя')
    patronymic = models.CharField('Отчество', max_length=50, null=True, blank=True, db_column='Отчество')
    phone = models.CharField(
        'Телефон', max_length=20, unique=True, db_column='Номер_телефона', validators=[PHONE_VALIDATOR],
    )
    email = models.EmailField('Email', blank=True, default='', db_column='Email')
    pc = models.ForeignKey(
        GamingPC, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='current_clients', verbose_name='Текущий ПК', db_column='ID_ПК',
    )

    class Meta:
        db_table = 'Клиент'
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'

    @property
    def full_name(self):
        return ' '.join(p for p in (self.last_name, self.first_name, self.patronymic) if p)

    @property
    def discount(self):
        try:
            account = self.account
        except ObjectDoesNotExist:
            return None
        return Discount.for_balance(account.balance)

    def get_active_discount_percent(self):
        d = self.discount
        return min(d.percent, MAX_DISCOUNT_PERCENT) if d else 0

    def __str__(self):
        return self.full_name


class Account(models.Model):
    """Таблица «Учётная_запись»."""
    id = models.AutoField(primary_key=True, db_column='ID_аккаунта')
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='client_account', verbose_name='Логин (auth_user)', db_column='ID_пользователя',
    )
    client = models.OneToOneField(
        Client, on_delete=models.CASCADE, related_name='account',
        verbose_name='Клиент', db_column='ID_клиента',
    )
    login = models.CharField('Логин', max_length=100, unique=True, db_column='Логин')
    password_hash = models.CharField('Пароль (хеш)', max_length=255, db_column='Пароль')
    balance = models.DecimalField(
        'Баланс (₽)', max_digits=10, decimal_places=2, default=Decimal('0.00'),
        db_column='Баланс', validators=[MinValueValidator(Decimal('0.00'))],
    )
    created_at = models.DateTimeField('Дата регистрации', auto_now_add=True, db_column='Дата_регистрации')

    class Meta:
        db_table = 'Учётная_запись'
        verbose_name = 'Учётная запись'
        verbose_name_plural = 'Учётные записи'
        constraints = [
            models.CheckConstraint(condition=Q(balance__gte=0), name='account_balance_non_negative'),
        ]

    def save(self, *args, **kwargs):
        if kwargs.get('update_fields') is None and self.user_id:
            self.login = self.user.username
            self.password_hash = self.user.password
        super().save(*args, **kwargs)

    def clean(self):
        if self.balance < 0:
            raise ValidationError('Баланс не может уходить в минус.')

    def __str__(self):
        return f'{self.login} ({self.client.full_name}) — {self.balance} ₽'


class BookingSession(models.Model):
    """Таблица «Сеанс»: бронирования и игровые сессии (1 ПК = 1 активный клиент)."""
    STATUS_BOOKED = 'booked'
    STATUS_ACTIVE = 'active'
    STATUS_COMPLETED = 'completed'
    STATUS_CANCELLED = 'cancelled'

    STATUS_CHOICES = [
        (STATUS_BOOKED, 'Забронировано'),
        (STATUS_ACTIVE, 'Идёт сессия'),
        (STATUS_COMPLETED, 'Завершена'),
        (STATUS_CANCELLED, 'Отменена'),
    ]

    id = models.AutoField(primary_key=True, db_column='ID_сеанса')
    pc = models.ForeignKey(
        GamingPC, on_delete=models.PROTECT, related_name='sessions',
        verbose_name='Игровой ПК', db_column='ID_ПК',
    )
    account = models.ForeignKey(
        Account, on_delete=models.CASCADE, related_name='sessions',
        verbose_name='Учётная запись', db_column='ID_аккаунта',
    )
    hours = models.PositiveSmallIntegerField(
        'Часов', db_column='Часы', validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    applied_discount = models.PositiveSmallIntegerField('Применённая скидка (%)', default=0, db_column='Скидка')
    total_price = models.DecimalField(
        'Итоговая сумма (₽)', max_digits=10, decimal_places=2, db_column='Итоговая_сумма',
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    status = MappedChoiceField(
        'Статус', max_length=30, choices=STATUS_CHOICES, default=STATUS_BOOKED,
        db_column='Статус', db_map=SESSION_STATUS_DB,
    )
    created_at = models.DateTimeField('Создано', auto_now_add=True, db_column='Создано')
    started_at = models.DateTimeField('Начало сессии', null=True, blank=True, db_column='Начало')
    ended_at = models.DateTimeField('Окончание сессии', null=True, blank=True, db_column='Окончание')

    class Meta:
        db_table = 'Сеанс'
        verbose_name = 'Бронирование / Сессия'
        verbose_name_plural = 'Бронирования и сессии'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['pc'],
                condition=Q(status__in=['booked', 'active']),
                name='unique_active_booking_per_pc',
            )
        ]

    def __str__(self):
        return f'{self.pc.code} — {self.account.client.full_name} ({self.hours} ч, {self.get_status_display()})'