import sqlite3
import logging
from datetime import datetime
import telebot
from telebot import types
import threading
import time

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Конфигурация
TOKEN = "8387454538:AAE01PM6qN9Q68WDC6LyKWBjF10kKUfjcXA"
ADMIN_IDS = [5892495438]  # Замените на ID админов
DATABASE = "osint_bot.db"

# Инициализация бота
bot = telebot.TeleBot(TOKEN)

# Инициализация БД
def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        full_name TEXT,
        registration_date TEXT,
        last_activity TEXT
    )
    ''')
    
    # Таблица персон (OSINT база)
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS persons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone TEXT UNIQUE,
        name TEXT,
        address TEXT,
        card_number TEXT,
        card_expiry TEXT,
        card_cvv TEXT,
        email TEXT,
        ip_address TEXT,
        social_links TEXT,
        notes TEXT,
        added_by INTEGER,
        added_date TEXT,
        FOREIGN KEY (added_by) REFERENCES users (user_id)
    )
    ''')
    
    # Таблица обращений в поддержку
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS support_tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT,
        status TEXT DEFAULT 'open',
        created_at TEXT,
        admin_response TEXT,
        responded_at TEXT,
        FOREIGN KEY (user_id) REFERENCES users (user_id)
    )
    ''')
    
    conn.commit()
    conn.close()

# Регистрация пользователя
def register_user(user_id, username, full_name):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    now = datetime.now().isoformat()
    cursor.execute('''
    INSERT OR IGNORE INTO users (user_id, username, full_name, registration_date, last_activity)
    VALUES (?, ?, ?, ?, ?)
    ''', (user_id, username, full_name, now, now))
    
    conn.commit()
    conn.close()

# Обновление активности
def update_activity(user_id):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('''
    UPDATE users SET last_activity = ? WHERE user_id = ?
    ''', (datetime.now().isoformat(), user_id))
    
    conn.commit()
    conn.close()

# Основное меню
def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(types.KeyboardButton("🔍 Найти человека"))
    markup.row(types.KeyboardButton("🆘 Поддержка"), types.KeyboardButton("📊 Статистика"))
    markup.row(types.KeyboardButton("ℹ️ Информация"))
    return markup

# Админ меню
def admin_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(types.KeyboardButton("➕ Добавить запись"), types.KeyboardButton("📊 Статистика"))
    markup.row(types.KeyboardButton("📢 Рассылка"), types.KeyboardButton("📨 Обращения"))
    markup.row(types.KeyboardButton("⬅️ Главное меню"))
    return markup

# Меню поиска
def search_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(types.KeyboardButton("📱 По номеру телефона"))
    markup.row(types.KeyboardButton("💳 По номеру карты"))
    markup.row(types.KeyboardButton("📧 По email"))
    markup.row(types.KeyboardButton("🏠 По адресу"))
    markup.row(types.KeyboardButton("🌐 По IP"))
    markup.row(types.KeyboardButton("⬅️ Назад"))
    return markup

# Обработчик команды /start
@bot.message_handler(commands=['start'])
def start_command(message):
    user_id = message.from_user.id
    username = message.from_user.username
    full_name = f"{message.from_user.first_name} {message.from_user.last_name or ''}"
    
    register_user(user_id, username, full_name)
    update_activity(user_id)
    
    if user_id in ADMIN_IDS:
        bot.send_message(message.chat.id, "👑 Добро пожаловать в админ-панель OSINT бота!", 
                        reply_markup=admin_menu())
    else:
        welcome_text = """
🔍 *OSINT Бот*
        
*Доступные функции:*
• Поиск информации по номеру телефона
• Поиск по номеру банковской карты
• Поиск по email и адресу
• Техническая поддержка

⚠️ *Внимание:* Бот предназначен для образовательных целей.
        """
        bot.send_message(message.chat.id, welcome_text, 
                        parse_mode='Markdown', reply_markup=main_menu())

# Обработчик текстовых сообщений
@bot.message_handler(func=lambda message: True)
def handle_message(message):
    user_id = message.from_user.id
    update_activity(user_id)
    
    if user_id in ADMIN_IDS:
        handle_admin_message(message)
    else:
        handle_user_message(message)

# Обработка сообщений от пользователей
def handle_user_message(message):
    text = message.text
    
    if text == "🔍 Найти человека":
        bot.send_message(message.chat.id, "Выберите тип поиска:", reply_markup=search_menu())
    
    elif text == "📱 По номеру телефона":
        bot.send_message(message.chat.id, "Введите номер телефона в формате +79991234567:")
        bot.register_next_step_handler(message, search_by_phone)
    
    elif text == "💳 По номеру карты":
        bot.send_message(message.chat.id, "Введите номер карты (16-19 цифр):")
        bot.register_next_step_handler(message, search_by_card)
    
    elif text == "📧 По email":
        bot.send_message(message.chat.id, "Введите email адрес:")
        bot.register_next_step_handler(message, search_by_email)
    
    elif text == "🏠 По адресу":
        bot.send_message(message.chat.id, "Введите адрес:")
        bot.register_next_step_handler(message, search_by_address)
    
    elif text == "🌐 По IP":
        bot.send_message(message.chat.id, "Введите IP адрес:")
        bot.register_next_step_handler(message, search_by_ip)
    
    elif text == "🆘 Поддержка":
        bot.send_message(message.chat.id, "Опишите вашу проблему или задайте вопрос:")
        bot.register_next_step_handler(message, create_support_ticket)
    
    elif text == "📊 Статистика":
        show_statistics(message)
    
    elif text == "ℹ️ Информация":
        info_text = """
*Информация о боте:*

🔍 *OSINT Бот* - инструмент для сбора и анализа информации.

*Функции:*
• Поиск по телефону
• Поиск по банковским картам  
• Поиск по email и адресам
• Техническая поддержка

*Важно:* Используйте бот только в законных целях.

*Разработчик:* @username
        """
        bot.send_message(message.chat.id, info_text, parse_mode='Markdown')
    
    elif text == "⬅️ Назад":
        bot.send_message(message.chat.id, "Главное меню:", reply_markup=main_menu())
    
    else:
        bot.send_message(message.chat.id, "Используйте меню для навигации", reply_markup=main_menu())

# Функции поиска
def search_by_phone(message):
    phone = message.text.strip()
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM persons WHERE phone LIKE ?', (f"%{phone}%",))
    result = cursor.fetchone()
    
    if result:
        response = format_person_info(result)
    else:
        response = "❌ Запись не найдена в базе данных"
    
    bot.send_message(message.chat.id, response, parse_mode='Markdown', reply_markup=main_menu())
    conn.close()

def search_by_card(message):
    card = message.text.strip().replace(" ", "")
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM persons WHERE card_number LIKE ?', (f"%{card}%",))
    result = cursor.fetchone()
    
    if result:
        response = format_person_info(result)
    else:
        response = "❌ Запись не найдена в базе данных"
    
    bot.send_message(message.chat.id, response, parse_mode='Markdown', reply_markup=main_menu())
    conn.close()

def search_by_email(message):
    email = message.text.strip()
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM persons WHERE email LIKE ?', (f"%{email}%",))
    result = cursor.fetchone()
    
    if result:
        response = format_person_info(result)
    else:
        response = "❌ Запись не найдена в базе данных"
    
    bot.send_message(message.chat.id, response, parse_mode='Markdown', reply_markup=main_menu())
    conn.close()

def search_by_address(message):
    address = message.text.strip()
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM persons WHERE address LIKE ?', (f"%{address}%",))
    result = cursor.fetchone()
    
    if result:
        response = format_person_info(result)
    else:
        response = "❌ Запись не найдена в базе данных"
    
    bot.send_message(message.chat.id, response, parse_mode='Markdown', reply_markup=main_menu())
    conn.close()

def search_by_ip(message):
    ip = message.text.strip()
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM persons WHERE ip_address LIKE ?', (f"%{ip}%",))
    result = cursor.fetchone()
    
    if result:
        response = format_person_info(result)
    else:
        response = "❌ Запись не найдена в базе данных"
    
    bot.send_message(message.chat.id, response, parse_mode='Markdown', reply_markup=main_menu())
    conn.close()

# Форматирование информации о человеке
def format_person_info(data):
    return f"""
*📋 Найдена информация:*

*👤 Имя:* {data[2] or 'Не указано'}
*📱 Телефон:* `{data[1] or 'Не указано'}`
*📧 Email:* {data[7] or 'Не указано'}
*🏠 Адрес:* {data[3] or 'Не указано'}

*💳 Банковская карта:*
• Номер: `{data[4] or 'Не указано'}`
• Срок: {data[5] or 'Не указано'}
• CVV: `{data[6] or 'Не указано'}`

*🌐 Сеть:*
• IP: {data[8] or 'Не указано'}
• Соц. сети: {data[9] or 'Не указано'}

*📝 Примечания:*
{data[10] or 'Нет примечаний'}

*📅 Добавлено:* {data[12]}
"""

# Создание обращения в поддержку
def create_support_ticket(message):
    user_id = message.from_user.id
    ticket_text = message.text
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('''
    INSERT INTO support_tickets (user_id, message, created_at)
    VALUES (?, ?, ?)
    ''', (user_id, ticket_text, datetime.now().isoformat()))
    
    conn.commit()
    ticket_id = cursor.lastrowid
    
    # Уведомление админам
    for admin_id in ADMIN_IDS:
        try:
            bot.send_message(admin_id, f"🆘 *Новое обращение #{ticket_id}*\n\nОт: {message.from_user.id}\n\n{ticket_text}", 
                           parse_mode='Markdown')
        except:
            pass
    
    bot.send_message(message.chat.id, "✅ Ваше обращение принято. Мы ответим в ближайшее время.", 
                    reply_markup=main_menu())
    conn.close()

# Показать статистику
def show_statistics(message):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM persons')
    persons_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM users')
    users_count = cursor.fetchone()[0]
    
    stat_text = f"""
*📊 Статистика бота:*

*👥 Пользователей:* {users_count}
*📋 Записей в базе:* {persons_count}
*🕒 Время работы:* 24/7

*Последняя активность:* {datetime.now().strftime('%H:%M:%S')}
    """
    
    bot.send_message(message.chat.id, stat_text, parse_mode='Markdown')
    conn.close()

# Обработка админских сообщений
def handle_admin_message(message):
    text = message.text
    
    if text == "➕ Добавить запись":
        bot.send_message(message.chat.id, "Введите данные в формате:\n\nТелефон: +79991234567\nИмя: Иван Иванов\nАдрес: Москва, ул. Ленина 1\nКарта: 1234 5678 9012 3456\nСрок: 12/25\nCVV: 123\nEmail: test@mail.ru\nIP: 192.168.1.1\nСоц.сети: vk.com/id1\nПримечания: ...")
        bot.register_next_step_handler(message, add_person_to_db)
    
    elif text == "📢 Рассылка":
        bot.send_message(message.chat.id, "Введите сообщение для рассылки:")
        bot.register_next_step_handler(message, send_broadcast)
    
    elif text == "📨 Обращения":
        show_support_tickets(message)
    
    elif text == "📊 Статистика":
        show_admin_statistics(message)
    
    elif text == "⬅️ Главное меню":
        bot.send_message(message.chat.id, "Админ-панель:", reply_markup=admin_menu())
    
    elif text.startswith("Ответить"):
        parts = text.split()
        if len(parts) >= 3:
            ticket_id = parts[1]
            response = " ".join(parts[2:])
            respond_to_ticket(message, ticket_id, response)
    
    else:
        bot.send_message(message.chat.id, "Админ-панель:", reply_markup=admin_menu())

# Добавление записи в БД
def add_person_to_db(message):
    try:
        data_text = message.text
        lines = data_text.split('\n')
        
        data = {}
        for line in lines:
            if ':' in line:
                key, value = line.split(':', 1)
                data[key.strip()] = value.strip()
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
        INSERT INTO persons (phone, name, address, card_number, card_expiry, card_cvv, email, ip_address, social_links, notes, added_by, added_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            data.get('Телефон', ''),
            data.get('Имя', ''),
            data.get('Адрес', ''),
            data.get('Карта', '').replace(' ', ''),
            data.get('Срок', ''),
            data.get('CVV', ''),
            data.get('Email', ''),
            data.get('IP', ''),
            data.get('Соц.сети', ''),
            data.get('Примечания', ''),
            message.from_user.id,
            datetime.now().isoformat()
        ))
        
        conn.commit()
        bot.send_message(message.chat.id, "✅ Запись успешно добавлена!", reply_markup=admin_menu())
        conn.close()
    
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {str(e)}", reply_markup=admin_menu())

# Рассылка сообщений
def send_broadcast(message):
    broadcast_text = message.text
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT user_id FROM users')
    users = cursor.fetchall()
    
    sent = 0
    failed = 0
    
    for user in users:
        try:
            bot.send_message(user[0], f"📢 *Рассылка от администратора:*\n\n{broadcast_text}", 
                           parse_mode='Markdown')
            sent += 1
        except:
            failed += 1
    
    bot.send_message(message.chat.id, f"✅ Рассылка завершена!\n\nОтправлено: {sent}\nНе удалось: {failed}", 
                    reply_markup=admin_menu())
    conn.close()

# Показать обращения в поддержку
def show_support_tickets(message):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('''
    SELECT st.id, u.user_id, u.username, st.message, st.status, st.created_at
    FROM support_tickets st
    LEFT JOIN users u ON st.user_id = u.user_id
    WHERE st.status = 'open'
    ORDER BY st.created_at DESC
    LIMIT 10
    ''')
    
    tickets = cursor.fetchall()
    
    if tickets:
        response = "*📨 Открытые обращения:*\n\n"
        for ticket in tickets:
            response += f"*#{ticket[0]}* - {ticket[2] or ticket[1]}\n"
            response += f"📅 {ticket[5]}\n"
            response += f"📝 {ticket[3][:50]}...\n"
            response += f"Ответить: `/answer {ticket[0]} текст`\n\n"
        
        bot.send_message(message.chat.id, response, parse_mode='Markdown')
    else:
        bot.send_message(message.chat.id, "✅ Нет открытых обращений", reply_markup=admin_menu())
    
    conn.close()

# Ответ на обращение
def respond_to_ticket(message, ticket_id, response_text):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT user_id FROM support_tickets WHERE id = ?', (ticket_id,))
    ticket = cursor.fetchone()
    
    if ticket:
        user_id = ticket[0]
        
        # Отправляем ответ пользователю
        try:
            bot.send_message(user_id, f"📨 *Ответ на ваше обращение #{ticket_id}:*\n\n{response_text}", 
                           parse_mode='Markdown')
            
            # Обновляем статус обращения
            cursor.execute('''
            UPDATE support_tickets 
            SET status = 'closed', admin_response = ?, responded_at = ?
            WHERE id = ?
            ''', (response_text, datetime.now().isoformat(), ticket_id))
            
            conn.commit()
            bot.send_message(message.chat.id, f"✅ Ответ отправлен пользователю {user_id}", 
                           reply_markup=admin_menu())
        
        except Exception as e:
            bot.send_message(message.chat.id, f"❌ Не удалось отправить ответ: {str(e)}")
    
    conn.close()

# Статистика для админа
def show_admin_statistics(message):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT COUNT(*) FROM persons')
    persons_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM users')
    users_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM support_tickets WHERE status = "open"')
    open_tickets = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM support_tickets WHERE status = "closed"')
    closed_tickets = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM users WHERE last_activity > datetime("now", "-1 day")')
    active_today = cursor.fetchone()[0]
    
    stat_text = f"""
*📊 Админ статистика:*

*👥 Всего пользователей:* {users_count}
*📋 Записей в OSINT базе:* {persons_count}
*🆘 Открытых обращений:* {open_tickets}
*✅ Закрытых обращений:* {closed_tickets}
*🔥 Активных за сутки:* {active_today}

*💾 Размер базы данных:* {get_db_size()} MB
*🕒 Время сервера:* {datetime.now().strftime('%H:%M:%S')}
    """
    
    bot.send_message(message.chat.id, stat_text, parse_mode='Markdown')
    conn.close()

# Получение размера БД
def get_db_size():
    import os
    if os.path.exists(DATABASE):
        return round(os.path.getsize(DATABASE) / (1024 * 1024), 2)
    return 0

# Фоновая задача для уведомлений
def background_notifications():
    while True:
        try:
            conn = sqlite3.connect(DATABASE)
            cursor = conn.cursor()
            
            # Проверка новых обращений
            cursor.execute('SELECT COUNT(*) FROM support_tickets WHERE status = "open"')
            open_tickets = cursor.fetchone()[0]
            
            if open_tickets > 0:
                for admin_id in ADMIN_IDS:
                    try:
                        bot.send_message(admin_id, f"⚠️ *Напоминание:*\n\nОткрытых обращений: {open_tickets}\nПроверьте раздел '📨 Обращения'", 
                                       parse_mode='Markdown')
                    except:
                        pass
            
            conn.close()
        
        except Exception as e:
            logger.error(f"Background task error: {e}")
        
        time.sleep(3600)  # Проверка каждый час

# Запуск фоновой задачи
def start_background_tasks():
    thread = threading.Thread(target=background_notifications, daemon=True)
    thread.start()

# Главная функция
if __name__ == "__main__":
    print("Инициализация базы данных...")
    init_db()
    
    print("Запуск фоновых задач...")
    start_background_tasks()
    
    print("Бот запущен...")
    bot.polling(none_stop=True)