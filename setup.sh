#!/bin/bash
echo "🚀 Установка Forum Moderator Bot"
echo "================================"

# Проверка Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 не установлен. Установите: apt install python3 python3-pip python3-venv"
    exit 1
fi

# Создание директории
echo "📁 Создание директории /opt/forum-bot..."
sudo mkdir -p /opt/forum-bot
sudo chown -R $USER:$USER /opt/forum-bot 2>/dev/null || true

# Копирование файлов
echo "📦 Копирование файлов..."
cp -r . /opt/forum-bot/

# Настройка виртуального окружения
echo "🐍 Создание виртуального окружения..."
cd /opt/forum-bot
python3 -m venv venv
source venv/bin/activate

# Установка зависимостей
echo "📦 Установка зависимостей..."
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "✅ Установка завершена!"
echo ""
echo "📋 Дальнейшие шаги:"
echo "1. Отредактируйте файл конфигурации: nano /opt/forum-bot/.env"
echo "2. Настройте systemd сервис: sudo cp /opt/forum-bot/forum-bot.service /etc/systemd/system/"
echo "3. Запустите бота:"
echo "   sudo systemctl daemon-reload"
echo "   sudo systemctl enable forum-bot"
echo "   sudo systemctl start forum-bot"
echo "4. Проверьте статус: sudo systemctl status forum-bot"
echo ""
echo "📖 Подробная инструкция в файле README.md"
