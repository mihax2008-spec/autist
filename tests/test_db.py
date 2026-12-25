# -*- coding: utf-8 -*-
"""
Тесты слоя доступа к данным (db.py).

По одному тесту на каждую SQL-конструкцию из README: JOIN, GROUP BY/HAVING,
топ-N (TOP N), коррелированный подзапрос — плюс транзакции, запись к мастеру
и валидация значений. Все тесты идут на временной Access-базе (фикстура temp_db).

Особенность Access: db._fetch возвращает строки pyodbc — доступ к столбцам
идёт по индексу (r[0]), а не по имени.
"""
import pytest


def test_bookings_join(temp_db):
    """INNER JOIN Запись+Клиент+Мастер+Услуга: журнал непустой, имена подставлены."""
    import db
    rows = db.get_all_bookings()
    assert len(rows) >= 10
    assert all(r["client_name"] and r["master_name"] and r["service_name"]
               for r in rows)


def test_services_and_masters(temp_db):
    """Справочники: услуги с ценой/длительностью и мастера со специализацией."""
    import db
    services = db.get_services()
    masters = db.get_masters()
    assert len(services) >= 5
    assert all(s["price"] > 0 and s["duration"] > 0 for s in services)
    assert len(masters) >= 5
    assert all(m["spec"] for m in masters)


def test_summary_aggregates(temp_db):
    """COUNT/SUM/AVG/MIN/MAX: сводка по записям содержит ожидаемые поля."""
    import db
    s = db.analytics_summary()
    assert s["total_bookings"] == 10
    assert s["total_revenue"] > 0
    assert s["min_check"] <= s["avg_check"] <= s["max_check"]


def test_top_services_limit(temp_db):
    """Топ-N (TOP N): возвращается не больше limit строк, отсортированных."""
    import db
    top = db.analytics_top_services(3)
    assert len(top) <= 3
    revenues = [t["revenue"] for t in top]
    assert revenues == sorted(revenues, reverse=True)


def test_by_master_left_join(temp_db):
    """LEFT JOIN + GROUP BY: в отчёте по мастерам есть все мастера."""
    import db
    rows = db.analytics_by_master()
    # мастеров в демо-данных 5, LEFT JOIN вернёт всех
    assert len(rows) == len(db.get_masters())
    assert all(r["revenue"] >= 0 for r in rows)


def test_group_by_having_category(temp_db):
    """GROUP BY + HAVING: выручка по категориям, только с положительной суммой."""
    import db
    rows = db.analytics_by_category()
    assert len(rows) > 0
    assert all(r["revenue"] > 0 for r in rows)


def test_correlated_subquery_above_avg(temp_db):
    """Коррелированный подзапрос: клиенты с суммой выше средней по салону."""
    import db
    rows = db.analytics_top_clients_above_avg(10)
    avg = db.analytics_summary()["avg_check"]
    # Подзапрос в HAVING оставляет клиентов, чья суммарная выручка выше среднего чека
    for r in rows:
        # _fetch возвращает строки pyodbc: [ФИО, cnt, total] — сумма в r[2]
        assert float(r[2] or 0) > avg


def test_booking_transaction(temp_db):
    """Транзакция: запись создаётся и удаляется (отмена), журнал возвращается."""
    import db
    before = len(db.get_all_bookings())
    db.create_booking(1, 1, 1, "2026-10-01", "12:00", 6000.0, "Карта")
    assert len(db.get_all_bookings()) == before + 1

    # Номер последней записи берём из журнала и отменяем именно её
    last_id = db.get_all_bookings()[-1]["id"]
    db.cancel_booking(last_id)
    assert len(db.get_all_bookings()) == before


def test_booking_validation_check(temp_db):
    """Валидация: запись с нулевой суммой отклоняется."""
    import db
    with pytest.raises(ValueError):
        db.create_booking(1, 1, 1, "2026-10-01", "12:00", 0, "Карта")


def test_password_hashed_and_auth(temp_db):
    """Пароль хранится хешем; вход по верному паролю, отказ — по неверному."""
    import db, create_db
    row = db._fetch("SELECT Пароль FROM Клиент WHERE Почта = ?",
                    ("wizi-banike39@mail.ru",), one=True)
    assert str(row[0]) != create_db.CLIENT_PASSWORD  # это хеш, не открытый текст
    assert db.authenticate_client("wizi-banike39@mail.ru", create_db.CLIENT_PASSWORD)
    assert db.authenticate_client("wizi-banike39@mail.ru", "wrong") is None


def test_register_unique_email(temp_db):
    """Регистрация: новый клиент входит; повторная почта отвергается (UNIQUE)."""
    import db
    db.register_client("Тестов Тест Тестович", "dup@test.ru", "secret123",
                       "+7 900 000-00-00", "2000-01-01")
    assert db.authenticate_client("dup@test.ru", "secret123")
    with pytest.raises(Exception):
        db.register_client("Дубль", "dup@test.ru", "secret123",
                           "+7 900 000-00-01", "2000-01-01")


def test_integrity_no_mismatch(temp_db):
    """Проверка целостности: в согласованных данных расхождений нет."""
    import db
    assert db.check_booking_integrity() == []


def test_analytics_cache(temp_db):
    """Кэш аналитики: после refresh сводка читается из кэша."""
    import db
    db.refresh_analytics_cache()
    cached = db.get_cached_summary()
    assert cached["cached"] is True
    assert "Выручка" in cached["data"]


def test_schema_version(temp_db):
    """Версия схемы записана служебной таблицей _SchemaInfo."""
    import db
    assert db.get_schema_version()["version"] == "1.0.0"
