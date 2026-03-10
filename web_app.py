from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS
from database import SessionLocal, User, Barber, Service, Schedule, Appointment
from datetime import datetime, timedelta, time
import json
from bot import notify_admins
import logging

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'
CORS(app)

# Главная страница (пользовательская часть)
@app.route('/')
def index():
    return render_template('index.html')

# Админ панель
@app.route('/admin')
def admin_panel():
    return render_template('admin.html')

# Просмотр записей пользователя
@app.route('/my-appointments')
def my_appointments():
    return render_template('appointments.html')

# API для регистрации пользователя
@app.route('/api/register', methods=['POST'])
def register_user():
    data = request.json
    telegram_id = data.get('telegram_id')
    
    db = SessionLocal()
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    
    if not user:
        user = User(
            telegram_id=telegram_id,
            full_name=data.get('full_name'),
            phone=data.get('phone'),
            email=data.get('email')
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    
    db.close()
    return jsonify({'success': True, 'user_id': user.id})

# API для получения списка мастеров
@app.route('/api/barbers', methods=['GET'])
def get_barbers():
    db = SessionLocal()
    barbers = db.query(Barber).filter_by(is_active=True).all()
    result = [{'id': b.id, 'name': b.name, 'photo': b.photo_url, 'description': b.description} for b in barbers]
    db.close()
    return jsonify(result)

# API для получения списка услуг
@app.route('/api/services', methods=['GET'])
def get_services():
    db = SessionLocal()
    services = db.query(Service).filter_by(is_active=True).all()
    result = [{'id': s.id, 'name': s.name, 'price': s.price, 'duration': s.duration, 'description': s.description} for s in services]
    db.close()
    return jsonify(result)

# API для получения доступного времени
@app.route('/api/available-times', methods=['POST'])
def get_available_times():
    data = request.json
    barber_id = data.get('barber_id')
    date_str = data.get('date')
    
    date = datetime.strptime(date_str, '%Y-%m-%d').date()
    day_of_week = date.weekday()
    
    db = SessionLocal()
    
    # Получаем расписание мастера
    schedule = db.query(Schedule).filter_by(barber_id=barber_id, day_of_week=day_of_week).first()
    
    if not schedule or not schedule.is_working:
        db.close()
        return jsonify([])
    
    # Получаем все записи на этот день
    start_datetime = datetime.combine(date, datetime.min.time())
    end_datetime = datetime.combine(date, datetime.max.time())
    
    appointments = db.query(Appointment).filter(
        Appointment.barber_id == barber_id,
        Appointment.date.between(start_datetime, end_datetime),
        Appointment.status.in_(['pending', 'confirmed'])
    ).all()
    
    # Генерируем доступные слоты
    available_times = []
    current_time = datetime.combine(date, schedule.start_time)
    end_time = datetime.combine(date, schedule.end_time)
    
    while current_time < end_time:
        # Проверяем, занято ли время
        is_available = True
        for apt in appointments:
            apt_end = apt.date + timedelta(minutes=apt.service.duration if apt.service else 30)
            if apt.date <= current_time < apt_end:
                is_available = False
                break
        
        if is_available:
            available_times.append(current_time.strftime('%H:%M'))
        
        current_time += timedelta(minutes=30)  # Интервал 30 минут
    
    db.close()
    return jsonify(available_times)

# API для создания записи
@app.route('/api/create-appointment', methods=['POST'])
def create_appointment():
    data = request.json
    telegram_id = data.get('telegram_id')
    barber_id = data.get('barber_id')
    service_id = data.get('service_id')
    date_str = data.get('date')
    time_str = data.get('time')
    
    db = SessionLocal()
    
    # Получаем пользователя
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    if not user:
        db.close()
        return jsonify({'success': False, 'error': 'User not found'}), 404
    
    # Создаем запись
    appointment_datetime = datetime.strptime(f"{date_str} {time_str}", '%Y-%m-%d %H:%M')
    
    appointment = Appointment(
        user_id=user.id,
        barber_id=barber_id,
        service_id=service_id,
        date=appointment_datetime,
        status='pending'
    )
    
    db.add(appointment)
    db.commit()
    
    # Получаем данные для уведомления
    barber = db.query(Barber).filter_by(id=barber_id).first()
    service = db.query(Service).filter_by(id=service_id).first()
    
    # Отправляем уведомление админам
    appointment_data = {
        'client_name': user.full_name,
        'client_phone': user.phone,
        'barber_name': barber.name if barber else 'Не указан',
        'service_name': service.name if service else 'Не указана',
        'date': date_str,
        'time': time_str
    }
    
    # Импортируем функцию из bot.py
    from bot import notify_admins
    notify_admins(appointment_data)
    
    db.close()
    return jsonify({'success': True, 'appointment_id': appointment.id})

# API для получения записей пользователя
@app.route('/api/user-appointments', methods=['POST'])
def get_user_appointments():
    data = request.json
    telegram_id = data.get('telegram_id')
    
    db = SessionLocal()
    user = db.query(User).filter_by(telegram_id=telegram_id).first()
    
    if not user:
        db.close()
        return jsonify([])
    
    appointments = db.query(Appointment).filter_by(user_id=user.id).order_by(Appointment.date.desc()).all()
    
    result = []
    for apt in appointments:
        barber = db.query(Barber).filter_by(id=apt.barber_id).first()
        service = db.query(Service).filter_by(id=apt.service_id).first()
        
        result.append({
            'id': apt.id,
            'date': apt.date.strftime('%d.%m.%Y'),
            'time': apt.date.strftime('%H:%M'),
            'barber': barber.name if barber else 'Не указан',
            'service': service.name if service else 'Не указана',
            'price': service.price if service else 0,
            'status': apt.status
        })
    
    db.close()
    return jsonify(result)

# API для отмены записи
@app.route('/api/cancel-appointment', methods=['POST'])
def cancel_appointment():
    data = request.json
    appointment_id = data.get('appointment_id')
    
    db = SessionLocal()
    appointment = db.query(Appointment).filter_by(id=appointment_id).first()
    
    if appointment and appointment.status != 'cancelled':
        appointment.status = 'cancelled'
        db.commit()
        db.close()
        return jsonify({'success': True})
    
    db.close()
    return jsonify({'success': False, 'error': 'Appointment not found or already cancelled'}), 404

# API для админов - добавление мастера
@app.route('/api/admin/add-barber', methods=['POST'])
def add_barber():
    data = request.json
    db = SessionLocal()
    
    barber = Barber(
        name=data.get('name'),
        photo_url=data.get('photo_url'),
        description=data.get('description')
    )
    
    db.add(barber)
    db.commit()
    
    # Добавляем расписание по умолчанию (пн-пт 9:00-20:00)
    for day in range(5):  # пн-пт
        schedule = Schedule(
            barber_id=barber.id,
            day_of_week=day,
            start_time=time(9, 0),
            end_time=time(20, 0),
            is_working=True
        )
        db.add(schedule)
    
    # Сб (9:00-18:00)
    schedule_sat = Schedule(
        barber_id=barber.id,
        day_of_week=5,
        start_time=time(9, 0),
        end_time=time(18, 0),
        is_working=True
    )
    db.add(schedule_sat)
    
    # Вс - выходной
    schedule_sun = Schedule(
        barber_id=barber.id,
        day_of_week=6,
        start_time=time(9, 0),
        end_time=time(18, 0),
        is_working=False
    )
    db.add(schedule_sun)
    
    db.commit()
    db.close()
    
    return jsonify({'success': True, 'barber_id': barber.id})

# API для админов - добавление услуги
@app.route('/api/admin/add-service', methods=['POST'])
def add_service():
    data = request.json
    db = SessionLocal()
    
    service = Service(
        name=data.get('name'),
        price=data.get('price'),
        duration=data.get('duration'),
        description=data.get('description')
    )
    
    db.add(service)
    db.commit()
    db.close()
    
    return jsonify({'success': True, 'service_id': service.id})

# API для админов - обновление расписания
@app.route('/api/admin/update-schedule', methods=['POST'])
def update_schedule():
    data = request.json
    barber_id = data.get('barber_id')
    schedules = data.get('schedules')
    
    db = SessionLocal()
    
    # Удаляем старое расписание
    db.query(Schedule).filter_by(barber_id=barber_id).delete()
    
    # Добавляем новое
    for sch in schedules:
        schedule = Schedule(
            barber_id=barber_id,
            day_of_week=sch['day_of_week'],
            start_time=datetime.strptime(sch['start_time'], '%H:%M').time(),
            end_time=datetime.strptime(sch['end_time'], '%H:%M').time(),
            is_working=sch['is_working']
        )
        db.add(schedule)
    
    db.commit()
    db.close()
    
    return jsonify({'success': True})

# API для админов - получение всех записей
@app.route('/api/admin/appointments', methods=['GET'])
def get_all_appointments():
    db = SessionLocal()
    appointments = db.query(Appointment).order_by(Appointment.date.desc()).all()
    
    result = []
    for apt in appointments:
        user = db.query(User).filter_by(id=apt.user_id).first()
        barber = db.query(Barber).filter_by(id=apt.barber_id).first()
        service = db.query(Service).filter_by(id=apt.service_id).first()
        
        result.append({
            'id': apt.id,
            'client': user.full_name if user else 'Неизвестно',
            'phone': user.phone if user else '',
            'date': apt.date.strftime('%d.%m.%Y'),
            'time': apt.date.strftime('%H:%M'),
            'barber': barber.name if barber else 'Не указан',
            'service': service.name if service else 'Не указана',
            'price': service.price if service else 0,
            'status': apt.status
        })
    
    db.close()
    return jsonify(result)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)