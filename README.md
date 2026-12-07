# CompClub — Веб-приложение для CyberClubDB (Django 5.1 + PostgreSQL)

## 1. Быстрый запуск (SQLite или пустая PostgreSQL)
1. Распакуйте архив в папку без кириллицы (например, `D:\compclub`).
2. Запустите `run_windows.bat` или выполните команды:
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

## 2. Подключение вашей пустой базы PostgreSQL (pgAdmin)
1. Установите драйвер PostgreSQL (совместим с Python 3.14):
```bash
pip install -r requirements-postgres.txt
```
2. Скопируйте `.env.example` в `.env` и заполните данные вашей БД из pgAdmin:
```env
USE_POSTGRES=True
DB_NAME=CyberClubDB
DB_USER=postgres
DB_PASSWORD=ваш_пароль
DB_HOST=localhost
DB_PORT=5432
```
3. Создайте таблицы в вашей базе:
```bash
python manage.py migrate
```
4. Создайте аккаунт владельца (для входа в `/admin/` и `/owner/`):
```bash
python manage.py createsuperuser
```
5. Запустите сервер `python manage.py runserver` и заполните пустую базу вручную через `http://127.0.0.1:8000/admin/` (либо одной командой `python manage.py seed_data` для демо-данных).

## 3. Автоматические тесты (проверка бизнес-правил)
```bash
python manage.py test
```
