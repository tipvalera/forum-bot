#!/usr/bin/env python3
"""
Менеджер топиков - ПЕРЕПИСАННЫЙ С НУЛЯ
"""

import sys
import os
import logging

# Добавляем пути для импорта
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)
sys.path.insert(0, current_dir)

try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
    from telegram.constants import ParseMode
    from telegram.error import BadRequest
    from database import get_session, get_topic_settings, create_or_update_topic_settings, get_all_topics
except ImportError as e:
    print(f"❌ Ошибка импорта в topic_manager: {e}")
    sys.exit(1)

logger = logging.getLogger(__name__)

def is_admin(user_id):
    """Проверка, является ли пользователь администратором"""
    try:
        from config import config
        return user_id in config.ADMIN_IDS
    except ImportError:
        logger.error("Ошибка импорта config")
        return False

async def topic_settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /topic_settings - настройки текущего топика"""
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat
    
    # Проверяем права администратора
    if not is_admin(user.id):
        logger.warning(f"Пользователь {user.id} ({user.username}) пытался использовать /topic_settings без прав")
        await message.reply_text("❌ Эта команда только для администраторов.")
        return
    
    # Получаем ID топика
    topic_id = getattr(message, 'message_thread_id', None)
    
    if not topic_id:
        await message.reply_text(
            "ℹ️ Используйте эту команду внутри топика форума, чтобы настроить его.\n\n"
            "Или укажите ID топика: `/topic_settings <id_топика>`",
            parse_mode='Markdown'
        )
        return
    
    await show_topic_settings(chat.id, topic_id, user.id, update, context)

async def show_topic_settings(chat_id, topic_id, user_id, update, context, query=None):
    """Показать настройки топика"""
    session = get_session()
    try:
        # Получаем текущие настройки
        settings = get_topic_settings(session, chat_id, topic_id)
        
        if not settings:
            # Создаем настройки по умолчанию
            settings = create_or_update_topic_settings(
                session,
                chat_id,
                topic_id,
                topic_name=f"Топик {topic_id}"
            )
            logger.info(f"Созданы настройки для топика {topic_id} в чате {chat_id}")
        
        # Создаем клавиатуру
        keyboard = [
            [
                InlineKeyboardButton(
                    f"🛡️ Пре-модерация: {'✅' if settings.pre_moderation_enabled else '❌'}",
                    callback_data=f"topic_premod_{topic_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    f"🤖 Автоодобрение: {'✅' if settings.auto_approve_enabled else '❌'}",
                    callback_data=f"topic_auto_{topic_id}"
                )
            ],
            [
                InlineKeyboardButton(
                    f"📞 Контакты: {'✅' if settings.require_contacts else '❌'}",
                    callback_data=f"topic_contacts_{topic_id}"
                )
            ],
            [
                InlineKeyboardButton("🔄 Сбросить", callback_data=f"topic_reset_{topic_id}"),
                InlineKeyboardButton("❌ Закрыть", callback_data="topic_close")
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        message_text = (
            f"⚙️ *Настройки топика #{topic_id}*\n\n"
            f"📝 *Название:* {settings.topic_name or 'Не задано'}\n"
            f"🛡️ *Пре-модерация:* {'✅ Включена' if settings.pre_moderation_enabled else '❌ Выключена'}\n"
            f"🤖 *Автоодобрение:* {'✅ Включено' if settings.auto_approve_enabled else '❌ Выключено'}\n"
            f"📞 *Требуются контакты:* {'✅ Да' if settings.require_contacts else '❌ Нет'}\n\n"
            f"_Используйте кнопки ниже для изменения настроек:_"
        )
        
        if query:
            # Обновляем существующее сообщение
            try:
                await query.edit_message_text(
                    text=message_text,
                    parse_mode=ParseMode.MARKDOWN,
                    reply_markup=reply_markup
                )
            except BadRequest as e:
                if "Message is not modified" in str(e):
                    logger.info("Сообщение не изменилось")
                    await query.answer("Настройки не изменились", show_alert=False)
                else:
                    logger.error(f"Ошибка при обновлении сообщения: {e}")
                    await query.answer("❌ Ошибка обновления", show_alert=True)
        else:
            # Отправляем новое сообщение
            await update.message.reply_text(
                text=message_text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup
            )
        
        logger.info(f"Админ {user_id} запросил настройки топика {topic_id}")
        
    except Exception as e:
        logger.error(f"Ошибка показа настроек топика: {e}", exc_info=True)
        if query:
            await query.answer(f"❌ Ошибка: {str(e)[:100]}", show_alert=True)
        else:
            await update.message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def topics_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /topics - список всех топиков"""
    user = update.effective_user
    message = update.effective_message
    chat = update.effective_chat
    
    # Проверяем права администратора
    if not is_admin(user.id):
        logger.warning(f"Пользователь {user.id} ({user.username}) пытался использовать /topics без прав")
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
                f"────────────\n"
            )
        
        await message.reply_text(response, parse_mode=ParseMode.MARKDOWN)
        logger.info(f"Админ {user.id} запросил список топиков в чате {chat.id}")
        
    except Exception as e:
        logger.error(f"Ошибка списка топиков: {e}", exc_info=True)
        await message.reply_text(f"❌ Ошибка: {e}")
    finally:
        session.close()

async def handle_topic_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка callback-запросов для топиков - ПРОСТАЯ ВЕРСИЯ"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    user = query.from_user
    chat = query.message.chat
    
    logger.info(f"📨 Callback: {data} от пользователя {user.id}")
    
    # Проверяем права администратора
    if not is_admin(user.id):
        logger.warning(f"Пользователь {user.id} пытался изменить настройки топика без прав")
        await query.edit_message_text("❌ Нет прав.")
        return
    
    # Обработка кнопки "Закрыть"
    if data == "topic_close":
        logger.info(f"Пользователь {user.id} закрывает панель настроек")
        try:
            await query.delete_message()
        except Exception as e:
            logger.error(f"Ошибка при удалении сообщения: {e}")
        return
    
    # Разбираем данные
    if not data.startswith("topic_"):
        logger.warning(f"Неизвестный callback: {data}")
        return
    
    parts = data.split("_")
    if len(parts) < 3:
        logger.error(f"Некорректный формат callback: {data}")
        return
    
    action = parts[1]
    try:
        topic_id = int(parts[2])
    except ValueError:
        logger.error(f"Некорректный topic_id: {parts[2]}")
        return
    
    session = get_session()
    try:
        # Получаем текущие настройки
        settings = get_topic_settings(session, chat.id, topic_id)
        if not settings:
            await query.edit_message_text("❌ Настройки топика не найдены")
            return
        
        # Изменяем настройки в зависимости от действия
        if action == "premod":
            settings.pre_moderation_enabled = not settings.pre_moderation_enabled
            logger.info(f"Пре-модерация топика {topic_id}: {settings.pre_moderation_enabled}")
            
        elif action == "auto":
            settings.auto_approve_enabled = not settings.auto_approve_enabled
            logger.info(f"Автоодобрение топика {topic_id}: {settings.auto_approve_enabled}")
            
        elif action == "contacts":
            settings.require_contacts = not settings.require_contacts
            logger.info(f"Контакты топика {topic_id}: {settings.require_contacts}")
            
        elif action == "reset":
            # Сбрасываем к значениям по умолчанию
            settings.pre_moderation_enabled = True
            settings.auto_approve_enabled = True
            settings.require_contacts = True
            logger.info(f"Сброс настроек топика {topic_id}")
            
        else:
            logger.error(f"Неизвестное действие: {action}")
            await query.edit_message_text(f"❌ Неизвестное действие: {action}")
            return
        
        # Сохраняем изменения
        session.commit()
        
        # Обновляем панель настроек
        await show_topic_settings(chat.id, topic_id, user.id, update, context, query)
        
    except Exception as e:
        logger.error(f"Ошибка обработки callback: {e}", exc_info=True)
        try:
            await query.edit_message_text(f"❌ Ошибка: {str(e)[:200]}")
        except Exception:
            pass
    finally:
        session.close()

def register_topic_commands(app):
    """Зарегистрировать команды для топиков в приложении"""
    app.add_handler(CommandHandler("topic_settings", topic_settings_command))
    app.add_handler(CommandHandler("topics", topics_list_command))
    app.add_handler(CallbackQueryHandler(handle_topic_callback, pattern=r"^topic_"))
    logger.info("✅ Команды управления топиками зарегистрированы")
