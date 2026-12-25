# -*- coding: utf-8 -*-
"""
Слой доступа к данным тату-салона «Чёрная Линия».

Весь SQL приложения живёт тут: выборки справочников, журнал записей,
отчёты для аналитики. Плюс транзакции, хеширование паролей и кэш сводки.
app.py только вызывает функции отсюда.
"""
import os

import pyodbc
from werkzeug.security import generate_password_hash, check_password_hash

import config

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Путь к базе приходит из config (.env)
DB_PATH = config.DB_PATH
CONN_STR = f"Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={DB_PATH};"


def _connect():
    """Открыть соединение с базой Access."""
    return pyodbc.connect(CONN_STR)


def _fetch(sql, params=(), one=False):
    """Выполнить SELECT: список строк или одну строку при one=True."""
    conn = _connect()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return (rows[0] if rows else None) if one else rows


# --- Справочники ---

def get_service_prices():
    """Словарь {код услуги: цена}."""
    rows = _fetch("SELECT [КодУслуги], [Цена] FROM [Услуга]")
    return {int(r[0]): float(r[1]) for r in rows if r is not None}


def get_services():
    """Каталог услуг для витрины и формы записи."""
    rows = _fetch("SELECT [КодУслуги], [Название], [Категория], [Цена], "
                  "[ДлительностьМинут] FROM [Услуга] ORDER BY [КодУслуги]")
    return [{"code": int(r[0]), "name": str(r[1]), "category": str(r[2]),
             "price": float(r[3]), "duration": int(r[4])} for r in rows]


def get_masters():
    """Мастера для формы записи."""
    rows = _fetch("SELECT [КодМастера], [ФИО], [Специализация] FROM [Мастер] "
                  "ORDER BY [КодМастера]")
    return [{"code": int(r[0]), "name": str(r[1]), "spec": str(r[2])} for r in rows]


# --- Журнал записей ---

def get_all_bookings():
    """Журнал записей: JOIN трёх таблиц, коды заменяются именами."""
    sql = """
        SELECT z.[НомерЗаписи], k.[ФИО], m.[ФИО], u.[Название], u.[ДлительностьМинут],
               z.[ДатаСеанса], z.[ВремяСеанса], z.[СпособОплаты], z.[СуммаОплаты],
               z.[СтатусЗаписи]
        FROM ((([Запись] z
            INNER JOIN [Клиент] k ON z.[КодКлиента] = k.[КодКлиента])
            INNER JOIN [Мастер] m ON z.[КодМастера] = m.[КодМастера])
            INNER JOIN [Услуга] u ON z.[КодУслуги] = u.[КодУслуги])
        ORDER BY z.[НомерЗаписи]
    """
    rows = _fetch(sql)
    return [{
        "id": str(r[0]),
        "client_name": str(r[1]),
        "master_name": str(r[2]),
        "service_name": str(r[3]),
        "duration": int(r[4]) if r[4] is not None else 0,
        "session_date": r[5].strftime('%d.%m.%Y') if r[5] else "",
        "session_time": str(r[6] or ''),
        "payment": str(r[7] or ''),
        "total_price": f"{float(r[8] or 0):,.2f} ₽",
        "status": str(r[9] or ''),
    } for r in rows]


def get_client_id_by_email(email):
    """Код клиента по почте (или None)."""
    row = _fetch("SELECT [КодКлиента] FROM [Клиент] WHERE [Почта] = ?",
                 (str(email),), one=True)
    return int(row[0]) if row and row[0] is not None else None


def get_client_bookings(client_id):
    """Записи одного клиента."""
    sql = """
        SELECT z.[НомерЗаписи], u.[Название], u.[ДлительностьМинут], m.[ФИО],
               z.[ДатаСеанса], z.[ВремяСеанса], z.[СуммаОплаты], z.[СтатусЗаписи]
        FROM (([Запись] z
            INNER JOIN [Услуга] u ON z.[КодУслуги] = u.[КодУслуги])
            INNER JOIN [Мастер] m ON z.[КодМастера] = m.[КодМастера])
        WHERE z.[КодКлиента] = ?
        ORDER BY z.[ДатаСеанса]
    """
    rows = _fetch(sql, (int(client_id),))
    return [{
        "id": str(r[0]),
        "service_name": str(r[1]),
        "duration": int(r[2]) if r[2] is not None else 0,
        "master_name": str(r[3]),
        "session_date": r[4].strftime('%d.%m.%Y') if r[4] else "",
        "session_time": str(r[5] or ''),
        "total_price": f"{float(r[6] or 0):,.2f} ₽",
        "status": str(r[7] or ''),
    } for r in rows]


def authenticate_client(email, password):
    """
    Проверка входа клиента. Возвращает (код, ФИО) или None.

    Пароль в базе лежит хешем (werkzeug), поэтому сравнение идёт через
    check_password_hash, а не в SQL.
    """
    row = _fetch("SELECT [КодКлиента], [ФИО], [Пароль] FROM [Клиент] "
                 "WHERE [Почта] = ?", (str(email),), one=True)
    if not row:
        return None
    if not check_password_hash(str(row[2] or ''), str(password)):
        return None
    return (int(row[0]), str(row[1]))


def register_client(fio, email, password, phone, birthday):
    """Новый клиент. Пароль пишется хешем, почту защищает UNIQUE-индекс."""
    if not fio or not email or not password:
        raise ValueError("ФИО, почта и пароль обязательны")
    email = str(email).strip()
    if '@' not in email:
        raise ValueError("Некорректный адрес почты")

    password_hash = generate_password_hash(str(password))

    conn = _connect()
    cur = conn.cursor()
    cur.execute("INSERT INTO [Клиент] ([ФИО], [Почта], [Пароль], [Телефон], "
                "[ДатаРождения]) VALUES (?, ?, ?, ?, ?)",
                (str(fio), email, password_hash, str(phone), birthday))
    conn.commit()
    cur.close()
    conn.close()


def create_booking(client_id, master_id, service_id, session_date, session_time,
                   total_sum, pay_method):
    """Оформить запись. Вставка в транзакции, при ошибке — rollback."""
    if session_date is None:
        raise ValueError("Дата сеанса обязательна")
    if total_sum is None or float(total_sum) <= 0:
        raise ValueError("Стоимость услуги должна быть больше нуля")

    conn = _connect()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO [Запись]
            ([КодКлиента], [КодМастера], [КодУслуги], [ДатаСеанса], [ВремяСеанса],
             [СуммаОплаты], [СпособОплаты], [СтатусЗаписи])
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (int(client_id), int(master_id), int(service_id), session_date,
              str(session_time), float(total_sum), str(pay_method), 'Подтверждено'))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def cancel_booking(booking_id):
    """Отменить запись (удаление строки в транзакции)."""
    conn = _connect()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM [Запись] WHERE [НомерЗаписи] = ?", (int(booking_id),))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_schema_version():
    """Версия схемы из таблицы _SchemaInfo."""
    try:
        row = _fetch("SELECT TOP 1 [Версия], [ДатаСоздания] FROM [_SchemaInfo]", one=True)
        if row:
            return {"version": str(row[0]), "created": str(row[1])}
    except Exception:
        pass
    return {"version": "не задана", "created": ""}


# --- Аналитика: агрегаты, группировки, подзапросы ---

def analytics_summary():
    """Сводка: число записей, выручка, средний/мин/макс чек."""
    row = _fetch("""
        SELECT COUNT(*), SUM([СуммаОплаты]), AVG([СуммаОплаты]),
               MIN([СуммаОплаты]), MAX([СуммаОплаты])
        FROM [Запись]
    """, one=True)
    return {
        "total_bookings": int(row[0] or 0),
        "total_revenue": float(row[1] or 0),
        "avg_check": float(row[2] or 0),
        "min_check": float(row[3] or 0),
        "max_check": float(row[4] or 0),
    }


def analytics_by_master():
    """Выручка и число сеансов по мастерам (LEFT JOIN + GROUP BY)."""
    sql = """
        SELECT m.[ФИО], COUNT(z.[НомерЗаписи]) AS [Сеансов],
               SUM(z.[СуммаОплаты]) AS [Выручка]
        FROM [Мастер] m
        LEFT JOIN [Запись] z ON m.[КодМастера] = z.[КодМастера]
        GROUP BY m.[ФИО]
        ORDER BY SUM(z.[СуммаОплаты]) DESC
    """
    rows = _fetch(sql)
    return [{"master": str(r[0]), "bookings": int(r[1] or 0),
             "revenue": float(r[2] or 0)} for r in rows]


def analytics_top_services(limit=5):
    """ТОП услуг по выручке."""
    sql = f"""
        SELECT TOP {int(limit)} u.[Название], COUNT(z.[НомерЗаписи]) AS [Колво],
               SUM(z.[СуммаОплаты]) AS [Выручка]
        FROM [Услуга] u
        INNER JOIN [Запись] z ON u.[КодУслуги] = z.[КодУслуги]
        GROUP BY u.[Название]
        ORDER BY SUM(z.[СуммаОплаты]) DESC
    """
    rows = _fetch(sql)
    return [{"service": str(r[0]), "count": int(r[1] or 0),
             "revenue": float(r[2] or 0)} for r in rows]


def analytics_by_category():
    """Выручка по категориям (GROUP BY + HAVING)."""
    sql = """
        SELECT u.[Категория], COUNT(z.[НомерЗаписи]) AS [Колво],
               SUM(z.[СуммаОплаты]) AS [Выручка]
        FROM [Услуга] u
        INNER JOIN [Запись] z ON u.[КодУслуги] = z.[КодУслуги]
        GROUP BY u.[Категория]
        HAVING SUM(z.[СуммаОплаты]) > 0
        ORDER BY SUM(z.[СуммаОплаты]) DESC
    """
    rows = _fetch(sql)
    return [{"category": str(r[0]), "count": int(r[1] or 0),
             "revenue": float(r[2] or 0)} for r in rows]


def analytics_top_clients(limit=5):
    """Самые активные клиенты по сумме (GROUP BY + TOP N)."""
    sql = f"""
        SELECT TOP {int(limit)} k.[ФИО], COUNT(z.[НомерЗаписи]) AS [Колво],
               SUM(z.[СуммаОплаты]) AS [Сумма]
        FROM [Клиент] k
        INNER JOIN [Запись] z ON k.[КодКлиента] = z.[КодКлиента]
        GROUP BY k.[ФИО]
        ORDER BY SUM(z.[СуммаОплаты]) DESC
    """
    rows = _fetch(sql)
    return [{"client": str(r[0]), "count": int(r[1] or 0),
             "total": float(r[2] or 0)} for r in rows]


def analytics_payment_methods():
    """Распределение записей по способам оплаты."""
    sql = """
        SELECT [СпособОплаты], COUNT(*) AS [Колво], SUM([СуммаОплаты]) AS [Сумма]
        FROM [Запись]
        GROUP BY [СпособОплаты]
        ORDER BY COUNT(*) DESC
    """
    rows = _fetch(sql)
    return [{"method": str(r[0] or '—'), "count": int(r[1] or 0),
             "total": float(r[2] or 0)} for r in rows]


def analytics_top_clients_above_avg(limit=5):
    """Клиенты с суммой выше среднего чека (подзапрос в HAVING)."""
    sql = f"""
        SELECT TOP {int(limit)} k.[ФИО] AS [client], COUNT(z.[НомерЗаписи]) AS [cnt],
               SUM(z.[СуммаОплаты]) AS [total]
        FROM [Клиент] k
        INNER JOIN [Запись] z ON k.[КодКлиента] = z.[КодКлиента]
        GROUP BY k.[ФИО]
        HAVING SUM(z.[СуммаОплаты]) > (SELECT AVG([СуммаОплаты]) FROM [Запись])
        ORDER BY SUM(z.[СуммаОплаты]) DESC
    """
    return _fetch(sql)


def check_booking_integrity():
    """Записи, где сумма расходится с ценой услуги (в норме — пусто)."""
    return _fetch("""
        SELECT z.[НомерЗаписи] AS [id], z.[СуммаОплаты] AS [booking_sum],
               (SELECT u.[Цена] FROM [Услуга] u
                WHERE u.[КодУслуги] = z.[КодУслуги]) AS [service_price]
        FROM [Запись] z
        WHERE z.[СуммаОплаты] <> (SELECT u.[Цена] FROM [Услуга] u
                                  WHERE u.[КодУслуги] = z.[КодУслуги])
    """)


# --- Кэш аналитики (замена materialized view) ---

def _ensure_cache_table():
    """Создать таблицу кэша _AnalyticsCache, если её ещё нет.

    В Access нет MATERIALIZED VIEW, поэтому сводка хранится в обычной
    таблице: один раз пересчитали — отчёты читают готовые числа.
    """
    conn = _connect()
    cur = conn.cursor()
    try:
        cur.execute("SELECT TOP 1 [Показатель] FROM [_AnalyticsCache]")
    except Exception:
        conn.rollback()
        cur.execute("""
            CREATE TABLE [_AnalyticsCache] (
                [Показатель] TEXT(64),
                [Значение]   CURRENCY,
                [Обновлено]  DATETIME
            )
        """)
        conn.commit()
    cur.close()
    conn.close()


def refresh_analytics_cache():
    """Пересчитать сводку и перезаписать кэш."""
    _ensure_cache_table()
    s = analytics_summary()
    top = analytics_top_services(1)
    conn = _connect()
    cur = conn.cursor()
    cur.execute("DELETE FROM [_AnalyticsCache]")
    for name, val in [("ВсегоЗаписей", s["total_bookings"]),
                      ("Выручка", s["total_revenue"]),
                      ("СреднийЧек", s["avg_check"]),
                      ("ТопЗначение", top[0]["revenue"] if top else 0)]:
        cur.execute("INSERT INTO [_AnalyticsCache] ([Показатель],[Значение],[Обновлено]) "
                    "VALUES (?,?,Now())", (name, float(val)))
    conn.commit()
    cur.close()
    conn.close()
    return {"refreshed": True}


def get_cached_summary():
    """Сводка из кэша; если кэш пуст — сначала пересчитать."""
    _ensure_cache_table()
    rows = _fetch("SELECT [Показатель], [Значение], [Обновлено] "
                  "FROM [_AnalyticsCache]")
    if not rows:
        refresh_analytics_cache()
        rows = _fetch("SELECT [Показатель], [Значение], [Обновлено] "
                      "FROM [_AnalyticsCache]")
    data = {str(r[0]): float(r[1] or 0) for r in rows}
    updated = str(rows[0][2]) if rows else ""
    return {"data": data, "updated": updated, "cached": True}
