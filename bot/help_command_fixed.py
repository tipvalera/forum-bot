#!/usr/bin/env python3
"""
Исправленная команда /help - показываем разные версии для админов и пользователей
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)

def is_admin(user_id, config):
    """Проверка, является ли пользователь администратором"""
    return user_id in config.ADMIN_IDS

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /help - разные версии для админов и пользователей"""
    from config import config
    
    user = update.effective_user
    
    # ОБЩАЯ ЧАСТЬ (для всех)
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

⏱ *Сроки модерации:* до 30 минут

⚙️ *Команды для всех:*
/start - знакомство с ботом (работает только в ЛС!)
/help - эта справка
/rules - правила форума
/myid - ваш ID для обращения к администратору
/stats - ваша статистика
"""
    
    # ЧАСТЬ ДЛЯ АДМИНИСТРАТОРОВ (только если пользователь админ)
    if is_admin(user.id, config):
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

def register_help_command(app):
    """Зарегистрировать исправленную команду /help"""
    app.add_handler(CommandHandler("help", help_command))
