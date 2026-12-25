-- ============================================================================
-- ЧЁРНАЯ ЛИНИЯ — эталонная схема БД (PostgreSQL)
--
-- Проект работает на Microsoft Access (файл ТатуСалон.mdb), но эта схема
-- показывает, как та же модель выглядела бы в продакшн-СУБД.
-- Access не поддерживает CHECK/UNIQUE в SQL-конструкторе и не имеет
-- серверного планировщика, поэтому здесь собраны ограничения, которых
-- не хватает в Access-версии: CHECK, UNIQUE, явные индексы, SERIAL.
--
-- Версия схемы: 1.0.0
-- ============================================================================

-- Клиенты салона
CREATE TABLE Клиент (
    КодКлиента     SERIAL        PRIMARY KEY,
    ФИО            VARCHAR(255)  NOT NULL,
    Почта          VARCHAR(255)  NOT NULL UNIQUE,           -- уникальность
    Пароль         VARCHAR(255)  NOT NULL,                  -- хранится ХЕШ
    Телефон        VARCHAR(32),
    ДатаРождения   DATE,
    CONSTRAINT chk_возраст CHECK (ДатаРождения < CURRENT_DATE)
);

-- Мастера (тату-артисты)
CREATE TABLE Мастер (
    КодМастера     SERIAL        PRIMARY KEY,
    ФИО            VARCHAR(255)  NOT NULL,
    Специализация  VARCHAR(255),
    Телефон        VARCHAR(32),
    ГрафикРаботы   VARCHAR(64),
    СтажЛет        INTEGER       CHECK (СтажЛет >= 0)       -- CHECK
);

-- Каталог услуг
CREATE TABLE Услуга (
    КодУслуги          SERIAL        PRIMARY KEY,
    Название           VARCHAR(255)  NOT NULL,
    Описание           VARCHAR(500),
    Категория          VARCHAR(100),
    Цена               NUMERIC(12,2) NOT NULL CHECK (Цена > 0),            -- CHECK
    ДлительностьМинут  INTEGER       NOT NULL CHECK (ДлительностьМинут > 0) -- CHECK
);

-- Записи клиентов на сеанс
CREATE TABLE Запись (
    НомерЗаписи    SERIAL        PRIMARY KEY,
    КодКлиента     INTEGER       NOT NULL REFERENCES Клиент(КодКлиента),
    КодМастера     INTEGER       NOT NULL REFERENCES Мастер(КодМастера),
    КодУслуги      INTEGER       NOT NULL REFERENCES Услуга(КодУслуги),
    ДатаСеанса     DATE          NOT NULL DEFAULT CURRENT_DATE,
    ВремяСеанса    VARCHAR(16),
    СуммаОплаты    NUMERIC(12,2) NOT NULL CHECK (СуммаОплаты >= 0),  -- CHECK
    СпособОплаты   VARCHAR(50),
    СтатусЗаписи   VARCHAR(50)
);

-- Индексы по FK-полям и дате сеанса (PostgreSQL сам создаёт не все)
CREATE INDEX ix_zapis_client   ON Запись(КодКлиента);
CREATE INDEX ix_zapis_master   ON Запись(КодМастера);
CREATE INDEX ix_zapis_service  ON Запись(КодУслуги);
CREATE INDEX ix_zapis_date     ON Запись(ДатаСеанса);
CREATE INDEX ix_master_spec    ON Мастер(Специализация);
CREATE INDEX ix_service_name   ON Услуга(Название);

-- ============================================================================
-- Что даёт эталон против Access-версии:
--   • CHECK-ограничения (Цена>0, ДлительностьМинут>0, СуммаОплаты>=0) — в схеме;
--   • UNIQUE (Почта) — на уровне БД;
--   • SERIAL/IDENTITY вместо COUNTER и NUMERIC вместо CURRENCY;
--   • серверные транзакции, права пользователей БД, репликация и бэкапы.
-- ============================================================================
