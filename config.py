# -*- coding: utf-8 -*-
"""
Настройки тату-салона «Чёрная Линия».

Значения читаются из .env (или из переменных среды), в коде секретов нет.
Образец — .env.example.
"""
import os

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Ключ для подписи сессионных cookie
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")

# Доступ администратора
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-me")


def _resolve_db_path():
    """Абсолютный путь к .mdb.

    Драйвер Access не понимает относительный путь в строке подключения,
    поэтому DB_PATH из .env достраивается до полного от каталога проекта.
    """
    raw = os.environ.get("DB_PATH", "ТатуСалон.mdb")
    return raw if os.path.isabs(raw) else os.path.join(BASE_DIR, raw)


DB_PATH = _resolve_db_path()
