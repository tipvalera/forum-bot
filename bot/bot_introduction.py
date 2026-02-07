"""
Модуль для знакомства пользователей с ботом
"""

import asyncio
import logging
from datetime import datetime
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)

class BotIntroductionSystem:
    """Система знакомства с ботом"""
    
    def __init__(self):
        self.active_notifications = {}  # {chat_id: {message_id: task}}
    
    async def handle_new_user_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE, db_user):
        """Обработать сообщение от пользователя, не знакомого с ботом"""
        message = update.effective_message
        user = update.effective_user
        chat = update.effective_chat
        topic_id = message.message_thread_id if hasattr(message, 'message_thread_id') else None
        
        try:
            # Удаляем сообщение пользователя
            try:
                await message.delete()
            except Exception as e:
                logger.warning(f"Не удалось удалить сообщение: {e}")
            
            # Создаём клавиатуру с кнопками
            keyboard = [
                [
                    InlineKeyboardButton(
                        "✉️ Написать боту", 
                        url=f"https://t.me/{context.bot.username}?start=forum_{chat.id}"
                    ),
                    InlineKeyboardButton(
                        "🆘 Помощь", 
                        callback_data=f"help_intro_{user.id}"
                    )
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # Формируем упоминание
            if user.username:
                mention = f"@{user.username}"
            else:
                mention = user.first_name
            
            # Отправляем сообщение в чат
            notification = await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=topic_id,
                text=f"👋 {mention}, чтобы отправлять сообщения в форум, нужно познакомиться с ботом!\n\n"
                     f"📱 *Что сделать:*\n"
                     f"1. Нажми кнопку '✉️ Написать боту' ниже\n"
                     f"2. Или напиши мне (@{context.bot.username}) команду /start\n\n"
                     f"🤖 *Зачем это нужно:*\n"
                     f"• Чтобы получать уведомления о статусе сообщений\n"
                     f"• Для автоматической публикации сообщений с контактами\n"
                     f"• Это делается один раз\n\n"
                     f"⏳ *Это сообщение удалится через 30 секунд*",
                parse_mode='Markdown',
                reply_markup=reply_markup,
                disable_web_page_preview=True
            )
            
            # Запоминаем для удаления
            key = f"{chat.id}_{notification.message_id}"
            self.active_notifications[key] = asyncio.create_task(
                self._delete_notification(notification, chat.id, notification.message_id)
            )
            
            # Пытаемся отправить в ЛС (если бот уже может)
            try:
                await context.bot.send_message(
                    chat_id=user.id,
                    text=f"👋 Привет, {user.first_name}!\n\n"
                         f"Я заметил, что ты пытаешься писать в форум '{chat.title}'.\n"
                         f"Чтобы я мог отправлять тебе уведомления о статусе твоих сообщений, "
                         f"пожалуйста, ответь на это сообщение или отправь команду /start\n\n"
                         f"После этого ты сможешь писать в форум! 🚀",
                    parse_mode='Markdown'
                )
            except:
                pass  # Не страшно, если не получилось
            
            return True
            
        except Exception as e:
            logger.error(f"Ошибка при знакомстве: {e}")
            return False
    
    async def _delete_notification(self, notification, chat_id, message_id):
        """Удалить уведомление через 30 секунд"""
        await asyncio.sleep(30)
        try:
            await notification.delete()
            key = f"{chat_id}_{message_id}"
            if key in self.active_notifications:
                del self.active_notifications[key]
        except Exception as e:
            logger.warning(f"Не удалось удалить уведомление: {e}")
    
    async def cleanup(self):
        """Очистка всех уведомлений"""
        for task in self.active_notifications.values():
            task.cancel()
        self.active_notifications.clear()

# Глобальный экземпляр
bot_introduction = BotIntroductionSystem()
