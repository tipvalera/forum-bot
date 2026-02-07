# 🚀 Forum Moderator Bot - Инструкция по установке

## 📋 Требования
- Сервер с Ubuntu/Debian
- Python 3.10+
- Telegram бот (создать через @BotFather)

## 🔧 Быстрая установка (5 минут)

### 1. Подготовка сервера
```bash
# Обновление системы
sudo apt update && sudo apt upgrade -y

# Установка Python и зависимостей
sudo apt install python3 python3-pip python3-venv git -y

# Создание пользователя для бота
sudo useradd -m -s /bin/bash botuser
sudo passwd botuser  # установите пароль
2. Копирование файлов бота
bash
# Скачайте архив forum-bot-backup.tar.gz на сервер
# Или создайте на текущем сервере:

# Распаковка
sudo mkdir -p /opt/forum-bot
sudo tar -xzf forum-bot-backup.tar.gz -C /opt/forum-bot --strip-components=1
sudo chown -R botuser:botuser /opt/forum-bot
3. Настройка окружения
bash
# Перейдите в папку бота
cd /opt/forum-bot

# Создайте файл .env с настройками
nano .env
Содержимое .env файла:

env
TELEGRAM_BOT_TOKEN=ваш_токен_бота
ADMIN_IDS=ваш_telegram_id,id_второго_админа
FORUM_CHAT_ID=-100XXXXXXXXXX  # ID форум-чата
MOD_CHAT_ID=-100XXXXXXXXXX    # ID чата модераторов
LOG_LEVEL=INFO
4. Установка зависимостей
bash
# Создаем виртуальное окружение
python3 -m venv venv
source venv/bin/activate

# Устанавливаем зависимости
pip install --upgrade pip
pip install -r requirements.txt
5. Настройка базы данных
bash
# Инициализация базы данных (запустится автоматически при первом запуске)
# Или вручную:
cd bot
python -c "
import sys
sys.path.insert(0, '.')
from database import Base, engine
Base.metadata.create_all(engine)
print('✅ База данных создана')
"
6. Настройка systemd сервиса
bash
# Создаем файл сервиса
sudo nano /etc/systemd/system/forum-bot.service
Содержимое forum-bot.service:

ini
[Unit]
Description=Forum Moderator Bot
After=network.target

[Service]
Type=simple
User=botuser
WorkingDirectory=/opt/forum-bot/bot
Environment=PATH=/opt/forum-bot/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=/opt/forum-bot/venv/bin/python /opt/forum-bot/bot/main.py
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
7. Запуск бота
bash
# Перезагрузка systemd
sudo systemctl daemon-reload

# Включение автозапуска
sudo systemctl enable forum-bot

# Запуск бота
sudo systemctl start forum-bot

# Проверка статуса
sudo systemctl status forum-bot

# Просмотр логов
sudo journalctl -u forum-bot -f
🛠️ Команды управления
bash
# Запуск/остановка
sudo systemctl start forum-bot
sudo systemctl stop forum-bot
sudo systemctl restart forum-bot

# Просмотр логов
sudo journalctl -u forum-bot -n 50 --no-pager
sudo journalctl -u forum-bot -f  # в реальном времени

# Статус бота
sudo systemctl status forum-bot
🔍 Тестирование
Напишите боту в Telegram /start

Проверьте команды: /help, /rules, /myid

Проверьте работу в форуме

⚠️ Решение проблем
Бот не запускается
bash
# Проверьте логи
sudo journalctl -u forum-bot -n 100 --no-pager

# Проверьте токен
grep "TELEGRAM_BOT_TOKEN" /opt/forum-bot/.env

# Запустите вручную
cd /opt/forum-bot/bot
source ../venv/bin/activate
python main.py
Нет доступа к базе данных
bash
sudo chown -R botuser:botuser /opt/forum-bot/data
Ошибки Python
bash
# Переустановите зависимости
cd /opt/forum-bot
source venv/bin/activate
pip install --force-reinstall -r requirements.txt
📞 Поддержка
При проблемах проверьте:

Токен бота в .env

Права доступа к папкам

Логи через journalctl

Доступ в интернет (бот должен подключаться к Telegram API)

