#!/usr/bin/env python3
"""
Инструменты для работы с пользователями
"""

import logging
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from telegram.constants import ParseMode
from database import get_session, User

logger = logging.getLogger(__name__)

def is_admin(user_id, config):
    """Проверка, является ли пользователь администратором"""
    return user_id in config.ADMIN_IDS

async def finduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /finduser <username> - найти пользователя по username"""
    from config import config
    
    user = update.effective_user
    message = update.effective_message
    
    if not is_admin(user.id, config):
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    args = context.args
    if len(args) < 1:
        await message.reply_text(
            "ℹ️ *Использование:* `/finduser <username>`\n"
            "Пример: `/finduser @Kfinzh` или `/finduser Kfinzh`",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    username = args[0].lstrip('@')  # Убираем @ если есть
    
    session = get_session()
    try:
        # Ищем пользователя по username
        users = session.query(User).filter(
            User.username.ilike(f"%{username}%")
        ).all()
        
        if not users:
            await message.reply_text(f"❌ Пользователь с username `@{username}` не найден.", parse_mode=ParseMode.MARKDOWN)
            return
        
        response = f"🔍 *Найдено пользователей: {len(users)}*\n\n"
        
        for user in users:
            mute_status = "🔇 В муте" if user.mute_until else "🔊 Не в муте"
            ban_status = "🚫 Забанен" if user.is_banned else "✅ Активен"
            
            response += (
                f"👤 *Пользователь:* {user.first_name} {user.last_name or ''}\n"
                f"📛 *Username:* @{user.username or 'нет'}\n"
                f"🆔 *ID:* `{user.telegram_id}`\n"
                f"🚫 *Статус:* {ban_status}\n"
                f"🔇 *Мут:* {mute_status}\n"
                f"📊 *Репутация:* {user.reputation}\n"
                f"⚠️ *Предупреждений:* {user.warnings_count}\n"
                f"────────────────────\n"
            )
        
        response += f"\n📋 *Команды для управления:*\n"
        response += f"• Мут: `/mute {users[0].telegram_id} 1`\n"
        response += f"• Размут: `/unmute {users[0].telegram_id}`\n"
        response += f"• Бан: `/ban {users[0].telegram_id}`\n"
        response += f"• Инфо: `/userinfo {users[0].telegram_id}`"
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"Ошибка команды /finduser: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def myid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /myid - показать свой ID для обращения к администратору"""
    user = update.effective_user
    
    session = get_session()
    try:
        db_user = session.query(User).filter_by(telegram_id=user.id).first()
        
        if not db_user:
            await update.message.reply_text("❌ Вы не зарегистрированы в системе. Используйте /start.")
            return
        
        response = (
            f"🆔 *Ваш идентификатор для обращения к администратору:*\n\n"
            f"```\n"
            f"{user.id}\n"
            f"```\n\n"
            f"📋 *Как использовать:*\n"
            f"1. Скопируйте ID выше\n"
            f"2. Напишите администратору\n"
            f"3. Сообщите этот ID\n\n"
            f"👮 *Для администратора:*\n"
            f"• Мут: `/mute {user.id} 1`\n"
            f"• Размут: `/unmute {user.id}`\n"
            f"• Инфо: `/userinfo {user.id}`"
        )
        
        await update.message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"Ошибка команды /myid: {e}")
        await update.message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

def register_user_commands(app):
    """Зарегистрировать команды для пользователей"""
    app.add_handler(CommandHandler("finduser", finduser_command))
    app.add_handler(CommandHandler("myid", myid_command))
