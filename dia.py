import logging
import asyncio
import json
import os
import threading
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from datetime import datetime, timedelta

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Загружаем переменные окружения из .env файла
try:
    from dotenv import load_dotenv  # type: ignore
    load_dotenv()
except ImportError:
    logger.warning("python-dotenv не установлен. Установите: pip install python-dotenv")
    logger.warning("Переменные окружения будут загружаться из системных переменных")
# Ваш Telegram ID (загружается из .env файла)
YOUR_TELEGRAM_ID = int(os.getenv('TELEGRAM_ID', '632564458'))  # Замените это на ваш Telegram ID
# Хранилище уникальных пользователей с временными метками
unique_users_daily = {}
unique_users_weekly = {}
# Переменная для отслеживания состояния бота
bot_online = True  # Измените на False, чтобы имитировать, что бот не в сети
# Память привычной ХЕ на пользователя
user_habitual_he = {}
# Память о принятии пользовательского соглашения
user_agreement_accepted = {}

# Персистентный список пользователей, взаимодействовавших с ботом
USERS_FILE = "users.json"
known_user_ids = set()

# Статистика использования
user_stats = {}  # {user_id: {"username": str, "messages_count": int, "last_activity": datetime}}

# Словарь состояний пользователей
USER_STATES_FILE = "user_states.json"
user_states = {}  # {user_id: {"step": str, ...}}

# Файлы для сохранения данных пользователей
USER_AGREEMENT_FILE = "user_agreement.json"
USER_HABITUAL_HE_FILE = "user_habitual_he.json"

def load_known_users():
    try:
        if os.path.exists(USERS_FILE):
            with open(USERS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    for uid in data:
                        try:
                            known_user_ids.add(int(uid))
                        except Exception:
                            pass
    except Exception as e:
        logger.error(f"Не удалось загрузить список пользователей: {e}")

def save_known_users():
    try:
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(list(known_user_ids)), f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Не удалось сохранить список пользователей: {e}")

def register_user_id(user_id: int):
    try:
        if user_id not in known_user_ids:
            known_user_ids.add(int(user_id))
            save_known_users()
    except Exception as e:
        logger.error(f"Ошибка регистрации пользователя {user_id}: {e}")

def load_user_states():
    """Загружает состояния пользователей из файла"""
    global user_states
    try:
        if os.path.exists(USER_STATES_FILE):
            with open(USER_STATES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Преобразуем ключи из строк в int
                user_states = {int(k): v for k, v in data.items()}
                logger.info(f"Загружено состояний пользователей: {len(user_states)}")
        else:
            user_states = {}
    except Exception as e:
        logger.error(f"Не удалось загрузить состояния пользователей: {e}")
        user_states = {}

def load_user_agreement():
    """Загружает информацию о принятии соглашения пользователями"""
    global user_agreement_accepted
    try:
        if os.path.exists(USER_AGREEMENT_FILE):
            with open(USER_AGREEMENT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Преобразуем ключи из строк в int и значения в bool
                user_agreement_accepted = {int(k): bool(v) for k, v in data.items()}
                logger.info(f"Загружено соглашений пользователей: {len(user_agreement_accepted)}")
        else:
            user_agreement_accepted = {}
    except Exception as e:
        logger.error(f"Не удалось загрузить соглашения пользователей: {e}")
        user_agreement_accepted = {}

def save_user_agreement():
    """Сохраняет информацию о принятии соглашения пользователями"""
    try:
        with open(USER_AGREEMENT_FILE, "w", encoding="utf-8") as f:
            # Преобразуем ключи из int в строки для JSON
            data = {str(k): v for k, v in user_agreement_accepted.items()}
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Не удалось сохранить соглашения пользователей: {e}")

def load_user_habitual_he():
    """Загружает привычные ХЕ пользователей"""
    global user_habitual_he
    try:
        if os.path.exists(USER_HABITUAL_HE_FILE):
            with open(USER_HABITUAL_HE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                # Преобразуем ключи из строк в int и значения в float
                user_habitual_he = {int(k): float(v) for k, v in data.items()}
                logger.info(f"Загружено привычных ХЕ пользователей: {len(user_habitual_he)}")
        else:
            user_habitual_he = {}
    except Exception as e:
        logger.error(f"Не удалось загрузить привычные ХЕ пользователей: {e}")
        user_habitual_he = {}

def save_user_habitual_he():
    """Сохраняет привычные ХЕ пользователей"""
    try:
        with open(USER_HABITUAL_HE_FILE, "w", encoding="utf-8") as f:
            # Преобразуем ключи из int в строки для JSON
            data = {str(k): v for k, v in user_habitual_he.items()}
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Не удалось сохранить привычные ХЕ пользователей: {e}")

def save_user_states():
    """Сохраняет состояния пользователей в файл"""
    try:
        with open(USER_STATES_FILE, "w", encoding="utf-8") as f:
            # Преобразуем ключи из int в строки для JSON
            data = {str(k): v for k, v in user_states.items()}
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"Не удалось сохранить состояния пользователей: {e}")

def update_user_state(user_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Обновляет состояние пользователя на основе context.user_data"""
    try:
        # Сохраняем step и другие важные данные из context.user_data
        state = {
            "step": context.user_data.get('step'),
            "habitual_he": context.user_data.get('habitual_he'),
            "total_he": context.user_data.get('total_he'),
            "carbs_per_100g": context.user_data.get('carbs_per_100g'),
            "last_update_time": context.user_data.get('last_update_time').isoformat() if context.user_data.get('last_update_time') else None,
            "interval_minutes": context.user_data.get('interval_minutes', 5),  # По умолчанию 5 минут
            "products_history": context.user_data.get('products_history', [])  # История добавленных продуктов
        }
        user_states[user_id] = state
        save_user_states()
    except Exception as e:
        logger.error(f"Ошибка обновления состояния пользователя {user_id}: {e}")

def load_user_state_to_context(user_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Загружает состояние пользователя из файла в context.user_data"""
    try:
        if user_id in user_states:
            state = user_states[user_id]
            # Восстанавливаем step (может быть None)
            if 'step' in state:
                context.user_data['step'] = state['step']
            # Восстанавливаем другие данные
            if state.get('habitual_he') is not None:
                context.user_data['habitual_he'] = state['habitual_he']
                # Также обновляем глобальный словарь user_habitual_he
                user_habitual_he[user_id] = state['habitual_he']
            if state.get('total_he') is not None:
                context.user_data['total_he'] = state['total_he']
            if state.get('carbs_per_100g') is not None:
                context.user_data['carbs_per_100g'] = state['carbs_per_100g']
            if state.get('last_update_time'):
                try:
                    context.user_data['last_update_time'] = datetime.fromisoformat(state['last_update_time'])
                except:
                    context.user_data['last_update_time'] = datetime.now()
            # Восстанавливаем интервал (по умолчанию 5 минут)
            context.user_data['interval_minutes'] = state.get('interval_minutes', 5)
            # Восстанавливаем историю продуктов
            context.user_data['products_history'] = state.get('products_history', [])
            logger.info(f"Загружено состояние для пользователя {user_id}: step={state.get('step')}")
            return True
        else:
            # Для новых пользователей устанавливаем интервал по умолчанию
            context.user_data['interval_minutes'] = 5
            # Пробуем загрузить привычную ХЕ из отдельного файла, если есть
            if user_id in user_habitual_he:
                context.user_data['habitual_he'] = user_habitual_he[user_id]
        return False
    except Exception as e:
        logger.error(f"Ошибка загрузки состояния пользователя {user_id}: {e}")
        # Устанавливаем интервал по умолчанию в случае ошибки
        context.user_data['interval_minutes'] = 5
        return False

def update_user_stats(user_id: int, username: str = None):
    """Обновляет статистику пользователя"""
    try:
        if user_id not in user_stats:
            user_stats[user_id] = {
                "username": username or f"user_{user_id}",
                "messages_count": 0,
                "last_activity": datetime.now()
            }
        else:
            user_stats[user_id]["messages_count"] += 1
            user_stats[user_id]["last_activity"] = datetime.now()
            if username and username != f"user_{user_id}":
                user_stats[user_id]["username"] = username
    except Exception as e:
        logger.error(f"Ошибка обновления статистики пользователя {user_id}: {e}")

def get_session_stats() -> str:
    """Возвращает статистику текущей сессии"""
    if not user_stats:
        return "Статистика пуста - пользователи не взаимодействовали с ботом."
    
    # Сортируем по количеству сообщений (по убыванию)
    sorted_stats = sorted(user_stats.items(), key=lambda x: x[1]["messages_count"], reverse=True)
    
    stats_text = "📊 СТАТИСТИКА СЕССИИ:\n\n"
    total_messages = sum(stat["messages_count"] for stat in user_stats.values())
    total_users = len(user_stats)
    
    stats_text += f"👥 Всего пользователей: {total_users}\n"
    stats_text += f"💬 Всего сообщений: {total_messages}\n\n"
    
    stats_text += "🏆 ТОП ПОЛЬЗОВАТЕЛЕЙ:\n"
    for i, (user_id, stat) in enumerate(sorted_stats[:10], 1):  # Топ 10
        username = stat["username"]
        messages = stat["messages_count"]
        last_activity = stat["last_activity"].strftime("%H:%M:%S")
        stats_text += f"{i}. @{username} - {messages} сообщений (последняя активность: {last_activity})\n"
    
    if len(sorted_stats) > 10:
        stats_text += f"\n... и еще {len(sorted_stats) - 10} пользователей"
    
    return stats_text

def get_daily_stats() -> str:
    """Возвращает статистику за последние 24 часа"""
    now = datetime.now()
    yesterday = now - timedelta(days=1)
    
    # Фильтруем пользователей, которые были активны за последние 24 часа
    daily_active_users = {}
    for user_id, stat in user_stats.items():
        if stat["last_activity"] >= yesterday:
            daily_active_users[user_id] = stat
    
    if not daily_active_users:
        return "📊 СТАТИСТИКА ЗА СУТКИ:\n\nНет активности за последние 24 часа."
    
    # Сортируем по количеству сообщений (по убыванию)
    sorted_stats = sorted(daily_active_users.items(), key=lambda x: x[1]["messages_count"], reverse=True)
    
    stats_text = "📊 СТАТИСТИКА ЗА СУТКИ:\n\n"
    total_messages = sum(stat["messages_count"] for stat in daily_active_users.values())
    total_users = len(daily_active_users)
    
    stats_text += f"👥 Активных пользователей: {total_users}\n"
    stats_text += f"💬 Всего сообщений: {total_messages}\n"
    stats_text += f"📅 Период: {yesterday.strftime('%d.%m.%Y %H:%M')} - {now.strftime('%d.%m.%Y %H:%M')}\n\n"
    
    stats_text += "🏆 ТОП АКТИВНЫХ ПОЛЬЗОВАТЕЛЕЙ:\n"
    for i, (user_id, stat) in enumerate(sorted_stats[:10], 1):  # Топ 10
        username = stat["username"]
        messages = stat["messages_count"]
        last_activity = stat["last_activity"].strftime("%H:%M:%S")
        stats_text += f"{i}. @{username} - {messages} сообщений (последняя активность: {last_activity})\n"
    
    if len(sorted_stats) > 10:
        stats_text += f"\n... и еще {len(sorted_stats) - 10} пользователей"
    
    return stats_text


def _run_manager_api():
    """Запуск HTTP API для управления ботом (вызывается в отдельном потоке)."""
    try:
        from flask import Flask, request, jsonify
    except ImportError:
        logger.warning("Flask не установлен. API управления недоступен. Установите: pip install flask")
        return
    app = Flask(__name__)
    api_key = os.getenv("MANAGER_API_KEY", "").strip()
    port = int(os.getenv("MANAGER_API_PORT", "8765"))

    def _check_auth():
        if not api_key:
            return True
        return request.headers.get("X-API-Key") == api_key or request.args.get("api_key") == api_key

    @app.route("/api/status", methods=["GET"])
    def api_status():
        if not _check_auth():
            return jsonify({"error": "Unauthorized"}), 401
        return jsonify({
            "bot_online": bot_online,
            "time": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
        })

    @app.route("/api/bot_on", methods=["POST"])
    def api_bot_on():
        global bot_online
        if not _check_auth():
            return jsonify({"error": "Unauthorized"}), 401
        bot_online = True
        logger.info("API: бот включен через API управления")
        return jsonify({"ok": True, "bot_online": True})

    @app.route("/api/bot_off", methods=["POST"])
    def api_bot_off():
        global bot_online
        if not _check_auth():
            return jsonify({"error": "Unauthorized"}), 401
        reason = request.json.get("reason", "Управление через API") if request.is_json else "Управление через API"
        bot_online = False
        logger.info(f"API: бот выключен через API управления. Причина: {reason}")
        return jsonify({"ok": True, "bot_online": False})

    @app.route("/api/stats", methods=["GET"])
    def api_stats():
        if not _check_auth():
            return jsonify({"error": "Unauthorized"}), 401
        return jsonify({
            "session": get_session_stats(),
            "daily": get_daily_stats(),
        })

    try:
        app.run(host="0.0.0.0", port=port, threaded=True, use_reloader=False)
    except Exception as e:
        logger.error(f"Ошибка API управления: {e}")


async def broadcast_message(bot, text: str):
    """Рассылка сообщения всем известным пользователям и администратору при необходимости."""
    # Делаем копию на момент рассылки
    recipients = list(known_user_ids)
    # Гарантируем уведомление администратору
    if YOUR_TELEGRAM_ID not in known_user_ids:
        recipients.append(YOUR_TELEGRAM_ID)
    for uid in recipients:
        try:
            await bot.send_message(chat_id=uid, text=text)
        except Exception as e:
            # Пользователь мог заблокировать бота / удалил чат — пропускаем
            logger.warning(f"Не удалось отправить сообщение пользователю {uid}: {e}")
# Функция для расчёта хлебных единиц
def calculate_he(carbs_per_100g, total_weight, habitual_he):
    return (carbs_per_100g * total_weight / 100) / habitual_he

def get_keyboard_for_step(step: str, context: ContextTypes.DEFAULT_TYPE) -> ReplyKeyboardMarkup:
    """Возвращает тематическую клавиатуру для текущего шага"""
    keyboard = []
    
    if step is None:
        # Начальный экран - только кнопка "Начать"
        keyboard = [[KeyboardButton("Начать")]]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    
    elif step == 'habitual_he':
        # Выбор привычной ХЕ
        keyboard = [
            [KeyboardButton("10"), KeyboardButton("12"), KeyboardButton("15")],
            [KeyboardButton("Другое"), KeyboardButton("Отмена")],
            [KeyboardButton("Настройки ⚙️")]
        ]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'habitual_he_manual':
        # Ввод ХЕ вручную - только отмена
        keyboard = [[KeyboardButton("Отмена")]]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'carbs':
        # Ввод углеводов - можно изменить ХЕ или зайти в настройки
        keyboard = [[KeyboardButton("Изменить ХЕ")], [KeyboardButton("Настройки ⚙️")]]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'weight':
        # Ввод веса - без кнопок (пользователь вводит число)
        return ReplyKeyboardMarkup([[]], one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'next_product':
        # Вопрос о следующем продукте
        keyboard = [[KeyboardButton("Да✅"), KeyboardButton("Нет❌")]]
        products_history = context.user_data.get('products_history', [])
        if len(products_history) > 0:
            keyboard.append([KeyboardButton("Удалить продукт ❌"), KeyboardButton("Изменить продукт ✏️")])
        keyboard.append([KeyboardButton("Предложения по улучшению")])
        keyboard.append([KeyboardButton("Настройки ⚙️")])
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'suggestion':
        # Предложение по улучшению - только возврат к расчету
        keyboard = [[KeyboardButton("Вернуться к расчету")]]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    
    elif step == 'return_to_calculation':
        # Ожидание возврата - только кнопка возврата
        keyboard = [[KeyboardButton("Вернуться к расчету")]]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    
    elif step == 'delete_product':
        # Удаление продукта - список продуктов, отмена, настройки
        products_history = context.user_data.get('products_history', [])
        keyboard = []
        for i, product in enumerate(products_history, 1):
            keyboard.append([KeyboardButton(f"Удалить {i}")])
        keyboard.append([KeyboardButton("Отмена")])
        keyboard.append([KeyboardButton("Настройки ⚙️")])
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'edit_product':
        # Редактирование продукта - список продуктов, отмена, настройки
        products_history = context.user_data.get('products_history', [])
        keyboard = []
        for i, product in enumerate(products_history, 1):
            keyboard.append([KeyboardButton(f"Изменить {i}")])
        keyboard.append([KeyboardButton("Отмена")])
        keyboard.append([KeyboardButton("Настройки ⚙️")])
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'edit_product_params':
        # Выбор параметра для редактирования - только отмена
        keyboard = [
            [KeyboardButton("Изменить углеводы")],
            [KeyboardButton("Изменить вес")],
            [KeyboardButton("Изменить оба параметра")],
            [KeyboardButton("Отмена")]
        ]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    elif step in ['edit_product_carbs', 'edit_product_weight']:
        # Ввод новых значений - без кнопок (пользователь вводит число)
        return ReplyKeyboardMarkup([[]], one_time_keyboard=False, resize_keyboard=True)
    
    elif step == 'settings_interval':
        # Настройка интервала - кнопки интервалов и назад
        keyboard = [
            [KeyboardButton("5 минут"), KeyboardButton("6 минут"), KeyboardButton("7 минут")],
            [KeyboardButton("8 минут"), KeyboardButton("9 минут"), KeyboardButton("10 минут")],
            [KeyboardButton("11 минут"), KeyboardButton("12 минут"), KeyboardButton("13 минут")],
            [KeyboardButton("14 минут"), KeyboardButton("15 минут")],
            [KeyboardButton("Назад")]
        ]
        return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
    
    # По умолчанию - минимальная клавиатура
    keyboard = [[KeyboardButton("Настройки ⚙️")]]
    return ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)

# Функция для отправки уведомлений о статусе бота
async def send_bot_status_notification(bot, status, reason=""):
    """Отправляет уведомление о статусе бота администратору"""
    try:
        current_time = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
        if status == "online":
            message = f"🤖 Бот включен и работает!\n⏰ Время: {current_time}"
        elif status == "offline":
            message = f"🔴 Бот выключен!\n⏰ Время: {current_time}"
            if reason:
                message += f"\n📝 Причина: {reason}"
        elif status == "working":
            message = f"✅ Бот работает нормально\n⏰ Время: {current_time}"
        
        await broadcast_message(bot, message)
        logger.info(f"Отправлено уведомление о статусе всем пользователям: {status}")
    except Exception as e:
        logger.error(f"Ошибка при отправке уведомления о статусе: {e}")

# Функция для периодических уведомлений о работе бота
async def periodic_status_check(context: ContextTypes.DEFAULT_TYPE):
    """Отправляет периодические уведомления о том, что бот работает"""
    global bot_online
    if bot_online:
        await send_bot_status_notification(context.bot, "working")
# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global bot_online, user_agreement_accepted
    # Регистрируем пользователя
    if update.effective_user and update.effective_user.id:
        register_user_id(update.effective_user.id)
        update_user_stats(update.effective_user.id, update.effective_user.username)
    if not bot_online:
        await update.message.reply_text('🔴 Бот временно не работает. Ожидайте уведомления о возобновлении работы.')
        return
    
    user_id = update.effective_user.id
    
    # Загружаем состояние пользователя из файла, если оно есть
    has_state = load_user_state_to_context(user_id, context)
    
    # Если у пользователя есть сохраненное состояние, используем его
    if has_state and context.user_data.get('step'):
        # Пользователь уже в процессе работы, продолжаем с сохраненного шага
        saved_he = context.user_data.get('habitual_he') or user_habitual_he.get(user_id)
        if saved_he is not None:
            context.user_data['step'] = 'carbs'
            reply_markup = get_keyboard_for_step('carbs', context)
            await update.message.reply_text(f"Добро пожаловать обратно! Ваша привычная ХЕ: {float(saved_he):.0f}. Введите количество углеводов на 100 грамм продукта.", reply_markup=reply_markup)
            logger.info('Восстановлено состояние пользователя, продолжаем с шага carbs.')
            context.user_data['step'] = 'carbs'
            update_user_state(user_id, context)
            return
    
    # Проверяем, принял ли пользователь соглашение ранее
    if user_agreement_accepted.get(user_id, False):
        # Пользователь уже принял соглашение, сразу переходим к выбору ХЕ
        saved_he = context.user_data.get('habitual_he') or user_habitual_he.get(user_id)
        context.user_data['total_he'] = 0
        context.user_data['products_history'] = []
        context.user_data['last_update_time'] = datetime.now()
        
        if saved_he is not None:
            context.user_data['habitual_he'] = float(saved_he)
            context.user_data['step'] = 'carbs'
            reply_markup = get_keyboard_for_step('carbs', context)
            await update.message.reply_text(f"Добро пожаловать! Ваша привычная ХЕ: {float(saved_he):.0f}. Введите количество углеводов на 100 грамм продукта.", reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Используем сохранённую привычную ХЕ.')
            context.user_data['step'] = 'carbs'
            update_user_state(user_id, context)
            return
        else:
            # Показать кнопки выбора 10–15
            context.user_data['step'] = 'habitual_he'
            reply_markup = get_keyboard_for_step('habitual_he', context)
            await update.message.reply_text('Добро пожаловать! Выберите привычное количество углеводов на 1 ХЕ (10–15) или нажмите "Другое".', reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Кнопки выбора привычной ХЕ 10–15.')
            context.user_data['step'] = 'habitual_he'
            update_user_state(user_id, context)
            return
    
    # Только для новых пользователей - показываем соглашение
    # Кнопка "Начать" для новых пользователей
    reply_markup = get_keyboard_for_step(None, context)
    
    # Текст пользовательского соглашения
    user_agreement = (
        "Пользовательское соглашение:\n"
        "1. Вы соглашаетесь предоставлять точную и достоверную информацию о количестве углеводов и весе продукта.\n"
        "2. Бот не несёт ответственности за точность, полноту или актуальность предоставленных рекомендаций.\n"
        "3. Бот не является медицинским или диетологическим инструментом и не заменяет консультацию специалиста. Использование бота осуществляется на ваш страх и риск.\n"
        "4. Мы не несем ответственности за любые последствия, влияющие на ваше здоровье, связанные с использованием бота, включая, но не ограничиваясь, ошибками в расчетах или неправильным применением полученной информации.\n"
        "5. Вы можете прекратить использование бота в любой момент.\n"
        "Нажмите 'Начать', чтобы согласиться и начать использование бота."
    )
    
    await update.message.reply_text(user_agreement, reply_markup=reply_markup)
    logger.info('Отправлено сообщение: Пользовательское соглашение.')
# Обработка текстовых сообщений
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global unique_users_daily, unique_users_weekly, bot_online, user_agreement_accepted
    # Регистрируем пользователя
    if update.effective_user and update.effective_user.id:
        register_user_id(update.effective_user.id)
        update_user_stats(update.effective_user.id, update.effective_user.username)
    
    user_id = update.effective_user.id
    
    # Загружаем состояние пользователя из файла, если оно есть
    load_user_state_to_context(user_id, context)
    
    # Если пользователь уже принял соглашение ранее, но не имеет активного состояния,
    # восстанавливаем его в рабочее состояние
    if user_agreement_accepted.get(user_id, False) and not context.user_data.get('step'):
        saved_he = context.user_data.get('habitual_he') or user_habitual_he.get(user_id)
        if saved_he is not None:
            context.user_data['habitual_he'] = float(saved_he)
            context.user_data['step'] = 'carbs'
            context.user_data['total_he'] = 0
            context.user_data['products_history'] = []
            context.user_data['last_update_time'] = datetime.now()
            reply_markup = get_keyboard_for_step('carbs', context)
            await update.message.reply_text(f"Добро пожаловать обратно! Ваша привычная ХЕ: {float(saved_he):.0f}. Введите количество углеводов на 100 грамм продукта.", reply_markup=reply_markup)
            update_user_state(user_id, context)
            logger.info(f'Восстановлено состояние для пользователя {user_id} без /start')
    
    step = context.user_data.get('step')
    logger.info(f"Received message: {update.message.text} from {update.effective_user.username}")
    now = datetime.now()
    text = update.message.text
    
    # Добавляем пользователя в уникальные пользователи с временной меткой
    unique_users_daily[user_id] = now
    unique_users_weekly[user_id] = now
    
    if not bot_online:
        await update.message.reply_text('🔴 Бот временно не работает. Ожидайте уведомления о возобновлении работы.')
        return
    
    # Обработка нажатия на кнопку "Настройки ⚙️"
    if text == "Настройки ⚙️":
        # Сохраняем текущий шаг для возврата
        current_step = context.user_data.get('step', 'carbs')
        context.user_data['prev_step'] = current_step
        # Показываем текущий интервал
        current_interval = context.user_data.get('interval_minutes', 5)
        context.user_data['step'] = 'settings_interval'
        reply_markup = get_keyboard_for_step('settings_interval', context)
        await update.message.reply_text(f'⚙️ Настройки\n\nТекущий интервал для расчета продуктов: {current_interval} минут\n\nВыберите новый интервал (от 5 до 15 минут):', reply_markup=reply_markup)
        update_user_state(user_id, context)
        return
    
    # Обработка выбора интервала в настройках
    if step == 'settings_interval':
        if text == "Назад":
            # Возвращаемся к предыдущему шагу
            prev_step = context.user_data.get('prev_step', 'carbs')
            context.user_data['step'] = prev_step
            update_user_state(user_id, context)
            # Восстанавливаем клавиатуру в зависимости от шага
            reply_markup = get_keyboard_for_step(prev_step, context)
            if prev_step == 'carbs':
                await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
            elif prev_step == 'next_product':
                await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
            elif prev_step == 'habitual_he':
                await update.message.reply_text('Выберите привычное количество углеводов на 1 ХЕ (10–15) или нажмите "Другое".', reply_markup=reply_markup)
            elif prev_step == 'delete_product':
                products_history = context.user_data.get('products_history', [])
                if not products_history:
                    context.user_data['step'] = 'next_product'
                    reply_markup = get_keyboard_for_step('next_product', context)
                    await update.message.reply_text('Нет добавленных продуктов. Хотите добавить следующий продукт?', reply_markup=reply_markup)
                else:
                    products_text = "📋 Выберите продукт для удаления:\n\n"
                    for i, product in enumerate(products_history, 1):
                        carbs = product.get('carbs_per_100g', 0)
                        weight = product.get('weight', 0)
                        he = product.get('he', 0)
                        products_text += f"{i}. Углеводы: {carbs:.1f}г/100г, Вес: {weight:.0f}г, ХЕ: {he:.2f}\n"
                    await update.message.reply_text(products_text, reply_markup=reply_markup)
            elif prev_step == 'edit_product':
                products_history = context.user_data.get('products_history', [])
                if not products_history:
                    context.user_data['step'] = 'next_product'
                    reply_markup = get_keyboard_for_step('next_product', context)
                    await update.message.reply_text('Нет добавленных продуктов. Хотите добавить следующий продукт?', reply_markup=reply_markup)
                else:
                    products_text = "✏️ Выберите продукт для изменения:\n\n"
                    for i, product in enumerate(products_history, 1):
                        carbs = product.get('carbs_per_100g', 0)
                        weight = product.get('weight', 0)
                        he = product.get('he', 0)
                        products_text += f"{i}. Углеводы: {carbs:.1f}г/100г, Вес: {weight:.0f}г, ХЕ: {he:.2f}\n"
                    await update.message.reply_text(products_text, reply_markup=reply_markup)
            else:
                await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
            return
        
        # Парсим выбранный интервал
        try:
            # Извлекаем число из текста (например, "5 минут" -> 5)
            interval = int(text.split()[0])
            if 5 <= interval <= 15:
                context.user_data['interval_minutes'] = interval
                update_user_state(user_id, context)
                await update.message.reply_text(f'✅ Интервал успешно изменен на {interval} минут!')
                # Возвращаемся к предыдущему шагу
                prev_step = context.user_data.get('prev_step', 'carbs')
                context.user_data['step'] = prev_step
                update_user_state(user_id, context)
                # Восстанавливаем клавиатуру
                reply_markup = get_keyboard_for_step(prev_step, context)
                if prev_step == 'carbs':
                    await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
                elif prev_step == 'next_product':
                    await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
                elif prev_step == 'habitual_he':
                    await update.message.reply_text('Выберите привычное количество углеводов на 1 ХЕ (10–15) или нажмите "Другое".', reply_markup=reply_markup)
                elif prev_step == 'delete_product':
                    products_history = context.user_data.get('products_history', [])
                    if not products_history:
                        context.user_data['step'] = 'next_product'
                        reply_markup = get_keyboard_for_step('next_product', context)
                        await update.message.reply_text('Нет добавленных продуктов. Хотите добавить следующий продукт?', reply_markup=reply_markup)
                    else:
                        products_text = "📋 Выберите продукт для удаления:\n\n"
                        for i, product in enumerate(products_history, 1):
                            carbs = product.get('carbs_per_100g', 0)
                            weight = product.get('weight', 0)
                            he = product.get('he', 0)
                            products_text += f"{i}. Углеводы: {carbs:.1f}г/100г, Вес: {weight:.0f}г, ХЕ: {he:.2f}\n"
                        await update.message.reply_text(products_text, reply_markup=reply_markup)
                elif prev_step == 'edit_product':
                    products_history = context.user_data.get('products_history', [])
                    if not products_history:
                        context.user_data['step'] = 'next_product'
                        reply_markup = get_keyboard_for_step('next_product', context)
                        await update.message.reply_text('Нет добавленных продуктов. Хотите добавить следующий продукт?', reply_markup=reply_markup)
                    else:
                        products_text = "✏️ Выберите продукт для изменения:\n\n"
                        for i, product in enumerate(products_history, 1):
                            carbs = product.get('carbs_per_100g', 0)
                            weight = product.get('weight', 0)
                            he = product.get('he', 0)
                            products_text += f"{i}. Углеводы: {carbs:.1f}г/100г, Вес: {weight:.0f}г, ХЕ: {he:.2f}\n"
                        await update.message.reply_text(products_text, reply_markup=reply_markup)
                else:
                    await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
            else:
                await update.message.reply_text('Пожалуйста, выберите интервал от 5 до 15 минут.')
        except (ValueError, IndexError):
            await update.message.reply_text('Пожалуйста, выберите интервал из предложенных вариантов.')
        return
    
    # Проверяем, нажата ли кнопка "Начать"
    if text == "Начать":
        # Сохраняем принятие пользовательского соглашения
        user_agreement_accepted[user_id] = True
        save_user_agreement()  # Сохраняем в файл
        
        # Берём сохранённую ХЕ, если есть
        saved_he = context.user_data.get('habitual_he') or user_habitual_he.get(user_id)
        context.user_data['total_he'] = 0
        context.user_data['products_history'] = []
        context.user_data['last_update_time'] = now
        if saved_he is not None:
            context.user_data['habitual_he'] = float(saved_he)
            context.user_data['step'] = 'carbs'
            reply_markup = get_keyboard_for_step('carbs', context)
            await update.message.reply_text(f"Спасибо! Ваша привычная ХЕ: {float(saved_he):.0f}. Введите количество углеводов на 100 грамм продукта.", reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Используем сохранённую привычную ХЕ.')
            context.user_data['step'] = 'carbs'
            update_user_state(user_id, context)
            return
        else:
            # Показать кнопки выбора 10–15
            keyboard = [
                [KeyboardButton("10"), KeyboardButton("12"), KeyboardButton("15")],
                [KeyboardButton("Другое"), KeyboardButton("Отмена")],
                [KeyboardButton("Настройки ⚙️")]
            ]
            reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
            await update.message.reply_text('Спасибо! Выберите привычное количество углеводов на 1 ХЕ (10–15) или нажмите "Другое".', reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Кнопки выбора привычной ХЕ 10–15.')
            context.user_data['step'] = 'habitual_he'
            update_user_state(user_id, context)
            return
    
    # Обработка ввода привычной ХЕ
    if step == 'habitual_he':
        if text == 'Отмена':
            reply_markup = get_keyboard_for_step(None, context)
            await update.message.reply_text('Действие отменено. Нажмите "Начать" чтобы начать заново.', reply_markup=reply_markup)
            context.user_data['step'] = None
            update_user_state(user_id, context)
            return
        if text == 'Другое':
            keyboard = [
                [KeyboardButton("10"), KeyboardButton("12"), KeyboardButton("15")],
                [KeyboardButton("Отмена")]
            ]
            reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
            await update.message.reply_text('Выберите привычное количество углеводов на 1 ХЕ:', reply_markup=reply_markup)
            context.user_data['step'] = 'habitual_he_manual'
            update_user_state(user_id, context)
            return
        # Попытка выбрать из кнопок 10–15 либо ввести числом
        try:
            habitual_he = float(text)
            if 10 <= habitual_he <= 15:
                context.user_data['habitual_he'] = habitual_he
                user_habitual_he[user_id] = habitual_he
                save_user_habitual_he()  # Сохраняем в файл
                context.user_data['step'] = 'carbs'
                reply_markup = get_keyboard_for_step('carbs', context)
                await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
                logger.info('Отправлено сообщение: Введите количество углеводов на 100 грамм продукта.')
                update_user_state(user_id, context)
                return
            else:
                reply_markup = get_keyboard_for_step('habitual_he', context)
                await update.message.reply_text('Пожалуйста, выберите значение из предложенных (10, 12, 15).', reply_markup=reply_markup)
                logger.info('Отправлено сообщение: Пожалуйста, выберите значение из предложенных.')
                return
        except ValueError:
            await update.message.reply_text('Пожалуйста, выберите кнопку 10–15 или введите число.')
            logger.info('Отправлено сообщение: Пожалуйста, выберите кнопку 10–15 или введите число.')
            return

    if step == 'habitual_he_manual':
        if text == 'Отмена':
            context.user_data['step'] = 'habitual_he'
            reply_markup = get_keyboard_for_step('habitual_he', context)
            await update.message.reply_text('Выберите привычное количество углеводов на 1 ХЕ (10–15) или нажмите "Другое".', reply_markup=reply_markup)
            context.user_data['step'] = 'habitual_he'
            update_user_state(user_id, context)
            return
        
        try:
            habitual_he = float(text)
            if habitual_he in [10, 12, 15]:
                context.user_data['habitual_he'] = habitual_he
                user_habitual_he[user_id] = habitual_he
                save_user_habitual_he()  # Сохраняем в файл
                context.user_data['step'] = 'carbs'
                reply_markup = get_keyboard_for_step('carbs', context)
                await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
                update_user_state(user_id, context)
                return
            else:
                reply_markup = get_keyboard_for_step('habitual_he_manual', context)
                await update.message.reply_text('Пожалуйста, выберите одно из предложенных значений: 10, 12 или 15.', reply_markup=reply_markup)
                return
        except ValueError:
            reply_markup = get_keyboard_for_step('habitual_he_manual', context)
            await update.message.reply_text('Пожалуйста, выберите значение из кнопок (10, 12 или 15).', reply_markup=reply_markup)
            return
    
    # Обработка ввода углеводов
    if step == 'carbs':
        # Возможность сменить ХЕ
        if text == 'Изменить ХЕ':
            keyboard = [
                [KeyboardButton("10"), KeyboardButton("12"), KeyboardButton("15")],
                [KeyboardButton("Другое"), KeyboardButton("Отмена")],
                [KeyboardButton("Настройки ⚙️")]
            ]
            reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
            await update.message.reply_text('Выберите новое значение ХЕ (10–15) или нажмите "Другое".', reply_markup=reply_markup)
            context.user_data['step'] = 'habitual_he'
            update_user_state(user_id, context)
            return
        try:
            carbs_per_100g = float(text)
            if carbs_per_100g > 100:
                await update.message.reply_text('Пожалуйста, введите число не более 100.')
                logger.info('Отправлено сообщение: Пожалуйста, введите число не более 100.')
                return
            
            await update.message.reply_text('Теперь введите общий вес продукта в граммах.')
            logger.info('Отправлено сообщение: Теперь введите общий вес продукта в граммах.')
            context.user_data['carbs_per_100g'] = carbs_per_100g
            context.user_data['step'] = 'weight'  # Переходим к следующему шагу
            update_user_state(user_id, context)
        except ValueError:
            await update.message.reply_text('Пожалуйста, введите число.')
            logger.info('Отправлено сообщение: Пожалуйста, введите число.')
    
    # Обработка ввода веса
    elif step == 'weight':
        try:
            total_weight = float(text)
            carbs_per_100g = context.user_data.get('carbs_per_100g')
            habitual_he = context.user_data.get('habitual_he')
            total_he = context.user_data.get('total_he', 0)
            last_update_time = context.user_data.get('last_update_time', now)
            
            # Проверка, прошло ли больше установленного интервала с последнего обновления
            interval_minutes = context.user_data.get('interval_minutes', 5)
            if now - last_update_time > timedelta(minutes=interval_minutes):
                total_he = 0  # Сбрасываем сумму, если прошло больше установленного интервала
                context.user_data['products_history'] = []  # Очищаем историю продуктов
            
            # Инициализируем историю продуктов, если её нет
            if 'products_history' not in context.user_data:
                context.user_data['products_history'] = []
            
            if carbs_per_100g is not None and habitual_he is not None:
                he = calculate_he(carbs_per_100g, total_weight, habitual_he)
                total_he += he
                context.user_data['total_he'] = total_he
                context.user_data['last_update_time'] = now  # Обновляем время последнего обновления
                
                # Сохраняем продукт в историю
                product_info = {
                    'carbs_per_100g': carbs_per_100g,
                    'weight': total_weight,
                    'he': he,
                    'timestamp': now.isoformat()
                }
                context.user_data['products_history'].append(product_info)
                
                response_message = (f'Количество хлебных единиц для этого продукта: {he:.2f}\n'
                                    f'Общее количество ХЕ: {total_he:.2f}')
                await update.message.reply_text(response_message)
                logger.info(f'Отправлено сообщение: {response_message}')
                
                # Кнопки "Да" и "Нет", добавляем "Удалить продукт" и "Изменить продукт" если есть продукты
                context.user_data['step'] = 'next_product'
                reply_markup = get_keyboard_for_step('next_product', context)
                await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
                logger.info('Отправлено сообщение: Хотите добавить следующий продукт?')
                context.user_data['step'] = 'next_product'
                update_user_state(user_id, context)
            else:
                await update.message.reply_text('Сначала введите количество углеводов на 100 грамм.')
                logger.info('Отправлено сообщение: Сначала введите количество углеводов на 100 грамм.')
        except ValueError:
            await update.message.reply_text('Пожалуйста, введите число.')
            logger.info('Отправлено сообщение: Пожалуйста, введите число.')
    
    # Обработка ответа на предложение добавить следующий продукт
    elif step == 'next_product':
        if update.message.text == "Да✅":
            context.user_data['step'] = 'carbs'
            reply_markup = get_keyboard_for_step('carbs', context)
            await update.message.reply_text('Введите количество углеводов на 100 грамм нового продукта.', reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Введите количество углеводов на 100 грамм нового продукта.')
            update_user_state(user_id, context)
        elif update.message.text == "Нет❌":
            context.user_data['step'] = None
            reply_markup = get_keyboard_for_step(None, context)
            await update.message.reply_text('Спасибо за использование бота! Вы можете начать заново, нажав "Начать".', reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Спасибо за использование бота! Вы можете начать заново, нажав "Начать".')
            context.user_data['step'] = None  # Сбрасываем шаг
            update_user_state(user_id, context)
        elif update.message.text == "Удалить продукт ❌":
            # Показываем список продуктов для удаления
            products_history = context.user_data.get('products_history', [])
            if not products_history:
                await update.message.reply_text('Нет добавленных продуктов для удаления.')
                # Возвращаемся к меню
                reply_markup = get_keyboard_for_step('next_product', context)
                await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
                return
            
            # Формируем список продуктов для выбора
            products_text = "📋 Выберите продукт для удаления:\n\n"
            for i, product in enumerate(products_history, 1):
                carbs = product.get('carbs_per_100g', 0)
                weight = product.get('weight', 0)
                he = product.get('he', 0)
                products_text += f"{i}. Углеводы: {carbs:.1f}г/100г, Вес: {weight:.0f}г, ХЕ: {he:.2f}\n"
            
            context.user_data['step'] = 'delete_product'
            reply_markup = get_keyboard_for_step('delete_product', context)
            await update.message.reply_text(products_text, reply_markup=reply_markup)
            context.user_data['step'] = 'delete_product'
            update_user_state(user_id, context)
        elif update.message.text == "Изменить продукт ✏️":
            # Показываем список продуктов для изменения
            products_history = context.user_data.get('products_history', [])
            if not products_history:
                await update.message.reply_text('Нет добавленных продуктов для изменения.')
                # Возвращаемся к меню
                keyboard = [
                    [KeyboardButton("Да✅"), KeyboardButton("Нет❌")],
                    [KeyboardButton("Предложения по улучшению")],
                    [KeyboardButton("Настройки ⚙️")]
                ]
                reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
                await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
                return
            
            # Формируем список продуктов для выбора
            products_text = "✏️ Выберите продукт для изменения:\n\n"
            for i, product in enumerate(products_history, 1):
                carbs = product.get('carbs_per_100g', 0)
                weight = product.get('weight', 0)
                he = product.get('he', 0)
                products_text += f"{i}. Углеводы: {carbs:.1f}г/100г, Вес: {weight:.0f}г, ХЕ: {he:.2f}\n"
            
            context.user_data['step'] = 'edit_product'
            reply_markup = get_keyboard_for_step('edit_product', context)
            await update.message.reply_text(products_text, reply_markup=reply_markup)
            context.user_data['step'] = 'edit_product'
            update_user_state(user_id, context)
        elif update.message.text == "Предложения по улучшению":
            context.user_data['step'] = 'suggestion'
            reply_markup = get_keyboard_for_step('suggestion', context)
            await update.message.reply_text('Пожалуйста, напишите ваши предложения по улучшению бота.', reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Пожалуйста, напишите ваши предложения по улучшению бота.')
            update_user_state(user_id, context)
    
    # Обработка предложений по улучшению
    elif step == 'suggestion':
        # Проверяем, что это не кнопка "Вернуться к расчету"
        if update.message.text == "Вернуться к расчету":
            context.user_data['step'] = 'carbs'
            reply_markup = get_keyboard_for_step('carbs', context)
            await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
            logger.info('Отправлено сообщение: Введите количество углеводов на 100 грамм продукта.')
            context.user_data['step'] = 'carbs'  # Устанавливаем шаг на ввод углеводов
            context.user_data['total_he'] = 0  # Сбрасываем общий показатель ХЕ
            context.user_data['products_history'] = []  # Очищаем историю продуктов
            update_user_state(user_id, context)
            return
        
        # Отправляем только реальные предложения
        await context.bot.send_message(chat_id=YOUR_TELEGRAM_ID, text=f'Предложение по улучшению: {update.message.text}')
        context.user_data['step'] = 'return_to_calculation'
        reply_markup = get_keyboard_for_step('return_to_calculation', context)
        await update.message.reply_text('Ваше предложение отправлено! Спасибо!', reply_markup=reply_markup)
        logger.info('Отправлено сообщение: Ваше предложение отправлено! Спасибо!')
        context.user_data['step'] = 'return_to_calculation'  # Устанавливаем шаг ожидания кнопки
        update_user_state(user_id, context)
        return
    
    # Обработка удаления продукта
    elif step == 'delete_product':
        if text == "Настройки ⚙️":
            # Сохраняем текущий шаг для возврата
            context.user_data['prev_step'] = 'delete_product'
            # Показываем текущий интервал
            current_interval = context.user_data.get('interval_minutes', 5)
            keyboard = [
                [KeyboardButton("5 минут"), KeyboardButton("6 минут"), KeyboardButton("7 минут")],
                [KeyboardButton("8 минут"), KeyboardButton("9 минут"), KeyboardButton("10 минут")],
                [KeyboardButton("11 минут"), KeyboardButton("12 минут"), KeyboardButton("13 минут")],
                [KeyboardButton("14 минут"), KeyboardButton("15 минут")],
                [KeyboardButton("Назад")]
            ]
            reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
            await update.message.reply_text(f'⚙️ Настройки\n\nТекущий интервал для расчета продуктов: {current_interval} минут\n\nВыберите новый интервал (от 5 до 15 минут):', reply_markup=reply_markup)
            context.user_data['step'] = 'settings_interval'
            update_user_state(user_id, context)
            return
        
        if text == "Отмена":
            # Возвращаемся к меню выбора следующего продукта
            context.user_data['step'] = 'next_product'
            reply_markup = get_keyboard_for_step('next_product', context)
            await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
            update_user_state(user_id, context)
            return
        
        # Пытаемся извлечь номер продукта из текста "Удалить N"
        try:
            if text.startswith("Удалить "):
                product_num = int(text.split()[1])
                products_history = context.user_data.get('products_history', [])
                
                if 1 <= product_num <= len(products_history):
                    # Удаляем продукт из истории
                    deleted_product = products_history.pop(product_num - 1)
                    deleted_he = deleted_product.get('he', 0)
                    
                    # Пересчитываем общее количество ХЕ
                    total_he = context.user_data.get('total_he', 0)
                    total_he -= deleted_he
                    if total_he < 0:
                        total_he = 0
                    context.user_data['total_he'] = total_he
                    
                    await update.message.reply_text(
                        f'✅ Продукт удален!\n'
                        f'Удалено ХЕ: {deleted_he:.2f}\n'
                        f'Общее количество ХЕ: {total_he:.2f}'
                    )
                    
                    # Возвращаемся к меню выбора следующего продукта
                    context.user_data['step'] = 'next_product'
                    reply_markup = get_keyboard_for_step('next_product', context)
                    await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
                    update_user_state(user_id, context)
                else:
                    await update.message.reply_text('Неверный номер продукта. Пожалуйста, выберите продукт из списка.')
            else:
                await update.message.reply_text('Пожалуйста, выберите продукт из списка или нажмите "Отмена".')
        except (ValueError, IndexError):
            await update.message.reply_text('Пожалуйста, выберите продукт из списка или нажмите "Отмена".')
    
    # Обработка редактирования продукта
    elif step == 'edit_product':
        if text == "Настройки ⚙️":
            # Сохраняем текущий шаг для возврата
            context.user_data['prev_step'] = 'edit_product'
            # Показываем текущий интервал
            current_interval = context.user_data.get('interval_minutes', 5)
            keyboard = [
                [KeyboardButton("5 минут"), KeyboardButton("6 минут"), KeyboardButton("7 минут")],
                [KeyboardButton("8 минут"), KeyboardButton("9 минут"), KeyboardButton("10 минут")],
                [KeyboardButton("11 минут"), KeyboardButton("12 минут"), KeyboardButton("13 минут")],
                [KeyboardButton("14 минут"), KeyboardButton("15 минут")],
                [KeyboardButton("Назад")]
            ]
            reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
            await update.message.reply_text(f'⚙️ Настройки\n\nТекущий интервал для расчета продуктов: {current_interval} минут\n\nВыберите новый интервал (от 5 до 15 минут):', reply_markup=reply_markup)
            context.user_data['step'] = 'settings_interval'
            update_user_state(user_id, context)
            return
        
        if text == "Отмена":
            # Возвращаемся к меню выбора следующего продукта
            context.user_data['step'] = 'next_product'
            reply_markup = get_keyboard_for_step('next_product', context)
            await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
            update_user_state(user_id, context)
            return
        
        # Пытаемся извлечь номер продукта из текста "Изменить N"
        try:
            if text.startswith("Изменить "):
                product_num = int(text.split()[1])
                products_history = context.user_data.get('products_history', [])
                
                if 1 <= product_num <= len(products_history):
                    # Сохраняем номер продукта для редактирования
                    context.user_data['editing_product_index'] = product_num - 1
                    product = products_history[product_num - 1]
                    current_carbs = product.get('carbs_per_100g', 0)
                    current_weight = product.get('weight', 0)
                    
                    # Показываем меню выбора параметра для изменения
                    context.user_data['step'] = 'edit_product_params'
                    reply_markup = get_keyboard_for_step('edit_product_params', context)
                    await update.message.reply_text(
                        f'✏️ Текущие параметры продукта:\n'
                        f'Углеводы: {current_carbs:.1f}г/100г\n'
                        f'Вес: {current_weight:.0f}г\n\n'
                        f'Что вы хотите изменить?',
                        reply_markup=reply_markup
                    )
                    context.user_data['step'] = 'edit_product_params'
                    update_user_state(user_id, context)
                else:
                    await update.message.reply_text('Неверный номер продукта. Пожалуйста, выберите продукт из списка.')
            else:
                await update.message.reply_text('Пожалуйста, выберите продукт из списка или нажмите "Отмена".')
        except (ValueError, IndexError):
            await update.message.reply_text('Пожалуйста, выберите продукт из списка или нажмите "Отмена".')
    
    # Обработка изменения параметров продукта
    elif step == 'edit_product_params':
        if text == "Отмена":
            # Возвращаемся к списку продуктов для редактирования
            products_history = context.user_data.get('products_history', [])
            products_text = "✏️ Выберите продукт для изменения:\n\n"
            for i, product in enumerate(products_history, 1):
                carbs = product.get('carbs_per_100g', 0)
                weight = product.get('weight', 0)
                he = product.get('he', 0)
                products_text += f"{i}. Углеводы: {carbs:.1f}г/100г, Вес: {weight:.0f}г, ХЕ: {he:.2f}\n"
            
            context.user_data['step'] = 'edit_product'
            reply_markup = get_keyboard_for_step('edit_product', context)
            await update.message.reply_text(products_text, reply_markup=reply_markup)
            update_user_state(user_id, context)
            return
        
        products_history = context.user_data.get('products_history', [])
        product_index = context.user_data.get('editing_product_index')
        
        if product_index is None or product_index >= len(products_history):
            await update.message.reply_text('Ошибка: продукт не найден. Начните заново.')
            context.user_data['step'] = 'next_product'
            update_user_state(user_id, context)
            return
        
        product = products_history[product_index]
        old_he = product.get('he', 0)
        habitual_he = context.user_data.get('habitual_he')
        
        if text == "Изменить углеводы":
            await update.message.reply_text(f'Введите новое количество углеводов на 100 грамм (текущее: {product.get("carbs_per_100g", 0):.1f}г/100г):')
            context.user_data['edit_mode'] = 'carbs'
            context.user_data['step'] = 'edit_product_carbs'
            update_user_state(user_id, context)
        elif text == "Изменить вес":
            await update.message.reply_text(f'Введите новый вес продукта в граммах (текущий: {product.get("weight", 0):.0f}г):')
            context.user_data['edit_mode'] = 'weight'
            context.user_data['step'] = 'edit_product_weight'
            update_user_state(user_id, context)
        elif text == "Изменить оба параметра":
            await update.message.reply_text(f'Введите новое количество углеводов на 100 грамм (текущее: {product.get("carbs_per_100g", 0):.1f}г/100г):')
            context.user_data['edit_mode'] = 'both'
            context.user_data['step'] = 'edit_product_carbs'
            update_user_state(user_id, context)
        else:
            await update.message.reply_text('Пожалуйста, выберите параметр для изменения или нажмите "Отмена".')
    
    # Обработка ввода новых углеводов
    elif step == 'edit_product_carbs':
        try:
            new_carbs = float(text)
            if new_carbs < 0 or new_carbs > 100:
                await update.message.reply_text('Пожалуйста, введите число от 0 до 100.')
                return
            
            products_history = context.user_data.get('products_history', [])
            product_index = context.user_data.get('editing_product_index')
            product = products_history[product_index]
            edit_mode = context.user_data.get('edit_mode', 'carbs')
            
            # Обновляем углеводы
            product['carbs_per_100g'] = new_carbs
            
            if edit_mode == 'both':
                # Если меняем оба параметра, запрашиваем вес
                await update.message.reply_text(f'Введите новый вес продукта в граммах (текущий: {product.get("weight", 0):.0f}г):')
                context.user_data['step'] = 'edit_product_weight'
                update_user_state(user_id, context)
            else:
                # Если меняем только углеводы, пересчитываем ХЕ
                habitual_he = context.user_data.get('habitual_he')
                if habitual_he:
                    weight = product.get('weight', 0)
                    new_he = calculate_he(new_carbs, weight, habitual_he)
                    old_he = product.get('he', 0)
                    product['he'] = new_he
                    
                    # Пересчитываем общее количество ХЕ
                    total_he = context.user_data.get('total_he', 0)
                    total_he = total_he - old_he + new_he
                    if total_he < 0:
                        total_he = 0
                    context.user_data['total_he'] = total_he
                    
                    await update.message.reply_text(
                        f'✅ Параметры продукта обновлены!\n'
                        f'Новые углеводы: {new_carbs:.1f}г/100г\n'
                        f'Вес: {weight:.0f}г\n'
                        f'ХЕ: {old_he:.2f} → {new_he:.2f}\n'
                        f'Общее количество ХЕ: {total_he:.2f}'
                    )
                    
                    # Возвращаемся к меню
                    keyboard = [
                        [KeyboardButton("Да✅"), KeyboardButton("Нет❌")]
                    ]
                    if len(products_history) > 0:
                        keyboard.append([KeyboardButton("Удалить продукт ❌"), KeyboardButton("Изменить продукт ✏️")])
                    keyboard.append([KeyboardButton("Предложения по улучшению")])
                    keyboard.append([KeyboardButton("Настройки ⚙️")])
                    reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
                    await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
                    context.user_data['step'] = 'next_product'
                    context.user_data.pop('editing_product_index', None)
                    context.user_data.pop('edit_mode', None)
                    update_user_state(user_id, context)
        except ValueError:
            await update.message.reply_text('Пожалуйста, введите число.')
    
    # Обработка ввода нового веса
    elif step == 'edit_product_weight':
        try:
            new_weight = float(text)
            if new_weight < 0:
                await update.message.reply_text('Пожалуйста, введите положительное число.')
                return
            
            products_history = context.user_data.get('products_history', [])
            product_index = context.user_data.get('editing_product_index')
            product = products_history[product_index]
            edit_mode = context.user_data.get('edit_mode', 'weight')
            
            # Обновляем вес
            old_weight = product.get('weight', 0)
            product['weight'] = new_weight
            
            # Пересчитываем ХЕ
            habitual_he = context.user_data.get('habitual_he')
            if habitual_he:
                carbs = product.get('carbs_per_100g', 0)
                new_he = calculate_he(carbs, new_weight, habitual_he)
                old_he = product.get('he', 0)
                product['he'] = new_he
                
                # Пересчитываем общее количество ХЕ
                total_he = context.user_data.get('total_he', 0)
                total_he = total_he - old_he + new_he
                if total_he < 0:
                    total_he = 0
                context.user_data['total_he'] = total_he
                
                await update.message.reply_text(
                    f'✅ Параметры продукта обновлены!\n'
                    f'Углеводы: {carbs:.1f}г/100г\n'
                    f'Новый вес: {old_weight:.0f}г → {new_weight:.0f}г\n'
                    f'ХЕ: {old_he:.2f} → {new_he:.2f}\n'
                    f'Общее количество ХЕ: {total_he:.2f}'
                )
                
                # Возвращаемся к меню
                keyboard = [
                    [KeyboardButton("Да✅"), KeyboardButton("Нет❌")]
                ]
                if len(products_history) > 0:
                    keyboard.append([KeyboardButton("Удалить продукт ❌"), KeyboardButton("Изменить продукт ✏️")])
                keyboard.append([KeyboardButton("Предложения по улучшению")])
                keyboard.append([KeyboardButton("Настройки ⚙️")])
                reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=False, resize_keyboard=True)
                await update.message.reply_text('Хотите добавить следующий продукт?', reply_markup=reply_markup)
                context.user_data['step'] = 'next_product'
                context.user_data.pop('editing_product_index', None)
                context.user_data.pop('edit_mode', None)
                update_user_state(user_id, context)
        except ValueError:
            await update.message.reply_text('Пожалуйста, введите число.')
    
    # Обработка нажатия кнопки "Вернуться к расчету" после отправки предложения
    elif step == 'return_to_calculation' and update.message.text == "Вернуться к расчету":
        context.user_data['step'] = 'carbs'
        reply_markup = get_keyboard_for_step('carbs', context)
        await update.message.reply_text('Введите количество углеводов на 100 грамм продукта.', reply_markup=reply_markup)
        logger.info('Отправлено сообщение: Введите количество углеводов на 100 грамм продукта.')
        context.user_data['step'] = 'carbs'  # Устанавливаем шаг на ввод углеводов
        context.user_data['total_he'] = 0  # Сбрасываем общий показатель ХЕ
        context.user_data['products_history'] = []  # Очищаем историю продуктов
        update_user_state(user_id, context)
# Команда для включения бота (только для администратора)
async def bot_on(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global bot_online
    user_id = update.effective_user.id
    
    # Проверяем, что команду отправляет администратор
    if user_id != YOUR_TELEGRAM_ID:
        await update.message.reply_text("У вас нет прав для выполнения этой команды.")
        return
    
    if bot_online:
        await update.message.reply_text("Бот уже включен!")
        return
    
    bot_online = True
    await send_bot_status_notification(context.bot, "online")
    await update.message.reply_text("✅ Бот включен!")

# Команда для выключения бота (только для администратора)
async def bot_off(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global bot_online
    user_id = update.effective_user.id
    
    # Проверяем, что команду отправляет администратор
    if user_id != YOUR_TELEGRAM_ID:
        await update.message.reply_text("У вас нет прав для выполнения этой команды.")
        return
    
    if not bot_online:
        await update.message.reply_text("Бот уже выключен!")
        return
    
    # Получаем причину выключения из аргументов команды
    reason = " ".join(context.args) if context.args else "Техническое обслуживание"
    
    bot_online = False
    await send_bot_status_notification(context.bot, "offline", reason)
    await update.message.reply_text(f"🔴 Бот выключен! Причина: {reason}")

# Команда для проверки статуса бота
async def bot_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global bot_online
    user_id = update.effective_user.id
    
    # Проверяем, что команду отправляет администратор
    if user_id != YOUR_TELEGRAM_ID:
        await update.message.reply_text("У вас нет прав для выполнения этой команды.")
        return
    
    status_text = "🟢 Включен и работает" if bot_online else "🔴 Выключен"
    current_time = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    
    await update.message.reply_text(f"📊 Статус бота: {status_text}\n⏰ Время проверки: {current_time}")

# Команда для просмотра статистики
async def bot_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    
    # Проверяем, что команду отправляет администратор
    if user_id != YOUR_TELEGRAM_ID:
        await update.message.reply_text("У вас нет прав для выполнения этой команды.")
        return
    
    stats = get_session_stats()
    await update.message.reply_text(stats)

# Пересылка сообщений в чат с ботом
async def sand_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    bot_chat_id = YOUR_TELEGRAM_ID  # id чата с ботом
    group_id_str = os.getenv('GROUP_ID')
    # Регистрируем пользователя
    if update.effective_user and update.effective_user.id:
        register_user_id(update.effective_user.id)
        update_user_stats(update.effective_user.id, update.effective_user.username)
    
    # Проверяем наличие GROUP_ID перед пересылкой
    if group_id_str and update.message.chat.id != bot_chat_id:
        try:
            group_id = int(group_id_str)
            await context.bot.forward_message(bot_chat_id, group_id, update.message.message_id)
        except (ValueError, TypeError) as e:
            logger.warning(f"Ошибка при пересылке сообщения: {e}")
def main() -> None:
    # Загружаем токен бота из переменной окружения
    bot_token = os.getenv('BOT_TOKEN', '8187647117:AAFkOQA_Jil1Qigj33V8hgVjuralOuCknnM')
    if not bot_token:
        logger.error("BOT_TOKEN не найден в переменных окружения! Проверьте файл .env")
        return
    application = ApplicationBuilder().token(bot_token).build()
    
    # Добавляем обработчики команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("bot_on", bot_on))
    application.add_handler(CommandHandler("bot_off", bot_off))
    application.add_handler(CommandHandler("bot_status", bot_status))
    application.add_handler(CommandHandler("bot_stats", bot_stats))
    
    # Добавляем обработчики сообщений
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, sand_message))
    
    # Фоновые задачи: периодические уведомления и статистика
    background_tasks = {"status_task": None, "stats_task": None}

    async def post_init(application):
        # Уведомление о запуске
        await send_bot_status_notification(application.bot, "online")
        
        # Запуск фоновой задачи для периодических уведомлений (каждые 6 часов)
        async def periodic_status_worker():
            try:
                # Первое уведомление через 60 секунд, затем каждые 6 часов
                await asyncio.sleep(60)
                while True:
                    await periodic_status_check(type("Ctx", (), {"bot": application.bot})())
                    await asyncio.sleep(21600)  # 6 часов
            except asyncio.CancelledError:
                pass
            except Exception as e:
                logger.error(f"Ошибка в периодических уведомлениях: {e}")

        # Запуск фоновой задачи для отправки статистики за сутки (каждый день в 00:00)
        async def daily_stats_worker():
            try:
                # Вычисляем время до следующей полночи
                now = datetime.now()
                next_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
                seconds_until_midnight = (next_midnight - now).total_seconds()
                
                # Ждем до полуночи
                await asyncio.sleep(seconds_until_midnight)
                
                while True:
                    try:
                        # Отправляем статистику за сутки
                        daily_stats = get_daily_stats()
                        await application.bot.send_message(chat_id=YOUR_TELEGRAM_ID, text=daily_stats)
                        logger.info("Статистика за сутки отправлена создателю")
                    except Exception as e:
                        logger.error(f"Ошибка при отправке статистики за сутки: {e}")
                    
                    # Ждем до следующей полночи (24 часа)
                    await asyncio.sleep(86400)  # 24 часа
            except asyncio.CancelledError:
                pass
            except Exception as e:
                logger.error(f"Ошибка в задаче отправки статистики: {e}")

        background_tasks["status_task"] = asyncio.create_task(periodic_status_worker())
        background_tasks["stats_task"] = asyncio.create_task(daily_stats_worker())

    application.post_init = post_init

    async def post_stop(application):
        # Остановка фоновых задач и уведомление
        status_task = background_tasks.get("status_task")
        stats_task = background_tasks.get("stats_task")
        
        if status_task is not None:
            status_task.cancel()
            try:
                await status_task
            except asyncio.CancelledError:
                pass
        
        if stats_task is not None:
            stats_task.cancel()
            try:
                await stats_task
            except asyncio.CancelledError:
                pass
        
        # Отправляем статистику сессии администратору
        try:
            stats = get_session_stats()
            await application.bot.send_message(chat_id=YOUR_TELEGRAM_ID, text=stats)
            logger.info("Статистика сессии отправлена администратору")
        except Exception as e:
            logger.error(f"Ошибка отправки статистики: {e}")
        
        await send_bot_status_notification(application.bot, "offline", "Программа завершена")

    application.post_stop = post_stop

    # Загрузка базы пользователей перед запуском
    load_known_users()
    
    # Загрузка состояний пользователей перед запуском
    load_user_states()
    
    # Загрузка данных о принятии соглашения пользователями
    load_user_agreement()
    
    # Загрузка привычных ХЕ пользователей
    load_user_habitual_he()
    
    logger.info("Все данные пользователей загружены. Бот готов к работе.")
    
    # Запуск HTTP API для управления (ПК и Android приложения)
    api_port = os.getenv("MANAGER_API_PORT", "8765")
    api_thread = threading.Thread(target=_run_manager_api, daemon=True)
    api_thread.start()
    logger.info(f"API управления доступен на порту {api_port} (MANAGER_API_PORT). Укажите MANAGER_API_KEY в .env для защиты.")
    
    application.run_polling()
if __name__ == '__main__':
    main()