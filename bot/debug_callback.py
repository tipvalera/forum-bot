#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from telegram import Update
from telegram.ext import Application, CallbackQueryHandler, ContextTypes
import logging

logging.basicConfig(level=logging.DEBUG)

async def debug_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    print(f"DEBUG CALLBACK: data={query.data}, user_id={query.from_user.id}")
    await query.answer(f"Получено: {query.data}")

# Временно добавьте этот обработчик в main.py
# app.add_handler(CallbackQueryHandler(debug_callback, pattern=r".*"))
