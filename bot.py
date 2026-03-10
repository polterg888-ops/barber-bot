import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
import config
from database import SessionLocal, User, Barber, Service, Schedule, Appointment, init_db
from datetime import datetime, timedelta
import threading
import logging

logging.basicConfig(level=logging.INFO)
bot = telebot.TeleBot(config.BOT_TOKEN)

# Инициализация базы данных
init_db()

# Обработчик команды /start
@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    db = SessionLocal()
    
    # Проверяем, зарегистрирован ли пользователь
    user = db.query(User).filter_by(telegram_id=user_id).first()
    db.close()
    
    if user and user.is_admin:
        text = "👋 Добро пожаловать в админ-панель!"
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("📊 Открыть админ-панель", web_app=WebAppInfo(url=f"{config.WEB_APP_URL}/admin")))
    else:
        text = "👋 Добро пожаловать! Запишитесь на стрижку через наше мини-приложение."
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("✂️ Записаться на стрижку", web_app=WebAppInfo(url=config.WEB_APP_URL)))
    
    bot.send_message(message.chat.id, text, reply_markup=markup)

# Обработчик для админов
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    user_id = message.from_user.id
    db = SessionLocal()
    user = db.query(User).filter_by(telegram_id=user_id).first()
    db.close()
    
    if user and user.is_admin:
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("📊 Открыть админ-панель", web_app=WebAppInfo(url=f"{config.WEB_APP_URL}/admin")))
        bot.send_message(message.chat.id, "Админ-панель:", reply_markup=markup)
    else:
        bot.send_message(message.chat.id, "У вас нет доступа к админ-панели.")

# Обработчик для отправки уведомлений админам
def notify_admins(appointment_data):
    db = SessionLocal()
    admins = db.query(User).filter_by(is_admin=True).all()
    db.close()
    
    for admin in admins:
        try:
            text = f"🔔 Новая запись!\n\n"
            text += f"Клиент: {appointment_data['client_name']}\n"
            text += f"Телефон: {appointment_data['client_phone']}\n"
            text += f"Мастер: {appointment_data['barber_name']}\n"
            text += f"Услуга: {appointment_data['service_name']}\n"
            text += f"Дата: {appointment_data['date']}\n"
            text += f"Время: {appointment_data['time']}"
            
            bot.send_message(admin.telegram_id, text)
        except Exception as e:
            logging.error(f"Error notifying admin {admin.telegram_id}: {e}")

# Запуск бота в отдельном потоке
def run_bot():
    bot.infinity_polling()

if __name__ == '__main__':
    bot_thread = threading.Thread(target=run_bot)
    bot_thread.start()
    
    # Запуск Flask приложения будет здесь
    from web_app import app
    app.run(host='0.0.0.0', port=5000)