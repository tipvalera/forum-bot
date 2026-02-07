#!/usr/bin/env python3
"""
Отладочный обработчик для тестирования callback
"""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CallbackQueryHandler, CommandHandler

logger = logging.getLogger(__name__)

async def debug_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Тестовая команда для проверки callback"""
    keyboard = [
        [
            InlineKeyboardButton("Кнопка 1", callback_data="test_button_1"),
            InlineKeyboardButton("Кнопка 2", callback_data="test_button_2")
        ],
        [
            InlineKeyboardButton("Закрыть", callback_data="test_close")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text("Тестовая панель", reply_markup=reply_markup)

async def debug_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик тестовых callback"""
    query = update.callback_query
    await query.answer()
    
    logger.info(f"DEBUG CALLBACK: {query.data}")
    
    if query.data == "test_close":
        await query.delete_message()
    elif query.data.startswith("test_button"):
        await query.edit_message_text(f"Нажата кнопка: {query.data}")

# Добавьте эти обработчики в main.py временно:
# app.add_handler(CommandHandler("test", debug_command))
# app.add_handler(CallbackQueryHandler(debug_callback, pattern=r"^test_"))
