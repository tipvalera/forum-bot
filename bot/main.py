#!/usr/bin/env python3
"""
Forum Moderator Bot - ФИНАЛЬНАЯ ВЕРСИЯ с командами /id и /stats
"""

import sys
import os
import logging
from datetime import datetime

# Добавляем пути для импорта
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)
sys.path.insert(0, current_dir)

try:
    from config import config
    from telegram import Update
    from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
    from telegram.constants import ParseMode, ChatType
    from database import get_session, get_or_create_user, mark_user_contacted, User, Message, PendingMessage
    from pre_moderation import pre_moderation
    from topic_manager import register_topic_commands
    from moderation_commands import register_moderation_commands
    from user_tools import register_user_commands
#     from help_command_fixed import register_help_command
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Логирование - ТОЛЬКО в консоль
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=getattr(logging, config.LOG_LEVEL),
    handlers=[
        logging.StreamHandler()  # Только консоль, без записи в файл
    ]
)
logger = logging.getLogger(__name__)

# ==================== ИСПРАВЛЕННАЯ КОМАНДА /start ====================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start - ТОЛЬКО в личных сообщениях с ботом"""
    user = update.effective_user
    chat = update.effective_chat
    
    # Если команда вызвана не в личных сообщениях - удаляем и игнорируем
    if chat.type != ChatType.PRIVATE:
        try:
            await update.message.delete()
            logger.info(f"🗑️ Удалена команда /start в чате {chat.id} от {user.id}")
        except Exception as e:
            logger.warning(f"Не удалось удалить команду /start в чате: {e}")
        
        # Отправляем пользователю сообщение в ЛС
        try:
            await context.bot.send_message(
                chat_id=user.id,
                text="🤖 *Команда /start работает только в личных сообщениях!*\n\n"
                     "Напишите мне эту команду в личные сообщения для знакомства.",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.warning(f"Не удалось отправить сообщение пользователю {user.id}: {e}")
        
        return
    
    # Только в ЛС продолжаем обработку
    session = get_session()
    try:
        db_user = get_or_create_user(
            session,
            user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name
        )
        
        # Получаем аргументы команды
        args = context.args
        
        # ПРОВЕРКА: уже знаком ли пользователь с ботом?
        if db_user.has_contacted_bot:
            # Уже знакомы - просто приветствуем
            forum_info = ""
            if args and args[0].startswith("forum_"):
                forum_info = f"\n\n🎯 Ссылка на форум принята!"
            
            welcome_text = f"""
🤖 *Снова здравствуйте, {user.first_name}!* {forum_info}

Рады видеть вас снова!

📋 *Напоминание как работает форум:*

1. *Сообщения с контактами* (телефон или @username) публикуются *автоматически*!
2. *Сообщения без контактов* отправляются на проверку модераторам
3. *Все уведомления* приходят в этот чат

💡 *Совет:* Всегда добавляйте в сообщения:
• Номер телефона: +7 XXX XXX-XX-XX
• Юзернейм Telegram: @username

📚 *Полезные команды:*
/help - помощь по боту
/rules - правила форума
/myid - ваш ID для обращения к администратору
/stats - ваша статистика

🚀 *Приятного общения в форуме!*
"""
        else:
            # Первое знакомство
            mark_user_contacted(session, user.id)
            
            forum_info = ""
            if args and args[0].startswith("forum_"):
                forum_info = f"\n\n🎯 Теперь вы можете писать в форум!"
            
            welcome_text = f"""
🤖 *Добро пожаловать в Forum Moderator Bot!*

👋 *Рад знакомству, {user.first_name}!* {forum_info}

📋 *Как работает форум:*

1. *Сообщения с контактами* (телефон или @username) публикуются *автоматически*!
2. *Сообщения без контактов* отправляются на проверку модераторам
3. *Все уведомления* приходят в этот чат

💡 *Совет:* Всегда добавляйте в сообщения:
• Номер телефона: +7 XXX XXX-XX-XX
• Юзернейм Telegram: @username

📝 *Попробуйте сейчас:* Отправьте сообщение в любой топик форума!

📚 *Полезные команды:*
/help - помощь по боту
/rules - правила форума
/myid - ваш ID для обращения к администратору
/stats - ваша статистика

🚀 *Приятного общения в форуме!*
"""
            logger.info(f"👋 Пользователь {user.id} познакомился с ботом")
        
        await update.message.reply_text(welcome_text, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"❌ Ошибка при /start: {e}")
        await update.message.reply_text("❌ Произошла ошибка. Попробуйте позже.")
    finally:
        session.close()

# ==================== КОМАНДА /id ====================

async def id_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /id - для админов и отладки"""
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat
    
    # Проверяем, является ли пользователь администратором
    if user.id not in config.ADMIN_IDS:
        # Для обычных пользователей предлагаем /myid
        await message.reply_text(
            "ℹ️ Используйте команду `/myid` чтобы узнать свой ID для обращения к администратору.",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    # Только для администраторов показываем полную информацию
    topic_id = getattr(message, 'message_thread_id', None)
    
    id_text = f"""
📊 *Отладочная информация (только для администраторов):*

👤 *Ваш ID:* `{user.id}`
{'💬 *Username:* @' + user.username if user.username else '📛 *Имя:* ' + user.first_name}

💬 *Чат ID:* `{chat.id}`
📋 *Тип чата:* {chat.type}
"""
    
    if topic_id:
        id_text += f"\n📝 *Топик ID:* `{topic_id}`"
    
    id_text += f"""
    
🔧 *Настройки бота:*
Форум чат: `{config.FORUM_CHAT_ID or 'не настроен'}`
Модераторский чат: `{config.MOD_CHAT_ID or 'не настроен'}`
Администраторов: {len(config.ADMIN_IDS)}
"""
    
    await message.reply_text(id_text, parse_mode=ParseMode.MARKDOWN)

# ==================== КОМАНДА /stats ====================

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /stats"""
    user = update.effective_user
    
    session = get_session()
    try:
        db_user = session.query(User).filter_by(telegram_id=user.id).first()
        
        if not db_user:
            stats_text = "📊 *Вы еще не зарегистрированы в системе.*\nИспользуйте /start для регистрации."
        else:
            # Подсчитываем статистику
            total_messages = session.query(Message).filter_by(user_id=db_user.id).count()
            approved_messages = session.query(Message).filter_by(user_id=db_user.id, auto_approved=True).count()
            pending_count = session.query(PendingMessage).filter_by(user_id=db_user.id, status='pending').count()
            
            # Проверяем мут
            mute_info = ""
            if db_user.mute_until and db_user.mute_until > datetime.utcnow():
                time_left = db_user.mute_until - datetime.utcnow()
                hours = int(time_left.total_seconds() // 3600)
                minutes = int((time_left.total_seconds() % 3600) // 60)
                mute_info = f"\n🔇 *Мут:* до {db_user.mute_until.strftime('%H:%M, %d.%m.%Y')}\n⏳ *Осталось:* {hours}ч {minutes}м"
            
            stats_text = f"""
📊 *Ваша статистика:*

👤 *Профиль:*
ID: `{db_user.telegram_id}`
Username: @{db_user.username or 'не указан'}
Знакомство с ботом: {'✅ Да' if db_user.has_contacted_bot else '❌ Нет'}

📨 *Активность:*
Всего сообщений: {total_messages}
Автоодобренных: {approved_messages}
На модерации: {pending_count}

🏆 *Рейтинг:*
Репутация: *{db_user.reputation}* баллов
Предупреждения: *{db_user.warnings_count}*
Статус: {'✅ Активен' if not db_user.is_banned else '🚫 Заблокирован'}
{mute_info}

💡 *Совет:* Добавляйте контакты в сообщения для авто-публикации!
"""
        
        await update.message.reply_text(stats_text, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"❌ Ошибка статистики: {e}")
        await update.message.reply_text("❌ Ошибка получения статистики.")
    finally:
        session.close()

# ==================== КОМАНДА /rules ====================

async def rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /rules"""
    rules_text = """
📋 *Правила форума:*

1. ✅ *Разрешено (и публикуется автоматически):*
   • Сообщения с контактами (телефон/Telegram) и без нарушений
   • Конструктивные обсуждения
   • Взаимопомощь участников

2. ⚠️ *Отправляется на модерацию:*
   • Сообщения без контактных данных
   • Подозрительные ссылки
   • Сообщения от новых пользователей
   • Сообщения с нарушениями, даже если есть контакты

3. 🚫 *Запрещено (блокировка):*
   • Оскорбления и угрозы
   • Спам и реклама
   • Разжигание ненависти
   • Противоправный контент

4. 💡 *Рекомендации:*
   • Добавляйте контакты для быстрой публикации
   • Будьте вежливы
   • Следуйте указаниям модераторов

*Нарушение правил ведет к предупреждениям и блокировке.*
"""
    await update.message.reply_text(rules_text, parse_mode=ParseMode.MARKDOWN)

# ==================== КОМАНДА /help ====================

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /help"""
    user = update.effective_user
    
    help_text = """
🆘 *Помощь по боту:*

🤖 *Этот бот модератор Telegram-форумов.*

🚀 *Как это работает:*
1. Отправляете сообщение в топик форума
2. Бот проверяет его автоматически
3. Если есть контакты (телефон или @username) и нет нарушений → публикуется сразу!
4. Если нет контактов или есть нарушения → отправляется модераторам

📞 *Для авто-публикации добавляйте:*
• Номер телефона: +7 999 123-45-67 или 8(999)123-45-67
• Telegram: @username или t.me/username

⚙️ *Команды для всех:*
/start - знакомство с ботом (работает только в ЛС!)
/help - эта справка
/rules - правила форума
/myid - ваш ID для обращения к администратору
/stats - ваша статистика
"""
    
    # Добавляем часть для администраторов
    if user.id in config.ADMIN_IDS:
        help_text += """
        
⚡ *Команды для администраторов:*

🎛 *Управление топиками:*
/topic_settings - настройки текущего топика
/topics - список всех топиков

👮 *Управление пользователями:*
/mute <user_id> <часы> - заглушить пользователя
/unmute <user_id> - снять мут
/ban <user_id> - заблокировать пользователя
/unban <user_id> - разблокировать пользователя
/userinfo <user_id> - информация о пользователе
/finduser <username> - найти пользователя по username

📊 *Отладка:*
/id - отладочная информация о чате
"""
    else:
        # Для обычных пользователей добавляем только это
        help_text += """
        
❓ *Проблемы?* Напишите администратору и сообщите ваш ID (команда /myid).
"""
    
    await update.message.reply_text(help_text, parse_mode=ParseMode.MARKDOWN)

# ==================== ОБРАБОТКА ФОРУМА ====================

async def handle_forum_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка сообщений в форум-чате"""
    message = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    
    # Игнорируем сообщения от самого бота
    if user.id == context.bot.id:
        return
    
    # Игнорируем команды в форуме
    if message.text and message.text.startswith('/'):
        return
    
    logger.info(f"📨 Сообщение в форуме от {user.id} (топик: {getattr(message, 'message_thread_id', 'general')})")
    
    # Регистрируем пользователя
    session = get_session()
    try:
        db_user = get_or_create_user(
            session,
            user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name
        )
        
        # Если пользователь заблокирован
        if db_user.is_banned:
            try:
                await message.delete()
                await context.bot.send_message(
                    chat_id=user.id,
                    text="🚫 Вы заблокированы и не можете отправлять сообщения."
                )
            except:
                pass
            return
        
        # Отправляем на пре-модерацию
        result = await pre_moderation.process_message(update, context)
        
        if result["action"] in ["pending", "auto_approved", "published_no_mod", "needs_intro"]:
            logger.info(f"⏳ Сообщение {message.message_id}: {result['action']} (причина: {result.get('reason', 'нет')})")
        elif result["action"] == "allow":
            logger.info(f"✅ Сообщение {message.message_id} пропущено (администратор)")
            # Сохраняем сообщение в базу
            from database import add_message
            add_message(session, {
                "message_id": message.message_id,
                "chat_id": chat.id,
                "topic_id": getattr(message, 'message_thread_id', None),
                "user_id": db_user.id,
                "text": message.text or message.caption or ""
            })
        else:
            logger.error(f"❌ Ошибка пре-модерации: {result.get('reason', 'неизвестно')}")
    
    except Exception as e:
        logger.error(f"❌ Ошибка обработки сообщения: {e}")
    finally:
        session.close()

# ==================== ОБРАБОТКА ЛИЧНЫХ СООБЩЕНИЙ ====================

async def handle_private_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка личных сообщений"""
    message = update.effective_message
    user = update.effective_user
    
    if user.id == context.bot.id:
        return
    
    # Если это команда - уже обработано в CommandHandler
    if message.text and message.text.startswith('/'):
        return
    
    # Просто отвечаем
    await message.reply_text(
        "🤖 Я бот-модератор форума.\n\n"
        "Используйте /start для знакомства или /help для списка команд."
    )

# ==================== ЗАПУСК БОТА ====================

def main():
    """Запуск бота"""
    print("=" * 60)
    print("🤖 FORUM MODERATOR BOT - ПОЛНАЯ ВЕРСИЯ С КОМАНДАМИ /id и /stats")
    print("=" * 60)
    
    if not config.TOKEN:
        print("❌ ОШИБКА: TELEGRAM_BOT_TOKEN не установлен!")
        return
    
    try:
        # Создаём приложение
        app = Application.builder() \
            .token(config.TOKEN) \
            .connect_timeout(30.0) \
            .read_timeout(30.0) \
            .build()
        
        # Регистрируем основные команды
        app.add_handler(CommandHandler("start", start_command))
        app.add_handler(CommandHandler("rules", rules_command))
        app.add_handler(CommandHandler("help", help_command))
        app.add_handler(CommandHandler("id", id_command))
        app.add_handler(CommandHandler("stats", stats_command))
        
        # Регистрируем команды для топиков
        register_topic_commands(app)
        
        # Регистрируем команды модерации
        register_moderation_commands(app)
        
        # Регистрируем команды для пользователей
        register_user_commands(app)
        
        # Обработчик личных сообщений (для знакомства)
        app.add_handler(
            MessageHandler(
                filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE,
                handle_private_message
            )
        )
        
        # Обработчик сообщений в форум-чате
        if config.FORUM_CHAT_ID:
            app.add_handler(
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND & filters.Chat(chat_id=int(config.FORUM_CHAT_ID)),
                    handle_forum_message
                )
            )
            print(f"💬 Форум чат: {config.FORUM_CHAT_ID}")
        else:
            print("⚠️  FORUM_CHAT_ID не настроен.")
        
        # Обработчик callback запросов (кнопки модерации)
        app.add_handler(CallbackQueryHandler(pre_moderation.handle_moderator_action, pattern=r"^mod_"))
        
        print(f"✅ Токен: {config.TOKEN[:10]}...")
        print(f"👑 Администраторов: {len(config.ADMIN_IDS)}")
        print(f"👮 Модераторский чат: {config.MOD_CHAT_ID or 'не настроен'}")
        print(f"📁 Поддержка топиков: ✅ ВКЛЮЧЕНА")
        print(f"🤖 Правильное знакомство: ✅ ВКЛЮЧЕНО")
        print(f"🔇 Управление мут/бан: ✅ ВКЛЮЧЕНО")
        print(f"🔍 Поиск по username: ✅ ВКЛЮЧЕНО")
        print(f"👁️ Разные команды /help: ✅ ВКЛЮЧЕНО")
        print(f"📊 Команды /id и /stats: ✅ ВКЛЮЧЕНЫ")
        print("\n🔄 Запускаю бота...")
        print("=" * 60)
        
        # Запускаем polling
        app.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True
        )
        
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        print(f"\n❌ Ошибка: {e}")
        return 1

if __name__ == "__main__":
    main()
