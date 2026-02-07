#!/usr/bin/env python3
"""
Команды для управления пользователями (мут/бан) без привязки к сообщению
"""

import logging
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ContextTypes, CommandHandler
from telegram.constants import ParseMode

from database import get_session, User

logger = logging.getLogger(__name__)

def is_admin(user_id, config):
    """Проверка, является ли пользователь администратором"""
    return user_id in config.ADMIN_IDS

async def mute_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /mute <user_id> <часы> - заглушить пользователя"""
    from config import config
    
    user = update.effective_user
    message = update.effective_message
    
    if not is_admin(user.id, config):
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    args = context.args
    if len(args) < 2:
        await message.reply_text(
            "ℹ️ *Использование:* `/mute <user_id> <часы>`\n"
            "Пример: `/mute 123456789 24` - мут на 24 часа",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    try:
        target_user_id = int(args[0])
        hours = int(args[1])
        
        if hours <= 0 or hours > 720:  # Максимум 30 дней
            await message.reply_text("❌ Укажите количество часов от 1 до 720 (30 дней).")
            return
        
    except ValueError:
        await message.reply_text("❌ Укажите числа: ID пользователя и количество часов.")
        return
    
    session = get_session()
    try:
        target_user = session.query(User).filter_by(telegram_id=target_user_id).first()
        
        if not target_user:
            await message.reply_text(f"❌ Пользователь с ID `{target_user_id}` не найден в базе.", parse_mode=ParseMode.MARKDOWN)
            return
        
        # Устанавливаем мут
        mute_until = datetime.utcnow() + timedelta(hours=hours)
        target_user.mute_until = mute_until
        session.commit()
        
        # Формируем ответ
        time_left = mute_until - datetime.utcnow()
        days = int(time_left.total_seconds() // 86400)
        hours_left = int((time_left.total_seconds() % 86400) // 3600)
        
        response = (
            f"🔇 *Пользователь заглушен*\n\n"
            f"👤 Пользователь: @{target_user.username or target_user.first_name}\n"
            f"🆔 ID: `{target_user.telegram_id}`\n"
            f"⏳ Срок: {hours} час(ов)\n"
            f"📅 До: {mute_until.strftime('%d.%m.%Y %H:%M')} UTC\n"
            f"⏰ Осталось: {days}д {hours_left}ч\n\n"
            f"_Для снятия мута используйте /unmute {target_user_id}_"
        )
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
        # Уведомляем пользователя
        try:
            await context.bot.send_message(
                chat_id=target_user.telegram_id,
                text=f"🔇 *Вам выдан мут на {hours} час(ов)!*\n\n"
                     f"⏳ Вы не можете отправлять сообщения в форум до:\n"
                     f"📅 *{mute_until.strftime('%d.%m.%Y %H:%M')} UTC*\n\n"
                     f"⏰ Осталось: {days}д {hours_left}ч\n\n"
                     f"_Если это ошибка, обратитесь к администратору._",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить пользователя о муте: {e}")
        
        logger.info(f"👮 Админ {user.id} выдал мут пользователю {target_user_id} на {hours} часов")
        
    except Exception as e:
        logger.error(f"Ошибка команды /mute: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def unmute_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /unmute <user_id> - снять мут"""
    from config import config
    
    user = update.effective_user
    message = update.effective_message
    
    if not is_admin(user.id, config):
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    args = context.args
    if len(args) < 1:
        await message.reply_text(
            "ℹ️ *Использование:* `/unmute <user_id>`\n"
            "Пример: `/unmute 123456789`",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    try:
        target_user_id = int(args[0])
    except ValueError:
        await message.reply_text("❌ Укажите ID пользователя (число).")
        return
    
    session = get_session()
    try:
        target_user = session.query(User).filter_by(telegram_id=target_user_id).first()
        
        if not target_user:
            await message.reply_text(f"❌ Пользователь с ID `{target_user_id}` не найден в базе.", parse_mode=ParseMode.MARKDOWN)
            return
        
        if not target_user.mute_until or target_user.mute_until <= datetime.utcnow():
            await message.reply_text(f"ℹ️ Пользователь @{target_user.username or target_user.first_name} не в муте.")
            return
        
        # Снимаем мут
        old_mute_until = target_user.mute_until
        target_user.mute_until = None
        session.commit()
        
        response = (
            f"🔊 *Мут снят*\n\n"
            f"👤 Пользователь: @{target_user.username or target_user.first_name}\n"
            f"🆔 ID: `{target_user.telegram_id}`\n"
            f"📅 Мут был до: {old_mute_until.strftime('%d.%m.%Y %H:%M')} UTC\n\n"
            f"✅ Теперь пользователь может писать в форум."
        )
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
        # Уведомляем пользователя
        try:
            await context.bot.send_message(
                chat_id=target_user.telegram_id,
                text="🔊 *Мут снят!*\n\n"
                     "✅ Теперь вы можете снова отправлять сообщения в форум.\n\n"
                     "_Спасибо за ожидание!_",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить пользователя о снятии мута: {e}")
        
        logger.info(f"👮 Админ {user.id} снял мут с пользователя {target_user_id}")
        
    except Exception as e:
        logger.error(f"Ошибка команды /unmute: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /ban <user_id> - заблокировать пользователя"""
    from config import config
    
    user = update.effective_user
    message = update.effective_message
    
    if not is_admin(user.id, config):
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    args = context.args
    if len(args) < 1:
        await message.reply_text(
            "ℹ️ *Использование:* `/ban <user_id>`\n"
            "Пример: `/ban 123456789`",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    try:
        target_user_id = int(args[0])
    except ValueError:
        await message.reply_text("❌ Укажите ID пользователя (число).")
        return
    
    session = get_session()
    try:
        target_user = session.query(User).filter_by(telegram_id=target_user_id).first()
        
        if not target_user:
            await message.reply_text(f"❌ Пользователь с ID `{target_user_id}` не найден в базе.", parse_mode=ParseMode.MARKDOWN)
            return
        
        if target_user.is_banned:
            await message.reply_text(f"ℹ️ Пользователь @{target_user.username or target_user.first_name} уже заблокирован.")
            return
        
        # Блокируем пользователя
        target_user.is_banned = True
        target_user.mute_until = None
        session.commit()
        
        response = (
            f"🚫 *Пользователь заблокирован*\n\n"
            f"👤 Пользователь: @{target_user.username or target_user.first_name}\n"
            f"🆔 ID: `{target_user.telegram_id}`\n"
            f"📊 Репутация: {target_user.reputation}\n"
            f"⚠️ Предупреждений: {target_user.warnings_count}\n\n"
            f"❌ Теперь пользователь не может писать в форум.\n"
            f"_Для разблокировки используйте /unban {target_user_id}_"
        )
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
        # Уведомляем пользователя
        try:
            await context.bot.send_message(
                chat_id=target_user.telegram_id,
                text="🚫 *Вы заблокированы в форуме!*\n\n"
                     "❌ Вы больше не можете отправлять сообщения в форум.\n\n"
                     "_Для разблокировки обратитесь к администратору._",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить пользователя о бане: {e}")
        
        logger.info(f"👮 Админ {user.id} забанил пользователя {target_user_id}")
        
    except Exception as e:
        logger.error(f"Ошибка команды /ban: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /unban <user_id> - разблокировать пользователя"""
    from config import config
    
    user = update.effective_user
    message = update.effective_message
    
    if not is_admin(user.id, config):
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    args = context.args
    if len(args) < 1:
        await message.reply_text(
            "ℹ️ *Использование:* `/unban <user_id>`\n"
            "Пример: `/unban 123456789`",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    try:
        target_user_id = int(args[0])
    except ValueError:
        await message.reply_text("❌ Укажите ID пользователя (число).")
        return
    
    session = get_session()
    try:
        target_user = session.query(User).filter_by(telegram_id=target_user_id).first()
        
        if not target_user:
            await message.reply_text(f"❌ Пользователь с ID `{target_user_id}` не найден в базе.", parse_mode=ParseMode.MARKDOWN)
            return
        
        if not target_user.is_banned:
            await message.reply_text(f"ℹ️ Пользователь @{target_user.username or target_user.first_name} не заблокирован.")
            return
        
        # Разблокируем пользователя
        target_user.is_banned = False
        target_user.mute_until = None
        session.commit()
        
        response = (
            f"🔓 *Пользователь разблокирован*\n\n"
            f"👤 Пользователь: @{target_user.username or target_user.first_name}\n"
            f"🆔 ID: `{target_user.telegram_id}`\n\n"
            f"✅ Теперь пользователь может снова писать в форум."
        )
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
        # Уведомляем пользователя
        try:
            await context.bot.send_message(
                chat_id=target_user.telegram_id,
                text="🔓 *Вы разблокированы!*\n\n"
                     "✅ Теперь вы можете снова отправлять сообщения в форум.\n\n"
                     "_Добро пожаловать обратно!_",
                parse_mode=ParseMode.MARKDOWN
            )
        except Exception as e:
            logger.warning(f"Не удалось уведомить пользователя о разбане: {e}")
        
        logger.info(f"👮 Админ {user.id} разбанил пользователя {target_user_id}")
        
    except Exception as e:
        logger.error(f"Ошибка команды /unban: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def userinfo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /userinfo <user_id> - информация о пользователе"""
    from config import config
    
    user = update.effective_user
    message = update.effective_message
    
    if not is_admin(user.id, config):
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    args = context.args
    if len(args) < 1:
        await message.reply_text(
            "ℹ️ *Использование:* `/userinfo <user_id>`\n"
            "Пример: `/userinfo 123456789`",
            parse_mode=ParseMode.MARKDOWN
        )
        return
    
    try:
        target_user_id = int(args[0])
    except ValueError:
        await message.reply_text("❌ Укажите ID пользователя (число).")
        return
    
    session = get_session()
    try:
        target_user = session.query(User).filter_by(telegram_id=target_user_id).first()
        
        if not target_user:
            await message.reply_text(f"❌ Пользователь с ID `{target_user_id}` не найден в базе.", parse_mode=ParseMode.MARKDOWN)
            return
        
        # Формируем информацию
        mute_status = "🔇 В муте" if target_user.mute_until and target_user.mute_until > datetime.utcnow() else "🔊 Не в муте"
        ban_status = "🚫 Забанен" if target_user.is_banned else "✅ Активен"
        
        if target_user.mute_until and target_user.mute_until > datetime.utcnow():
            time_left = target_user.mute_until - datetime.utcnow()
            days = int(time_left.total_seconds() // 86400)
            hours = int((time_left.total_seconds() % 86400) // 3600)
            minutes = int((time_left.total_seconds() % 3600) // 60)
            mute_info = f"⏳ Осталось: {days}д {hours}ч {minutes}м\n📅 До: {target_user.mute_until.strftime('%d.%m.%Y %H:%M')} UTC"
        else:
            mute_info = "Нет активного мута"
        
        response = (
            f"📊 *Информация о пользователе*\n\n"
            f"👤 *Имя:* {target_user.first_name} {target_user.last_name or ''}\n"
            f"📛 *Username:* @{target_user.username or 'нет'}\n"
            f"🆔 *ID:* `{target_user.telegram_id}`\n"
            f"📅 *Регистрация:* {target_user.created_at.strftime('%d.%m.%Y %H:%M')}\n"
            f"📝 *Последняя активность:* {target_user.last_activity.strftime('%d.%m.%Y %H:%M')}\n\n"
            f"🏆 *Статистика:*\n"
            f"📊 Репутация: {target_user.reputation}\n"
            f"⚠️ Предупреждений: {target_user.warnings_count}\n"
            f"🚫 Статус: {ban_status}\n"
            f"🔇 Мут: {mute_status}\n"
            f"{mute_info}\n\n"
            f"🤖 *Знакомство с ботом:* {'✅ Да' if target_user.has_contacted_bot else '❌ Нет'}"
        )
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"Ошибка команды /userinfo: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

def register_moderation_commands(app):
    """Зарегистрировать команды модерации в приложении"""
    app.add_handler(CommandHandler("mute", mute_command))
    app.add_handler(CommandHandler("unmute", unmute_command))
    app.add_handler(CommandHandler("ban", ban_command))
    app.add_handler(CommandHandler("unban", unban_command))
    app.add_handler(CommandHandler("userinfo", userinfo_command))
