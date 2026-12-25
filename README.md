<div align="center">

# 🖤 Тату-салон «Чёрная Линия»

### Онлайн-запись на сеанс татуировки (Flask + Microsoft Access)

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![MS Access](https://img.shields.io/badge/DB-Microsoft%20Access-A4373A?logo=microsoftaccess&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

</div>

---

## 📸 Скриншоты

| Витрина | Аналитика (SQL-отчёты) |
|:---:|:---:|
| ![Витрина](screenshots/01_home.png) | ![Аналитика](screenshots/02_analytics.png) |

<details>
<summary><b>Показать все слайды презентации (10)</b></summary>

| | |
|:---:|:---:|
| <img src='screenshots/slides/slide-01.png' width='340'> | <img src='screenshots/slides/slide-02.png' width='340'> |
| <img src='screenshots/slides/slide-03.png' width='340'> | <img src='screenshots/slides/slide-04.png' width='340'> |
| <img src='screenshots/slides/slide-05.png' width='340'> | <img src='screenshots/slides/slide-06.png' width='340'> |
| <img src='screenshots/slides/slide-07.png' width='340'> | <img src='screenshots/slides/slide-08.png' width='340'> |
| <img src='screenshots/slides/slide-09.png' width='340'> | <img src='screenshots/slides/slide-10.png' width='340'> |

</details>

---

## 📄 Презентация проекта

Готовая презентация о программе (10 слайдов) — [`тату салон.pdf`](тату%20салон.pdf) (PDF).
Исходник PowerPoint — `*.pptx` в корне репозитория.

---

## 📖 О проекте

Веб-приложение тату-салона: запись клиентов к мастерам на сеанс татуировки. Реализованы регистрация, онлайн-запись с автоматическим расчётом стоимости по прайсу и аналитика по данным СУБД.

Главный акцент — **база данных**: вся работа с СУБД вынесена в отдельный
слой (`db.py`), а приложение использует соединения таблиц, агрегаты,
группировки, подзапросы и топ-N выборки.

---

## 🗄️ База данных

СУБД — **Microsoft Access** (`ТатуСалон.mdb`). Таблицы связаны реальными
ограничениями `FOREIGN KEY`.

| Сущность | Ключевые атрибуты |
|---|---|
| **Клиент** | КодКлиента (PK), ФИО, Почта, Пароль, Телефон, ДатаРождения |
| **Мастер** | КодМастера (PK), ФИО, Специализация, Телефон, ГрафикРаботы, СтажЛет |
| **Услуга** | КодУслуги (PK), Название, Описание, Категория, Цена, ДлительностьМинут |
| **Запись** | НомерЗаписи (PK), КодКлиента (FK), КодМастера (FK), КодУслуги (FK), ДатаСеанса, ВремяСеанса, СуммаОплаты, СпособОплаты, СтатусЗаписи |

**Связи:**

| Связь | Тип | Пояснение |
|---|---|---|
| Клиент — Запись | 1:N | клиент делает много записей |
| Мастер — Запись | 1:N | мастер проводит много сеансов |
| Услуга — Запись | 1:N | услуга выбирается в разных записях |

---

## 🔍 SQL-запросы

В проекте используются все основные конструкции SQL:

- соединения таблиц (`INNER` / `LEFT JOIN`);
- агрегаты (`SUM`, `COUNT`, `AVG`, `MIN`, `MAX`);
- группировки (`GROUP BY` / `HAVING`);
- топ-N выборки (`TOP N`);
- подзапросы (в т.ч. коррелированные).

Все запросы вынесены в [`db.py`](db.py) (с комментариями) и продублированы
в [`queries.sql`](queries.sql). Все выборки **параметризованы (`?`)** —
защита от SQL-инъекций.

---

## 🛠 Технологии

- **Python 3** + **Flask** — веб-приложение;
- **pyodbc** — доступ к СУБД Microsoft Access;
- **Jinja2** — шаблоны;
- **HTML5 / CSS3 / Vanilla JS** — интерфейс;
- **Microsoft Access** — база данных.

---

## 🚀 Запуск

```bash
pip install -r requirements.txt
python app.py
```

Приложение откроется на `http://127.0.0.1:5001`.

### Доступы для входа

| Роль | Логин | Пароль |
|---|---|---|
| Администратор | `admin@blackline.ru` | `admin777` |
| Клиент | `wizi-banike39@mail.ru` | `222` |

### Пересоздание базы и документации

```bash
python create_db.py     # создаёт ТатуСалон.mdb с демо-данными
python build_docs.py    # генерирует диаграмму (.mdj) и документацию (.docx)
```

---

## 📂 Структура проекта

```
├── app.py                  # Flask-приложение (маршруты, роли)
├── db.py                   # слой доступа к данным (все SQL-запросы)
├── create_db.py            # создание базы данных Access
├── build_docs.py           # генерация диаграммы и документации
├── queries.sql             # демонстрационные SQL-запросы
├── requirements.txt        # зависимости
├── templates/              # HTML-шаблоны (index, admin, analytics)
├── static/                 # стили и изображения
├── docs/                   # скриншоты
├── ТатуСалон.mdb               # база данных
├── ТатуСалон.mdj         # диаграмма классов (StarUML)
└── ТатуСалон.docx        # документация по предметной области
```

---

<div align="center">

**Учебный проект.** Сделано для демонстрации работы с реляционной базой
данных в веб-приложении.

</div>
