DROP VIEW IF EXISTS "Отчёт_по_сеансу";

ALTER TABLE "Скидки"         ALTER COLUMN "Баланс" TYPE NUMERIC(10,2);
ALTER TABLE "Учётная_запись" ALTER COLUMN "Баланс" TYPE NUMERIC(10,2);
ALTER TABLE "Учётная_запись" ALTER COLUMN "Пароль" TYPE VARCHAR(255);
ALTER TABLE "Учётная_запись" ADD COLUMN "ID_пользователя" INTEGER UNIQUE;
ALTER TABLE "Учётная_запись" ADD COLUMN "Дата_регистрации" TIMESTAMPTZ NOT NULL DEFAULT now();

ALTER TABLE "Администратор" ADD COLUMN "ID_пользователя" INTEGER UNIQUE;

ALTER TABLE "Клиент" ADD COLUMN "Email" VARCHAR(254) NOT NULL DEFAULT '';

ALTER TABLE "Игровая_зона" ADD COLUMN "Описание" TEXT NOT NULL DEFAULT '';

ALTER TABLE "Характеристики" ADD COLUMN "Название" VARCHAR(100) NOT NULL DEFAULT '';
ALTER TABLE "Характеристики" ADD COLUMN "Периферия" VARCHAR(150) NOT NULL DEFAULT '';
UPDATE "Характеристики" SET "Название" = 'Конфигурация ' || "ID_характеристики" WHERE "Название" = '';
ALTER TABLE "Характеристики" ADD CONSTRAINT "Характеристики_Название_key" UNIQUE ("Название");

ALTER TABLE "Игровой_ПК" ADD COLUMN "Код_ПК" VARCHAR(20);
UPDATE "Игровой_ПК" SET "Код_ПК" = 'PC-' || LPAD("ID_ПК"::TEXT, 2, '0');
ALTER TABLE "Игровой_ПК" ALTER COLUMN "Код_ПК" SET NOT NULL;
ALTER TABLE "Игровой_ПК" ADD CONSTRAINT "Игровой_ПК_Код_ПК_key" UNIQUE ("Код_ПК");

DO $$
DECLARE c RECORD;
BEGIN
    FOR c IN
        SELECT conname FROM pg_constraint
        WHERE conrelid = '"Игровой_ПК"'::regclass
          AND contype = 'c'
          AND pg_get_constraintdef(oid) LIKE '%Статус%'
    LOOP
        EXECUTE format('ALTER TABLE "Игровой_ПК" DROP CONSTRAINT %I', c.conname);
    END LOOP;
END $$;

ALTER TABLE "Игровой_ПК" ADD CONSTRAINT "Игровой_ПК_Статус_check"
    CHECK ("Статус" IN ('Свободен', 'Забронирован', 'Занят', 'Ремонт'));

CREATE TABLE "Сеанс" (
    "ID_сеанса"      SERIAL PRIMARY KEY,
    "ID_ПК"          INTEGER NOT NULL REFERENCES "Игровой_ПК" ("ID_ПК") ON UPDATE CASCADE ON DELETE RESTRICT,
    "ID_аккаунта"    INTEGER NOT NULL REFERENCES "Учётная_запись" ("ID_аккаунта") ON UPDATE CASCADE ON DELETE CASCADE,
    "Часы"           SMALLINT     NOT NULL CHECK ("Часы" BETWEEN 1 AND 12),
    "Скидка"         SMALLINT     NOT NULL DEFAULT 0 CHECK ("Скидка" BETWEEN 0 AND 100),
    "Итоговая_сумма" NUMERIC(10,2) NOT NULL CHECK ("Итоговая_сумма" >= 0),
    "Статус"         VARCHAR(30)  NOT NULL DEFAULT 'Забронировано'
                     CHECK ("Статус" IN ('Забронировано', 'Идёт сессия', 'Завершена', 'Отменена')),
    "Создано"        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    "Начало"         TIMESTAMPTZ,
    "Окончание"      TIMESTAMPTZ
);

CREATE UNIQUE INDEX "Сеанс_один_активный_на_ПК" ON "Сеанс" ("ID_ПК")
    WHERE "Статус" IN ('Забронировано', 'Идёт сессия');

CREATE VIEW "Отчёт_по_сеансу" AS
SELECT
    "Фамилия", "Имя", "Отчество", "Логин", "Номер_места", "Название_зоны", "Стоимость_часа",
    "Скидка_процент",
    ROUND("Стоимость_часа" * (100 - "Скидка_процент") / 100.0, 2) AS "Итоговая_стоимость_часа"
FROM (
    SELECT
        "Клиент"."Фамилия",
        "Клиент"."Имя",
        "Клиент"."Отчество",
        "Учётная_запись"."Логин",
        "Игровой_ПК"."Номер_места",
        "Игровая_зона"."Название_зоны",
        "Игровая_зона"."Стоимость_часа",
        COALESCE(
            (SELECT "Скидки"."Скидки"
             FROM "Скидки"
             WHERE "Скидки"."Баланс" <= "Учётная_запись"."Баланс"
             ORDER BY "Скидки"."Баланс" DESC
             LIMIT 1),
            0) AS "Скидка_процент"
    FROM "Клиент"
    JOIN "Учётная_запись" ON "Учётная_запись"."ID_клиента" = "Клиент"."ID_клиента"
    JOIN "Игровой_ПК"     ON "Игровой_ПК"."ID_ПК"          = "Клиент"."ID_ПК"
    JOIN "Игровая_зона"   ON "Игровая_зона"."ID_зоны"      = "Игровой_ПК"."ID_зоны"
) AS "Данные";