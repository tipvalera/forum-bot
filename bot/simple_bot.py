#!/usr/bin/env python3
"""
ПРОСТОЙ РАБОЧИЙ БОТ - только команды, без модерации
"""

import os
import logging
import sys

# Добавляем путь к config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from config import config
    print(f"✅ Config загружен: токен = {'Есть' if config.TOKEN else 'Нет'}")
except ImportError as e:
    print(f"❌ Ошибка импорта config: {e}")
    sys.exit(1)

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telegram.constants import ParseMode

# Логирование
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    user = update.effective_user
    await update.message.reply_text(
        f"🤖 *Бот работает!*\n\n"
        f"👤 Ваш ID: `{user.id}`\n"
        f"💬 ID чата: `{update.effective_chat.id}`",
        parse_mode=ParseMode.MARKDOWN
    )
    logger.info(f"Команда /start от {user.id}")

async def test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Тестовая команда"""
    await update.message.reply_text("✅ Бот отвечает!")
    logger.info("Тестовая команда выполнена")

async def chat_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Информация о чате"""
    chat = update.effective_chat
    
    info = f"""
📊 *Информация о чате:*
    
💬 *ID чата:* `{chat.id}`
📛 *Название:* {chat.title or 'Личные сообщения'}
👥 *Тип:* {chat.type}
👑 *Админы:* {len(config.ADMIN_IDS)}
"""
    
    await update.message.reply_text(info, parse_mode=ParseMode.MARKDOWN)

def main():
    """Запуск бота"""
    print("=" * 50)
    print("🤖 ПРОСТОЙ ТЕСТОВЫЙ БОТ")
    print("=" * 50)
    
    if not config.TOKEN:
        print("❌ ОШИБКА: TELEGRAM_BOT_TOKEN не установлен!")
        print("   Добавьте в .env: TELEGRAM_BOT_TOKEN=ваш_токен")
        return
    
    try:
        # Создаём приложение
        app = Application.builder().token(config.TOKEN).build()
        
        # Добавляем команды
        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("test", test))
        app.add_handler(CommandHandler("info", chat_info))
        
        # Запускаем
        print(f"✅ Бот запущен: {config.TOKEN[:10]}...")
        print(f"👑 Админы: {config.ADMIN_IDS}")
        print("📱 Отправьте /start в личные сообщения боту")
        print("🔄 Работает... Ctrl+C для остановки")
        print("=" * 50)
        
        app.run_polling(
            allowed_updates=Update.ALL_TYPES,
            drop_pending_updates=True,
            close_loop=False
        )
        
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        print(f"\n❌ Ошибка: {e}")

if __name__ == "__main__":
    main()
