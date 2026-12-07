from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q

MAX_DISCOUNT_PERCENT = 30


class Discount(models.Model):
    """Таблица club_discount: Скидки (3НФ). Бизнес-правило: лимит скидки до 30%."""
    name = models.CharField('Название скидки', max_length=100, unique=True)
    percent = models.PositiveSmallIntegerField(
        'Процент скидки (%)',
        validators=[MinValueValidator(0), MaxValueValidator(MAX_DISCOUNT_PERCENT)],
        help_text='Максимум 30% по бизнес-правилу клуба',
    )
    description = models.TextField('Условия предоставления', blank=True)
    is_active = models.BooleanField('Активна', default=True)

    class Meta:
        verbose_name = 'Скидка'
        verbose_name_plural = 'Скидки'
        constraints = [
            models.CheckConstraint(
                condition=Q(percent__gte=0) & Q(percent__lte=MAX_DISCOUNT_PERCENT),
                name='discount_percent_range_check',
            )
        ]

    def __str__(self):
        return f'{self.name} (-{self.percent}%)'


class Administrator(models.Model):
    """Таблица club_administrator: Администратор, закрепляемый за игровыми зонами."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='admin_profile',
        verbose_name='Логин (auth_user)',
    )
    full_name = models.CharField('ФИО администратора', max_length=150)
    phone = models.CharField('Телефон', max_length=25)
    shift = models.CharField('Смена', max_length=50, default='Дневная (09:00–21:00)')

    class Meta:
        verbose_name = 'Администратор'
        verbose_name_plural = 'Администраторы'

    def __str__(self):
        return self.full_name


class GamingZone(models.Model):
    """Таблица club_gamingzone: Игровая зона. PROTECT запрещает удалить админа, пока за ним есть зона."""
    name = models.CharField('Название зоны', max_length=80, unique=True)
    hourly_rate = models.DecimalField(
        'Тариф (₽/час)',
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    description = models.TextField('Описание зоны', blank=True)
    administrator = models.ForeignKey(
        Administrator,
        on_delete=models.PROTECT,
        related_name='zones',
        verbose_name='Закреплённый администратор',
    )

    class Meta:
        verbose_name = 'Игровая зона'
        verbose_name_plural = 'Игровые зоны'

    def __str__(self):
        return f'{self.name} ({self.hourly_rate} ₽/ч)'


class PCSpec(models.Model):
    """Таблица club_pcspec: Характеристики ПК (вынесены в отдельную таблицу по 3НФ)."""
    name = models.CharField('Конфигурация', max_length=100, unique=True)
    cpu = models.CharField('Процессор', max_length=100)
    gpu = models.CharField('Видеокарта', max_length=100)
    ram = models.CharField('Оперативная память', max_length=50)
    monitor = models.CharField('Монитор', max_length=100)
    peripherals = models.CharField('Периферия', max_length=150)

    class Meta:
        verbose_name = 'Характеристики ПК'
        verbose_name_plural = 'Характеристики ПК'

    def __str__(self):
        return f'{self.name} ({self.gpu})'


class GamingPC(models.Model):
    """Таблица club_gamingpc: Игровой ПК. Обязательно привязан к зоне и характеристикам (PROTECT)."""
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

    code = models.CharField('Номер ПК', max_length=20, unique=True)
    zone = models.ForeignKey(
        GamingZone,
        on_delete=models.PROTECT,
        related_name='pcs',
        verbose_name='Игровая зона',
    )
    spec = models.ForeignKey(
        PCSpec,
        on_delete=models.PROTECT,
        related_name='pcs',
        verbose_name='Характеристики',
    )
    status = models.CharField(
        'Статус',
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_FREE,
    )

    class Meta:
        verbose_name = 'Игровой ПК'
        verbose_name_plural = 'Игровые ПК'
        ordering = ['zone__id', 'code']

    def __str__(self):
        return f'{self.code} [{self.zone.name}] — {self.get_status_display()}'


class Client(models.Model):
    """Таблица club_client: Персональные данные клиента. При удалении скидки срабатывает SET_NULL."""
    full_name = models.CharField('ФИО клиента', max_length=150)
    phone = models.CharField('Телефон', max_length=25, unique=True)
    email = models.EmailField('Email', blank=True)
    discount = models.ForeignKey(
        Discount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='clients',
        verbose_name='Активная скидка',
    )

    class Meta:
        verbose_name = 'Клиент'
        verbose_name_plural = 'Клиенты'

    def get_active_discount_percent(self):
        if self.discount and self.discount.is_active:
            return min(self.discount.percent, MAX_DISCOUNT_PERCENT)
        return 0

    def __str__(self):
        return self.full_name


class Account(models.Model):
    """Таблица club_account: Учётная запись клиента (1 клиент = 1 аккаунт, баланс >= 0)."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='client_account',
        verbose_name='Логин (auth_user)',
    )
    client = models.OneToOneField(
        Client,
        on_delete=models.CASCADE,
        related_name='account',
        verbose_name='Клиент',
    )
    balance = models.DecimalField(
        'Баланс (₽)',
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    created_at = models.DateTimeField('Дата регистрации', auto_now_add=True)

    class Meta:
        verbose_name = 'Учётная запись'
        verbose_name_plural = 'Учётные записи'
        constraints = [
            models.CheckConstraint(
                condition=Q(balance__gte=0),
                name='account_balance_non_negative',
            )
        ]

    def clean(self):
        if self.balance < 0:
            raise ValidationError('Баланс не может уходить в минус.')

    def __str__(self):
        return f'{self.user.username} ({self.client.full_name}) — {self.balance} ₽'


class BookingSession(models.Model):
    """Таблица club_bookingsession: Бронирования и игровые сессии (правило: 1 ПК = 1 активный клиент)."""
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

    pc = models.ForeignKey(
        GamingPC,
        on_delete=models.PROTECT,
        related_name='sessions',
        verbose_name='Игровой ПК',
    )
    account = models.ForeignKey(
        Account,
        on_delete=models.CASCADE,
        related_name='sessions',
        verbose_name='Учётная запись',
    )
    hours = models.PositiveSmallIntegerField(
        'Часов',
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    applied_discount = models.PositiveSmallIntegerField('Применённая скидка (%)', default=0)
    total_price = models.DecimalField(
        'Итоговая сумма (₽)',
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    status = models.CharField('Статус', max_length=20, choices=STATUS_CHOICES, default=STATUS_BOOKED)
    created_at = models.DateTimeField('Создано', auto_now_add=True)
    started_at = models.DateTimeField('Начало сессии', null=True, blank=True)
    ended_at = models.DateTimeField('Окончание сессии', null=True, blank=True)

    class Meta:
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
