import json
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import (
    Account,
    Administrator,
    BookingSession,
    Client,
    Discount,
    GamingPC,
    GamingZone,
    MAX_DISCOUNT_PERCENT,
    normalize_phone,
    split_full_name,
)


def _get_role(user):
    if not user.is_authenticated:
        return 'guest'
    if user.is_superuser:
        return 'owner'
    if hasattr(user, 'admin_profile'):
        return 'admin'
    if hasattr(user, 'client_account'):
        return 'client'
    return 'guest'


def index(request):
    """Главная страница: интерактивная карта клуба, зоны, ПК и скидки."""
    zones = GamingZone.objects.select_related('administrator').prefetch_related('pcs__spec').all()
    discounts = Discount.objects.all()
    return render(request, 'club/index.html', {
        'zones': zones,
        'discounts': discounts,
    })


def login_view(request):
    """Авторизация пользователя по таблице auth_user с созданием сессии в django_session."""
    if request.user.is_authenticated:
        return redirect('club:index')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            role = _get_role(user)
            if role == 'admin':
                return redirect('club:admin_panel')
            if role == 'owner':
                return redirect('club:owner_panel')
            return redirect('club:index')
        messages.error(request, 'Неверный логин или пароль.')

    return render(request, 'club/login.html')


def register_view(request):
    """
    Регистрация клиента в одной атомарной транзакции.
    Создаёт 3 связанные записи в БД:
      1) auth_user (логин + хеш пароля PBKDF2-SHA256)
      2) Клиент (ФИО, телефон, email)
      3) Учётная_запись (связь 1-к-1 с клиентом и пользователем, баланс 500 ₽)
    Скидка определяется автоматически по балансу (таблица Скидки).
    """
    if request.user.is_authenticated:
        return redirect('club:index')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        full_name = request.POST.get('full_name', '').strip()
        phone_raw = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip()
        phone = normalize_phone(phone_raw)
        name_parts = split_full_name(full_name)

        if not all([username, password, full_name, phone_raw]):
            messages.error(request, 'Заполните все обязательные поля.')
        elif name_parts is None:
            messages.error(request, 'Введите ФИО кириллицей: фамилия и имя обязательны, например «Иванов Иван Иванович».')
        elif phone is None:
            messages.error(request, 'Телефон должен содержать 10 цифр, например +7 900 000-00-00.')
        elif len(password) < 4:
            messages.error(request, 'Пароль должен содержать минимум 4 символа.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Такой логин уже занят.')
        elif Client.objects.filter(phone=phone).exists():
            messages.error(request, 'Клиент с таким телефоном уже зарегистрирован (правило: 1 учётная запись на клиента).')
        else:
            try:
                with transaction.atomic():
                    user = User.objects.create_user(username=username, password=password, email=email)
                    last_name, first_name, patronymic = name_parts
                    client = Client.objects.create(
                        last_name=last_name,
                        first_name=first_name,
                        patronymic=patronymic,
                        phone=phone,
                        email=email,
                    )
                    Account.objects.create(user=user, client=client, balance=Decimal('500.00'))
            except IntegrityError:
                messages.error(request, 'Ошибка целостности: такой логин или телефон уже существует.')
                return render(request, 'club/register.html')

            login(request, user)
            messages.success(request, 'Регистрация успешна! Аккаунт сохранён в БД, начислен бонус 500 ₽.')
            return redirect('club:cabinet')

    return render(request, 'club/register.html')


def logout_view(request):
    logout(request)
    return redirect('club:index')


@login_required
def cabinet_view(request):
    """Личный кабинет клиента: баланс, скидка, брони и история сессий."""
    if not hasattr(request.user, 'client_account'):
        messages.info(request, 'Личный кабинет предназначен для клиентов клуба.')
        return redirect('club:index')

    account = request.user.client_account
    sessions = BookingSession.objects.select_related('pc', 'pc__zone', 'pc__spec').filter(account=account)
    return render(request, 'club/cabinet.html', {
        'account': account,
        'client': account.client,
        'discount_percent': account.client.get_active_discount_percent(),
        'sessions': sessions,
    })


@login_required
def admin_panel_view(request):
    """Панель администратора: своя закреплённая зона, загрузка зала, управление сессиями."""
    role = _get_role(request.user)
    if role not in ('admin', 'owner'):
        messages.error(request, 'Доступ запрещён: требуется роль администратора.')
        return redirect('club:index')

    if role == 'owner':
        zones = GamingZone.objects.select_related('administrator').prefetch_related('pcs__spec').all()
    else:
        zones = GamingZone.objects.select_related('administrator').prefetch_related('pcs__spec').filter(
            administrator=request.user.admin_profile
        )

    zone_ids = list(zones.values_list('id', flat=True))
    active_sessions = BookingSession.objects.select_related(
        'pc', 'pc__zone', 'account', 'account__client'
    ).filter(
        pc__zone_id__in=zone_ids,
        status__in=[BookingSession.STATUS_BOOKED, BookingSession.STATUS_ACTIVE],
    )

    total_pcs = GamingPC.objects.filter(zone_id__in=zone_ids).count()
    busy_pcs = GamingPC.objects.filter(
        zone_id__in=zone_ids,
        status__in=[GamingPC.STATUS_BOOKED, GamingPC.STATUS_OCCUPIED],
    ).count()
    maintenance_pcs = GamingPC.objects.filter(
        zone_id__in=zone_ids,
        status=GamingPC.STATUS_MAINTENANCE,
    ).count()
    occupancy_pct = round((busy_pcs / total_pcs) * 100) if total_pcs else 0

    return render(request, 'club/admin_panel.html', {
        'zones': zones,
        'active_sessions': active_sessions,
        'total_pcs': total_pcs,
        'busy_pcs': busy_pcs,
        'maintenance_pcs': maintenance_pcs,
        'occupancy_pct': occupancy_pct,
    })


@login_required
def owner_panel_view(request):
    """Панель владельца: аналитика, тарифы зон, скидки, закрепление админов."""
    if _get_role(request.user) != 'owner':
        messages.error(request, 'Доступ запрещён: раздел только для владельца клуба.')
        return redirect('club:index')

    zones = GamingZone.objects.select_related('administrator').prefetch_related('pcs').all()
    admins = Administrator.objects.all()
    discounts = Discount.objects.all().order_by('percent')
    clients_count = Client.objects.count()

    total_revenue = BookingSession.objects.exclude(
        status=BookingSession.STATUS_CANCELLED
    ).aggregate(total=Sum('total_price'))['total'] or Decimal('0.00')

    total_pcs = GamingPC.objects.count()
    busy_pcs = GamingPC.objects.filter(status__in=[GamingPC.STATUS_BOOKED, GamingPC.STATUS_OCCUPIED]).count()
    maintenance_pcs = GamingPC.objects.filter(status=GamingPC.STATUS_MAINTENANCE).count()
    occupancy_pct = round((busy_pcs / total_pcs) * 100) if total_pcs else 0

    return render(request, 'club/owner_panel.html', {
        'zones': zones,
        'admins': admins,
        'discounts': discounts,
        'clients_count': clients_count,
        'total_revenue': total_revenue,
        'total_pcs': total_pcs,
        'busy_pcs': busy_pcs,
        'maintenance_pcs': maintenance_pcs,
        'occupancy_pct': occupancy_pct,
        'max_discount': MAX_DISCOUNT_PERCENT,
    })


# ==================== JSON API (Real-Time + Postman) ====================

@require_GET
def api_pcs_status(request):
    """API реального времени: возвращает актуальный статус всех зон и ПК из БД."""
    zones_data = []
    total_pcs = 0
    busy_pcs = 0

    active_map = {}
    for s in BookingSession.objects.select_related('account__client').filter(
        status__in=[BookingSession.STATUS_BOOKED, BookingSession.STATUS_ACTIVE]
    ):
        active_map[s.pc_id] = {
            'session_id': s.id,
            'client_name': s.account.client.full_name,
            'hours': s.hours,
            'status': s.status,
            'total_price': float(s.total_price),
        }

    for zone in GamingZone.objects.select_related('administrator').prefetch_related('pcs__spec').all():
        pcs_list = []
        zone_busy = 0
        pcs = list(zone.pcs.all())
        for pc in pcs:
            total_pcs += 1
            if pc.status in (GamingPC.STATUS_BOOKED, GamingPC.STATUS_OCCUPIED):
                busy_pcs += 1
                zone_busy += 1
            pcs_list.append({
                'id': pc.id,
                'code': pc.code,
                'status': pc.status,
                'status_label': pc.get_status_display(),
                'zone_id': zone.id,
                'zone_name': zone.name,
                'hourly_rate': float(zone.hourly_rate),
                'spec': {
                    'name': pc.spec.name,
                    'cpu': pc.spec.cpu,
                    'gpu': pc.spec.gpu,
                    'ram': pc.spec.ram,
                    'monitor': pc.spec.monitor,
                    'peripherals': pc.spec.peripherals,
                },
                'active_session': active_map.get(pc.id),
            })

        zones_data.append({
            'id': zone.id,
            'name': zone.name,
            'hourly_rate': float(zone.hourly_rate),
            'description': zone.description,
            'administrator': zone.administrator.full_name,
            'total_pcs': len(pcs),
            'busy_pcs': zone_busy,
            'occupancy_pct': round((zone_busy / len(pcs)) * 100) if pcs else 0,
            'pcs': pcs_list,
        })

    user_info = {'role': _get_role(request.user), 'balance': None, 'discount': 0}
    if hasattr(request.user, 'client_account'):
        acc = request.user.client_account
        user_info['balance'] = float(acc.balance)
        user_info['discount'] = acc.client.get_active_discount_percent()

    return JsonResponse({
        'timestamp': timezone.now().isoformat(),
        'total_pcs': total_pcs,
        'busy_pcs': busy_pcs,
        'occupancy_pct': round((busy_pcs / total_pcs) * 100) if total_pcs else 0,
        'user': user_info,
        'zones': zones_data,
    })


@login_required
@require_POST
def api_book_pc(request):
    """API бронирования ПК с проверкой всех бизнес-правил внутри транзакции."""
    if not hasattr(request.user, 'client_account'):
        return JsonResponse({'ok': False, 'error': 'Бронировать ПК могут только клиенты.'}, status=403)

    try:
        data = json.loads(request.body)
        pc_id = int(data.get('pc_id'))
        hours = int(data.get('hours', 1))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'error': 'Некорректные данные запроса.'}, status=400)

    if hours < 1 or hours > 12:
        return JsonResponse({'ok': False, 'error': 'Длительность брони должна быть от 1 до 12 часов.'}, status=400)

    try:
        with transaction.atomic():
            pc = get_object_or_404(GamingPC.objects.select_for_update(), pk=pc_id)
            account = Account.objects.select_for_update().get(pk=request.user.client_account.pk)

            # Бизнес-правило: неисправный ПК нельзя забронировать
            if pc.status == GamingPC.STATUS_MAINTENANCE:
                return JsonResponse({'ok': False, 'error': 'Этот ПК неисправен и закрыт на обслуживание.'}, status=400)

            # Бизнес-правило: один ПК — один клиент
            has_active = BookingSession.objects.filter(
                pc=pc, status__in=[BookingSession.STATUS_BOOKED, BookingSession.STATUS_ACTIVE]
            ).exists()
            if pc.status != GamingPC.STATUS_FREE or has_active:
                return JsonResponse({'ok': False, 'error': 'Этот ПК уже занят или забронирован другим клиентом.'}, status=400)

            # Бизнес-правило: ограничение по скидкам (максимум 30%, не суммируются)
            discount_pct = account.client.get_active_discount_percent()
            base_price = pc.zone.hourly_rate * Decimal(hours)
            final_price = (base_price * (Decimal('100') - Decimal(discount_pct)) / Decimal('100')).quantize(Decimal('0.01'))

            # Бизнес-правило: баланс не может уходить в минус
            if account.balance < final_price:
                return JsonResponse({
                    'ok': False,
                    'error': f'Недостаточно средств! Нужно {final_price} ₽, на балансе {account.balance} ₽.',
                }, status=400)

            account.balance -= final_price
            account.save(update_fields=['balance'])

            pc.status = GamingPC.STATUS_BOOKED
            pc.save(update_fields=['status'])

            session = BookingSession.objects.create(
                pc=pc,
                account=account,
                hours=hours,
                applied_discount=discount_pct,
                total_price=final_price,
                status=BookingSession.STATUS_BOOKED,
            )
    except IntegrityError:
        return JsonResponse({'ok': False, 'error': 'Конфликт бронирования: этот ПК только что заняли.'}, status=409)

    return JsonResponse({
        'ok': True,
        'message': f'ПК {pc.code} успешно забронирован на {hours} ч. Списано {final_price} ₽.',
        'session_id': session.id,
        'new_balance': float(account.balance),
    })


@login_required
@require_POST
def api_cancel_my_booking(request):
    """Клиент может отменить свою ещё не начатую бронь с возвратом средств на баланс."""
    if not hasattr(request.user, 'client_account'):
        return JsonResponse({'ok': False, 'error': 'Только для клиентов.'}, status=403)

    try:
        data = json.loads(request.body)
        session_id = int(data.get('session_id'))
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'error': 'Некорректный ID брони.'}, status=400)

    with transaction.atomic():
        account = Account.objects.select_for_update().get(pk=request.user.client_account.pk)
        session = get_object_or_404(
            BookingSession.objects.select_for_update().select_related('pc'),
            pk=session_id,
            account=account,
        )
        if session.status != BookingSession.STATUS_BOOKED:
            return JsonResponse({'ok': False, 'error': 'Отменить можно только активную бронь до начала сессии.'}, status=400)

        account.balance += session.total_price
        account.save(update_fields=['balance'])

        session.status = BookingSession.STATUS_CANCELLED
        session.ended_at = timezone.now()
        session.save(update_fields=['status', 'ended_at'])

        pc = GamingPC.objects.select_for_update().get(pk=session.pc_id)
        if pc.status == GamingPC.STATUS_BOOKED:
            pc.status = GamingPC.STATUS_FREE
            pc.save(update_fields=['status'])

    return JsonResponse({
        'ok': True,
        'message': f'Бронь на {pc.code} отменена. На баланс возвращено {session.total_price} ₽.',
        'new_balance': float(account.balance),
    })


@login_required
@require_POST
def api_topup_balance(request):
    """Пополнение баланса учётной записи клиента."""
    if not hasattr(request.user, 'client_account'):
        return JsonResponse({'ok': False, 'error': 'Только для клиентов.'}, status=403)

    try:
        data = json.loads(request.body)
        amount = Decimal(str(data.get('amount', '0')))
    except (InvalidOperation, ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'error': 'Введите корректную сумму.'}, status=400)

    if amount <= 0 or amount > Decimal('50000'):
        return JsonResponse({'ok': False, 'error': 'Сумма пополнения должна быть от 1 до 50 000 ₽.'}, status=400)

    with transaction.atomic():
        account = Account.objects.select_for_update().get(pk=request.user.client_account.pk)
        account.balance += amount
        account.save(update_fields=['balance'])

    return JsonResponse({
        'ok': True,
        'message': f'Баланс пополнен на {amount} ₽.',
        'new_balance': float(account.balance),
    })


@login_required
@require_POST
def api_admin_pc_action(request):
    """Действия администратора с ПК в его закреплённой зоне."""
    role = _get_role(request.user)
    if role not in ('admin', 'owner'):
        return JsonResponse({'ok': False, 'error': 'Недостаточно прав.'}, status=403)

    try:
        data = json.loads(request.body)
        pc_id = int(data.get('pc_id'))
        action = data.get('action')
    except (ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'ok': False, 'error': 'Некорректные данные.'}, status=400)

    with transaction.atomic():
        pc = get_object_or_404(GamingPC.objects.select_for_update().select_related('zone'), pk=pc_id)

        # Бизнес-правило: администратор работает только со своей закреплённой зоной
        if role == 'admin' and pc.zone.administrator_id != request.user.admin_profile.id:
            return JsonResponse({'ok': False, 'error': 'Вы можете управлять только ПК в своей закреплённой зоне.'}, status=403)

        active_session = BookingSession.objects.select_for_update().filter(
            pc=pc,
            status__in=[BookingSession.STATUS_BOOKED, BookingSession.STATUS_ACTIVE],
        ).first()

        if action == 'start_session':
            if pc.status == GamingPC.STATUS_MAINTENANCE:
                return JsonResponse({'ok': False, 'error': 'Сначала снимите ПК с ремонта.'}, status=400)
            pc.status = GamingPC.STATUS_OCCUPIED
            pc.save(update_fields=['status'])
            if active_session:
                active_session.status = BookingSession.STATUS_ACTIVE
                active_session.started_at = timezone.now()
                active_session.save(update_fields=['status', 'started_at'])
            msg = f'Сессия на {pc.code} открыта.'

        elif action == 'end_session':
            pc.status = GamingPC.STATUS_FREE
            pc.save(update_fields=['status'])
            if active_session:
                active_session.status = BookingSession.STATUS_COMPLETED
                active_session.ended_at = timezone.now()
                active_session.save(update_fields=['status', 'ended_at'])
            msg = f'Сессия на {pc.code} завершена. ПК свободен.'

        elif action == 'cancel_booking':
            if active_session and active_session.status == BookingSession.STATUS_BOOKED:
                acc = Account.objects.select_for_update().get(pk=active_session.account_id)
                acc.balance += active_session.total_price
                acc.save(update_fields=['balance'])
                active_session.status = BookingSession.STATUS_CANCELLED
                active_session.ended_at = timezone.now()
                active_session.save(update_fields=['status', 'ended_at'])
            pc.status = GamingPC.STATUS_FREE
            pc.save(update_fields=['status'])
            msg = f'Бронь {pc.code} отменена, средства возвращены клиенту.'

        elif action == 'toggle_maintenance':
            if pc.status == GamingPC.STATUS_MAINTENANCE:
                pc.status = GamingPC.STATUS_FREE
                msg = f'{pc.code} возвращён в строй.'
            else:
                if pc.status in (GamingPC.STATUS_BOOKED, GamingPC.STATUS_OCCUPIED):
                    return JsonResponse({'ok': False, 'error': 'Сначала завершите активную сессию или отмените бронь.'}, status=400)
                pc.status = GamingPC.STATUS_MAINTENANCE
                msg = f'{pc.code} переведён на ремонт (бронирование заблокировано).'
            pc.save(update_fields=['status'])

        else:
            return JsonResponse({'ok': False, 'error': 'Неизвестное действие.'}, status=400)

    return JsonResponse({'ok': True, 'message': msg, 'new_status': pc.status})


@login_required
@require_POST
def api_owner_update_zone(request):
    """Владелец обновляет тариф зоны или меняет закреплённого администратора."""
    if _get_role(request.user) != 'owner':
        return JsonResponse({'ok': False, 'error': 'Только для владельца.'}, status=403)

    zone = get_object_or_404(GamingZone, pk=request.POST.get('zone_id'))
    try:
        new_rate = Decimal(request.POST.get('hourly_rate', '0'))
        if new_rate <= 0:
            raise ValueError()
    except (InvalidOperation, ValueError):
        messages.error(request, 'Тариф должен быть положительным числом.')
        return redirect('club:owner_panel')

    admin_id = request.POST.get('administrator_id')
    zone.hourly_rate = new_rate
    if admin_id:
        zone.administrator = get_object_or_404(Administrator, pk=admin_id)
    zone.save()
    messages.success(request, f'Зона «{zone.name}» обновлена.')
    return redirect('club:owner_panel')


@login_required
@require_POST
def api_owner_update_discount(request):
    """Владелец создаёт или обновляет ступень скидки (порог баланса -> процент, лимит 30%)."""
    if _get_role(request.user) != 'owner':
        return JsonResponse({'ok': False, 'error': 'Только для владельца.'}, status=403)

    try:
        balance = Decimal(request.POST.get('balance', '').replace(',', '.'))
        percent = int(request.POST.get('percent', '0'))
    except (InvalidOperation, ValueError):
        messages.error(request, 'Укажите порог баланса числом и процент целым числом.')
        return redirect('club:owner_panel')

    if balance < 0:
        messages.error(request, 'Порог баланса не может быть отрицательным.')
        return redirect('club:owner_panel')

    if percent < 0 or percent > MAX_DISCOUNT_PERCENT:
        messages.error(request, f'Нарушение бизнес-правила: скидка не может превышать {MAX_DISCOUNT_PERCENT}%.')
        return redirect('club:owner_panel')

    Discount.objects.update_or_create(balance=balance, defaults={'percent': percent})
    messages.success(request, f'Ступень «от {balance:.0f} ₽ — {percent}%» сохранена.')
    return redirect('club:owner_panel')
