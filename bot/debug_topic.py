#!/usr/bin/env python3
"""
Отладочный скрипт для проверки callback
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CallbackQueryHandler, ContextTypes
from telegram.constants import ParseMode
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

async def test_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    logger.info(f"Получен callback: {data}")
    
    if data == "test_close":
        await query.delete_message()
        logger.info("Сообщение удалено")

async def test_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("❌ Закрыть", callback_data="test_close")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("Тестовая панель", reply_markup=reply_markup)

# Добавьте эти обработчики в main.py временно для тестирования
