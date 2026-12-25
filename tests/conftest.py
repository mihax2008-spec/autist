# -*- coding: utf-8 -*-
"""
Общие фикстуры pytest.

База для тестов создаётся во временной папке (tmp_path), а НЕ в боевом
ТатуСалон.mdb: тесты не портят рабочие данные и не зависят от них.

СУБД — Microsoft Access (.mdb), поэтому временная база собирается тем же
генератором (db_builder), что и боевая, и слой db.py переключается на неё
(подменяются db.DB_PATH и строка подключения db.CONN_STR).
"""
import os
import sys

import pytest

# Корень проекта — в sys.path, чтобы импортировать app/db/config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import create_db as cd  # noqa: E402  (нужны TABLES и функции сборки)


def _conn_str(path):
    """Строка подключения к Access для указанного файла .mdb."""
    return f"Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={path};"


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    """Создать временную Access-базу и переключить db.DB_PATH/CONN_STR на неё."""
    db_file = str(tmp_path / "test.mdb")

    # Собираем базу из того же описания, что и боевая
    from db_builder import build_database, write_schema_version
    build_database(db_file, cd.TABLES)
    write_schema_version(db_file)

    import db
    monkeypatch.setattr(db, "DB_PATH", db_file)
    monkeypatch.setattr(db, "CONN_STR", _conn_str(db_file))
    yield db_file


@pytest.fixture()
def client(temp_db, monkeypatch):
    """Flask-клиент поверх временной базы."""
    import app as appmod
    appmod.app.config["TESTING"] = True
    # Подставляем временную базу в слой данных
    monkeypatch.setattr(appmod.db, "DB_PATH", temp_db)
    monkeypatch.setattr(appmod.db, "CONN_STR", _conn_str(temp_db))
    return appmod.app.test_client()
