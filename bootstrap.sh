#!/usr/bin/env bash
# Быстрый старт проекта «Чёрная Линия».
# Создаёт окружение, ставит зависимости, создаёт базу и печатает демо-доступ.
#
# ВНИМАНИЕ: СУБД — Microsoft Access (.mdb), нужен ODBC-драйвер
# "Microsoft Access Driver (*.mdb, *.accdb)" (входит в Windows, отдельно —
# пакет access-odbc-driver). На Linux/macOS требуется установить драйвер.
set -e

PY=${PYTHON:-python3}

echo "==> Создаю виртуальное окружение .venv"
$PY -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate

echo "==> Устанавливаю зависимости"
pip install -q -r requirements.txt

echo "==> Создаю базу данных Microsoft Access и демо-данные"
python create_db.py

echo "==> Готово. Запуск: python app.py"
echo "    Тесты:        pytest"
