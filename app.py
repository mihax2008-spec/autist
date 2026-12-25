# -*- coding: utf-8 -*-
"""
Веб-приложение тату-салона «Чёрная Линия».

Страницы: главная с записью, личный кабинет клиента, панель администратора и
аналитика. Работа с базой — только через db.py.
"""
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from datetime import datetime

import config
import db

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

ADMIN_EMAIL = config.ADMIN_EMAIL
ADMIN_PASSWORD = config.ADMIN_PASSWORD


@app.route('/')
def index():
    """Главная: витрина услуг и форма записи."""
    if 'user_role' not in session:
        session['user_role'] = 'guest'
        session['user_name'] = 'Гость'

    services = db.get_services()
    masters = db.get_masters()
    user_bookings = []

    # Авторизованному клиенту показываем только его записи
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
    """Вход клиента или администратора."""
    try:
        data = request.json
        email = data.get('email', '').strip()
        password = data.get('password', '').strip()

        # Админ проверяется по данным из .env, а не в базе
        if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
            session['user_role'] = 'admin'
            session['user_name'] = 'Администратор'
            session['user_email'] = email
            return jsonify({"status": "success", "role": "admin", "redirect": "/admin"}), 200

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
    """Панель администратора с журналом записей."""
    if session.get('user_role') != 'admin':
        return "<script>alert('Доступ заблокирован!'); window.location.href='/';</script>", 403
    return render_template("admin.html", rows=db.get_all_bookings())


@app.route('/analytics')
def analytics_page():
    """Страница аналитики: отчёты из db.py."""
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
    """Выход: очистка сессии."""
    session.clear()
    return redirect(url_for('index'))


@app.route('/api/register', methods=['POST'])
def register_client():
    """Регистрация клиента."""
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
    """Оформление записи, сумма берётся из цен в базе."""
    try:
        # Записываться может только вошедший клиент
        if 'user_role' not in session or session.get('user_role') == 'guest':
            return jsonify({"status": "error", "message": "Необходимо войти в аккаунт!"}), 401

        data = request.json
        session_date = datetime.strptime(data.get('sessionDate'), "%Y-%m-%d").date()
        session_time = str(data.get('sessionTime', '12:00'))
        master_id = int(data.get('masterId', 1))
        service_id = int(data.get('serviceId', 1))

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
