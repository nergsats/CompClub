@echo off
chcp 65001 >nul
echo === Запуск CompClub ===

if not exist venv (
    echo [1/4] Создаем виртуальное окружение venv...
    python -m venv venv
    if errorlevel 1 (
        echo ОШИБКА: Python не найден в PATH!
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat

echo [2/4] Устанавливаем базовые зависимости Django...
pip install -r requirements.txt
if errorlevel 1 (
    echo ОШИБКА установки пакетов!
    pause
    exit /b 1
)

echo [3/4] Создаем таблицы в базе данных (migrate)...
python manage.py migrate
if errorlevel 1 (
    echo ОШИБКА миграции БД! Проверьте настройки .env если включен PostgreSQL.
    pause
    exit /b 1
)

echo [4/4] Запускаем сервер...
echo.
echo   Сайт доступен по адресу: http://127.0.0.1:8000/
echo   Админка БД:              http://127.0.0.1:8000/admin/
echo   (Для заполнения демо-данными откройте второй терминал и выполните: python manage.py seed_data)
echo.
python manage.py runserver
pause
