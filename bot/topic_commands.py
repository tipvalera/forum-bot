#!/usr/bin/env python3
"""
Команды для управления настройками топиков
"""

import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler
from telegram.constants import ParseMode
from database import get_session, create_or_update_topic_settings, get_topic_settings, get_all_topics

logger = logging.getLogger(__name__)

async def topic_settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда для управления настройками топика /topic_settings"""
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat
    
    # Только администраторы
    from config import config
    if user.id not in config.ADMIN_IDS:
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    # Получаем ID топика
    topic_id = getattr(message, 'message_thread_id', None)
    
    if not topic_id:
        await message.reply_text(
            "ℹ️ Используйте эту команду внутри топика форума, чтобы настроить его.\n\n"
            "Или укажите ID топика: /topic_settings <id_топика>"
        )
        return
    
    session = get_session()
    try:
        # Получаем текущие настройки
        settings = get_topic_settings(session, chat.id, topic_id)
        
        if not settings:
            # Создаем настройки по умолчанию
            settings = create_or_update_topic_settings(
                session,
                chat.id,
                topic_id,
                topic_name="Новый топик"
            )
        
        # Создаем клавиатуру с настройками
        keyboard = [
            [
                InlineKeyboardButton(
                    f"📝 Название: {settings.topic_name or 'Не задано'}",
                    callback_data=f"topic_name_{topic_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    f"{'✅' if settings.pre_moderation_enabled else '❌'} Пре-модерация",
                    callback_data=f"topic_toggle_premod_{topic_id}"
                ),
                InlineKeyboardButton(
                    f"{'✅' if settings.auto_approve_enabled else '❌'} Автоодобрение",
                    callback_data=f"topic_toggle_auto_{topic_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    f"{'✅' if settings.require_contacts else '❌'} Требуются контакты",
                    callback_data=f"topic_toggle_contacts_{topic_id}"
                ),
                InlineKeyboardButton("🔄 Сброс", callback_data=f"topic_reset_{topic_id}")
            ],
            [
                InlineKeyboardButton("📊 Статистика", callback_data=f"topic_stats_{topic_id}"),
                InlineKeyboardButton("❌ Закрыть", callback_data="topic_close")
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await message.reply_text(
            f"⚙️ *Настройки топика #{topic_id}*\n\n"
            f"📝 *Название:* {settings.topic_name or 'Не задано'}\n"
            f"🛡️ *Пре-модерация:* {'✅ Включена' if settings.pre_moderation_enabled else '❌ Выключена'}\n"
            f"🤖 *Автоодобрение:* {'✅ Включено' if settings.auto_approve_enabled else '❌ Выключено'}\n"
            f"📞 *Требуются контакты:* {'✅ Да' if settings.require_contacts else '❌ Нет'}\n\n"
            f"_Используйте кнопки ниже для изменения настроек:_",
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=reply_markup
        )
        
    except Exception as e:
        logger.error(f"Ошибка настройки топика: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def topics_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Список всех топиков /topics"""
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat
    
    from config import config
    if user.id not in config.ADMIN_IDS:
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    session = get_session()
    try:
        topics = get_all_topics(session, chat.id)
        
        if not topics:
            await message.reply_text("📭 В этом чате еще нет настроенных топиков.")
            return
        
        response = "📋 *Список топиков:*\n\n"
        
        for topic in topics:
            response += (
                f"📁 *Топик #{topic.topic_id}*\n"
                f"📝 Название: {topic.topic_name or 'Не задано'}\n"
                f"🛡️ Пре-модерация: {'✅' if topic.pre_moderation_enabled else '❌'}\n"
                f"🤖 Автоодобрение: {'✅' if topic.auto_approve_enabled else '❌'}\n"
                f"📞 Контакты: {'✅' if topic.require_contacts else '❌'}\n"
                f"📅 Создан: {topic.created_at.strftime('%d.%m.%Y')}\n"
                f"────────────\n"
            )
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        
    except Exception as e:
        logger.error(f"Ошибка списка топиков: {e}")
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def handle_topic_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback-запросов для топиков"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    user = query.from_user
    
    from config import config
    if user.id not in config.ADMIN_IDS:
        await query.edit_message_text("❌ Нет прав.")
        return
    
    if data.startswith("topic_"):
        parts = data.split("_")
        
        if len(parts) < 2:
            return
        
        action = parts[1]
        topic_id = int(parts[2]) if len(parts) > 2 else None
        
        session = get_session()
        try:
            if action == "toggle_premod" and topic_id:
                settings = get_topic_settings(session, query.message.chat.id, topic_id)
                if settings:
                    settings.pre_moderation_enabled = not settings.pre_moderation_enabled
                    session.commit()
                    await query.edit_message_text(f"✅ Пре-модерация {'включена' if settings.pre_moderation_enabled else 'выключена'}")
            
            elif action == "toggle_auto" and topic_id:
                settings = get_topic_settings(session, query.message.chat.id, topic_id)
                if settings:
                    settings.auto_approve_enabled = not settings.auto_approve_enabled
                    session.commit()
                    await query.edit_message_text(f"✅ Автоодобрение {'включено' if settings.auto_approve_enabled else 'выключено'}")
            
            elif action == "toggle_contacts" and topic_id:
                settings = get_topic_settings(session, query.message.chat.id, topic_id)
                if settings:
                    settings.require_contacts = not settings.require_contacts
                    session.commit()
                    await query.edit_message_text(f"✅ Требование контактов {'включено' if settings.require_contacts else 'выключено'}")
            
            elif action == "reset" and topic_id:
                create_or_update_topic_settings(
                    session,
                    query.message.chat.id,
                    topic_id,
                    pre_moderation_enabled=True,
                    auto_approve_enabled=True,
                    require_contacts=True
                )
                await query.edit_message_text("✅ Настройки топика сброшены к значениям по умолчанию")
            
            elif action == "close":
                await query.delete_message()
            
        except Exception as e:
            logger.error(f"Ошибка обработки callback топика: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()

# Регистрация команд
def register_topic_commands(app):
    """Зарегистрировать команды для топиков"""
    app.add_handler(CommandHandler("topic_settings", topic_settings_command))
    app.add_handler(CommandHandler("topics", topics_list_command))
    app.add_handler(CallbackQueryHandler(handle_topic_callback, pattern=r"^topic_"))
