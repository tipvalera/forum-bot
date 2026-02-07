import os
import sys
from dotenv import load_dotenv

# Загрузка .env файла
load_dotenv()

def get_env(name, default=None, required=False):
    """Получить переменную окружения"""
    value = os.getenv(name, default)
    
    if required and value is None:
        print(f"❌ ОШИБКА: Необходимо установить переменную {name} в .env файле!")
        sys.exit(1)
    
    return value

class Config:
    """Конфигурация приложения"""
    
    # Telegram (обязательные)
    TOKEN = get_env("TELEGRAM_BOT_TOKEN", required=True)
    ADMIN_IDS = [int(id.strip()) for id in get_env("ADMIN_IDS", "").split(",") if id.strip()]
    
    # ID чатов
    FORUM_CHAT_ID = get_env("FORUM_CHAT_ID", "")
    MOD_CHAT_ID = get_env("MOD_CHAT_ID", "")
    
    # Настройки модерации
    PRE_MODERATION_ENABLED = get_env("PRE_MODERATION_ENABLED", "true").lower() == "true"
    AI_ENABLED = get_env("AI_ENABLED", "false").lower() == "true"
    
    # Автоодобрение
    AUTO_APPROVE_CONTACTS = get_env("AUTO_APPROVE_CONTACTS", "true").lower() == "true"
    REQUIRE_CONTACT_FOR_AUTO_APPROVE = get_env("REQUIRE_CONTACT_FOR_AUTO_APPROVE", "true").lower() == "true"
    
    # Запрещенные слова
    BAD_WORDS = [
        "мат1", "мат2", "мат3", "оскорбление", "разжигание",
        "экстремизм", "дискриминация", "угроза", "порно", "наркотик"
    ]
    
    # Ограничения
    MAX_LINKS_PER_MESSAGE = int(get_env("MAX_LINKS_PER_MESSAGE", "2"))
    MAX_MESSAGES_PER_MINUTE = int(get_env("MAX_MESSAGES_PER_MINUTE", "5"))
    
    # База данных
    DATABASE_URL = get_env("DATABASE_URL", "sqlite:////opt/forum-bot/data/bot.db")
    
    # Веб-панель
    WEB_USERNAME = get_env("WEB_USERNAME", "admin")
    WEB_PASSWORD = get_env("WEB_PASSWORD", "admin123")
    
    # Логирование
    LOG_LEVEL = get_env("LOG_LEVEL", "INFO")

# Создаём экземпляр конфигурации
config = Config()

# Выводим информацию о конфигурации
print(f"✅ Config загружен")
print(f"   Токен: {'✓' if config.TOKEN else '✗'}")
print(f"   Админы: {len(config.ADMIN_IDS)} пользователей")
print(f"   Форум чат: {'✓' if config.FORUM_CHAT_ID else '✗'}")
print(f"   Модераторский чат: {'✓' if config.MOD_CHAT_ID else '✗'}")
print(f"   Пре-модерация: {'ВКЛ' if config.PRE_MODERATION_ENABLED else 'ВЫКЛ'}")
print(f"   Автоодобрение с контактами: {'ВКЛ' if config.AUTO_APPROVE_CONTACTS else 'ВЫКЛ'}")
