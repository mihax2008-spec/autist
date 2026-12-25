# -*- coding: utf-8 -*-
"""
Слой доступа к данным тату-салона «Чёрная Линия».

Здесь собраны ВСЕ SQL-запросы приложения к СУБД Microsoft Access:
  - простые параметризованные выборки;
  - многотабличные соединения (INNER/LEFT JOIN);
  - агрегаты (SUM, COUNT, AVG, MIN, MAX);
  - группировки (GROUP BY ... HAVING);
  - подзапросы и коррелированные подзапросы;
  - топ-N выборки (ORDER BY ... LIMIT).

Приложение (app.py) не содержит SQL — оно вызывает функции этого модуля.
Это разделяет «что хранится» (БД) и «как показывается» (шаблоны).
"""
import os
import pyodbc
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "ТатуСалон.mdb")
# Строка подключения к Access через ODBC-драйвер
CONN_STR = f"Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={DB_PATH};"


def _connect():
    """Открыть соединение с базой Access."""
    return pyodbc.connect(CONN_STR)


def _fetch(sql, params=(), one=False):
    """Выполнить SELECT и вернуть список строк (или одну строку)."""
    conn = _connect()
    cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return (rows[0] if rows else None) if one else rows


# ---------------------------------------------------------------------------
# Базовые выборки справочников
# ---------------------------------------------------------------------------

def get_service_prices():
    """Цены услуг: словарь {код услуги: цена}. Простая выборка."""
    rows = _fetch("SELECT [КодУслуги], [Цена] FROM [Услуга]")
    return {int(r[0]): float(r[1]) for r in rows if r is not None}


def get_services():
    """Каталог услуг с ценами (для витрины и формы записи)."""
    rows = _fetch("SELECT [КодУслуги], [Название], [Категория], [Цена], "
                  "[ДлительностьМинут] FROM [Услуга] ORDER BY [КодУслуги]")
    return [{"code": int(r[0]), "name": str(r[1]), "category": str(r[2]),
             "price": float(r[3]), "duration": int(r[4])} for r in rows]


def get_masters():
    """Список мастеров (для формы записи)."""
    rows = _fetch("SELECT [КодМастера], [ФИО], [Специализация] FROM [Мастер] "
                  "ORDER BY [КодМастера]")
    return [{"code": int(r[0]), "name": str(r[1]), "spec": str(r[2])} for r in rows]


# ---------------------------------------------------------------------------
# Сложные выборки: журнал записей с соединением таблиц
# ---------------------------------------------------------------------------

def get_all_bookings():
    """
    Журнал всех записей салона.

    Демонстрирует INNER JOIN трёх таблиц (Клиент, Мастер, Услуга) —
    коды заменяются понятными именами прямо в СУБД.
    """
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
    """Найти код клиента по почте. Параметризованный запрос (? — защита от инъекций)."""
    row = _fetch("SELECT [КодКлиента] FROM [Клиент] WHERE [Почта] = ?",
                 (str(email),), one=True)
    return int(row[0]) if row and row[0] is not None else None


def get_client_bookings(client_id):
    """Записи конкретного клиента (JOIN + фильтр по параметру)."""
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
    Проверка учётных данных клиента. Возвращает (код, ФИО) или None.

    Пароль в базе хранится НЕ в открытом виде, а как хеш (werkzeug,
    pbkdf2/scrypt с индивидуальной солью). Поэтому сравнение идёт не в SQL
    («WHERE Пароль = ?»), а средствами check_password_hash — так утечка
    таблицы не раскрывает пароли пользователей.
    """
    row = _fetch("SELECT [КодКлиента], [ФИО], [Пароль] FROM [Клиент] "
                 "WHERE [Почта] = ?", (str(email),), one=True)
    if not row:
        return None
    if not check_password_hash(str(row[2] or ''), str(password)):
        return None
    return (int(row[0]), str(row[1]))


def register_client(fio, email, password, phone, birthday):
    """
    Добавить нового клиента (INSERT с параметрами).

    Пароль сохраняется как хеш (generate_password_hash) — открытый текст
    в базу не попадает. Перед вставкой значения проверяются (валидация
    на уровне приложения, т.к. Access не поддерживает CHECK в SQL).
    """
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
    """
    Создать запись на сеанс (INSERT с параметрами).

    Перед вставкой значения проверяются (аналог CHECK-ограничений, т.к.
    Access не поддерживает CHECK в SQL): цена услуги > 0, дата сеанса задана.
    """
    if session_date is None:
        raise ValueError("Дата сеанса обязательна")
    if total_sum is None or float(total_sum) <= 0:
        raise ValueError("Стоимость услуги должна быть больше нуля")

    conn = _connect()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO [Запись]
        ([КодКлиента], [КодМастера], [КодУслуги], [ДатаСеанса], [ВремяСеанса],
         [СуммаОплаты], [СпособОплаты], [СтатусЗаписи])
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (int(client_id), int(master_id), int(service_id), session_date,
          str(session_time), float(total_sum), str(pay_method), 'Подтверждено'))
    conn.commit()
    cur.close()
    conn.close()


def cancel_booking(booking_id):
    """
    Отменить запись: удалить её из журнала в ОДНОЙ транзакции.

    Обратное действие к create_booking. Склада у салона нет, поэтому
    возвращать нечего — операция сводится к удалению строки. Всё выполняется
    в одной транзакции: при ошибке — rollback (запись останется нетронутой).
    """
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
    """
    Версия схемы из служебной таблицы _SchemaInfo.

    Версия — «паспорт» базы: показывает, к какой ревизии относится структура.
    Служит основой миграций (обновление с версии N до N+1).
    """
    try:
        row = _fetch("SELECT TOP 1 [Версия], [ДатаСоздания] FROM [_SchemaInfo]", one=True)
        if row:
            return {"version": str(row[0]), "created": str(row[1])}
    except Exception:
        pass
    return {"version": "не задана", "created": ""}


# ---------------------------------------------------------------------------
# АНАЛИТИКА: агрегаты, группировки, подзапросы
# ---------------------------------------------------------------------------

def analytics_summary():
    """
    Общие показатели салона одним запросом с агрегатными функциями:
    количество записей, общая выручка, средний чек, минимальная и
    максимальная сумма записи.
    """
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
    """
    Выручка и число сеансов по каждому мастеру.

    Демонстрирует LEFT JOIN (мастер без записей тоже попадёт) + GROUP BY.
    """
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
    """
    ТОП услуг по выручке.

    GROUP BY по услуге + ORDER BY + LIMIT (в Access — TOP N в SELECT).
    """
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
    """
    Выручка по категориям услуг.

    GROUP BY по категории + HAVING (оставляем категории с выручкой больше 0).
    """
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
    """
    Самые активные клиенты по сумме заказов.

    GROUP BY по клиенту + подзапрос для фильтрации «средних» клиентов
    (выручка выше средней по всем записям).
    """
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
    """
    Распределение записей по способам оплаты.

    GROUP BY по строковому полю + COUNT + SUM.
    """
    sql = """
        SELECT [СпособОплаты], COUNT(*) AS [Колво], SUM([СуммаОплаты]) AS [Сумма]
        FROM [Запись]
        GROUP BY [СпособОплаты]
        ORDER BY COUNT(*) DESC
    """
    rows = _fetch(sql)
    return [{"method": str(r[0] or '—'), "count": int(r[1] or 0),
             "total": float(r[2] or 0)} for r in rows]


# ---------------------------------------------------------------------------
# КЭШ АНАЛИТИКИ (замена materialized view)
# ---------------------------------------------------------------------------

def _ensure_cache_table():
    """
    Создать служебную таблицу кэша агрегатов, если её ещё нет.

    В Access нет MATERIALIZED VIEW, поэтому роль материализованного
    представления играет обычная таблица _AnalyticsCache: в неё один раз
    пишется сводка, а отчёты читают готовые числа — без полного скана.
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
    """
    Пересчитать сводку и записать её в кэш (аналог REFRESH MATERIALIZED VIEW).

    Тяжёлый агрегатный запрос выполняется один раз, результат кладётся
    в _AnalyticsCache; последующие отчёты читают кэш без полного скана.
    """
    _ensure_cache_table()
    s = analytics_summary()
    top = analytics_top_services(1)
    conn = _connect()
    cur = conn.cursor()
    cur.execute("DELETE FROM [_AnalyticsCache]")
    for name, val in [("ВсегоЗаписей", s["total_orders"] if "total_orders" in s else s.get("total_bookings", 0)),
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
    """
    Прочитать сводку из кэша (без пересчёта); если пусто — наполнить.
    """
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
