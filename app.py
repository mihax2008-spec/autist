# -*- coding: utf-8 -*-
"""
Веб-приложение тату-салона «Чёрная Линия».

Реализует:
  - регистрацию и авторизацию клиентов;
  - онлайн-запись на сеанс с автоматическим расчётом стоимости;
  - личный кабинет клиента со списком его записей;
  - панель администратора со всеми записями салона;
  - страницу аналитики с отчётами по данным СУБД.

Вся работа с СУБД вынесена в модуль db.py (слой доступа к данным).
"""
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from datetime import datetime

import db

app = Flask(__name__)
# Секретный ключ для подписи сессионных cookie (в учебном проекте условный)
app.secret_key = "tattoo_black_line_secret_key_123"

# Логин и пароль администратора салона (задаются условно, не в БД)
ADMIN_EMAIL = "admin@blackline.ru"
ADMIN_PASSWORD = "admin777"


@app.route('/')
def index():
    """Главная страница: витрина услуг и форма онлайн-записи."""
    if 'user_role' not in session:
        session['user_role'] = 'guest'
        session['user_name'] = 'Гость'

    services = db.get_services()
    masters = db.get_masters()
    user_bookings = []

    # Для авторизованного клиента подтягиваем только его записи
    if session.get('user_role') == 'client_auth':
        client_id = db.get_client_id_by_email(session.get('user_email', ''))
        if client_id is not None:
            user_bookings = db.get_client_bookings(client_id)

    return render_template("index.html",
                           services=services,
                           masters=masters,
                           user_bookings=user_bookings,
                           current_user=session.get('user_name'),
                           user_role=session.get('user_role'))


@app.route('/api/login', methods=['POST'])
def login_user():
    """Авторизация клиента или администратора."""
    try:
        data = request.json
        email = data.get('email', '').strip()
        password = data.get('password', '').strip()

        # Сначала проверяем администратора (данные условные, вне БД)
        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            session['user_role'] = 'admin'
            session['user_name'] = 'Администратор'
            session['user_email'] = email
            return jsonify({"status": "success", "role": "admin", "redirect": "/admin"}), 200

        # Затем ищем клиента в базе
        client = db.authenticate_client(email, password)
        if client:
            session['user_role'] = 'client_auth'
            session['user_name'] = client[1] or "Клиент"
            session['user_email'] = str(email)
            return jsonify({"status": "success", "role": "client_auth",
                            "name": session['user_name']}), 200
        return jsonify({"status": "error", "message": "Неверная почта или пароль!"}), 401
    except Exception as e:
        return jsonify({"status": "error", "message": "Ошибка базы данных."}), 500


@app.route('/admin')
def admin_panel():
    """Панель администратора: журнал записей (доступ только роли admin)."""
    if session.get('user_role') != 'admin':
        return "<script>alert('Доступ заблокирован!'); window.location.href='/';</script>", 403
    return render_template("admin.html", rows=db.get_all_bookings())


@app.route('/analytics')
def analytics_page():
    """
    Аналитическая страница: отчёты, построенные на SQL-запросах
    (агрегаты, группировки, топ-N, подзапросы).
    """
    if session.get('user_role') != 'admin':
        return "<script>alert('Доступ заблокирован!'); window.location.href='/';</script>", 403
    return render_template("analytics.html",
                           summary=db.analytics_summary(),
                           by_master=db.analytics_by_master(),
                           top_services=db.analytics_top_services(),
                           by_category=db.analytics_by_category(),
                           top_clients=db.analytics_top_clients(),
                           payments=db.analytics_payment_methods())


@app.route('/logout')
def logout():
    """Выход из аккаунта: очистка сессии."""
    session.clear()
    return redirect(url_for('index'))


@app.route('/api/register', methods=['POST'])
def register_client():
    """Регистрация нового клиента салона."""
    try:
        data = request.json
        fio = data.get('fio')
        email = data.get('email')
        password = data.get('password')
        phone = data.get('phone')
        birthday_raw = data.get('birthday')
        birthday = datetime.strptime(birthday_raw, "%Y-%m-%d").date() if birthday_raw else None

        db.register_client(fio, email, password, phone, birthday)

        session['user_role'] = 'client_auth'
        session['user_name'] = fio
        session['user_email'] = email
        return jsonify({"status": "success"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/api/book', methods=['POST'])
def add_booking():
    """Оформление записи на сеанс с расчётом суммы из цен СУБД."""
    try:
        # Запись доступна только авторизованному клиенту
        if 'user_role' not in session or session.get('user_role') == 'guest':
            return jsonify({"status": "error", "message": "Необходимо войти в аккаунт!"}), 401

        data = request.json
        session_date = datetime.strptime(data.get('sessionDate'), "%Y-%m-%d").date()
        session_time = str(data.get('sessionTime', '12:00'))
        master_id = int(data.get('masterId', 1))
        service_id = int(data.get('serviceId', 1))

        # Стоимость берём из БД по коду услуги
        prices = db.get_service_prices()
        total_sum = prices.get(service_id, 6000.0)

        client_id = db.get_client_id_by_email(session.get('user_email', ''))
        if client_id is None:
            return jsonify({"status": "error", "message": "Пользователь не найден!"}), 404

        db.create_booking(client_id, master_id, service_id, session_date,
                          session_time, total_sum, data.get('payMethod'))
        return jsonify({"status": "success",
                        "message": "Запись на сеанс успешно оформлена!"}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
