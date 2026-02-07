#!/usr/bin/env python3
import sqlite3
import sys
import os

db_path = "/opt/forum-bot/data/bot.db"
print(f"Проверяем базу данных: {db_path}")

# Проверяем доступ к папке
print(f"Папка существует: {os.path.exists('/opt/forum-bot/data')}")
print(f"Можно писать в папку: {os.access('/opt/forum-bot/data', os.W_OK)}")

try:
    # Пробуем создать/подключиться к базе
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Пробуем создать таблицу
    cursor.execute("CREATE TABLE IF NOT EXISTS test (id INTEGER PRIMARY KEY, name TEXT)")
    cursor.execute("INSERT INTO test (name) VALUES ('test')")
    conn.commit()
    
    # Читаем данные
    cursor.execute("SELECT * FROM test")
    rows = cursor.fetchall()
    print(f"✅ База работает! Данные: {rows}")
    
    conn.close()
    print("✅ SQLite подключение успешно!")
    
except Exception as e:
    print(f"❌ Ошибка SQLite: {e}")
    print(f"Подробности: {type(e).__name__}")
    
    # Пробуем создать файл вручную
    try:
        with open(db_path, 'w') as f:
            f.write('')
        print(f"✅ Файл создан вручную: {db_path}")
    except Exception as e2:
        print(f"❌ Не могу создать файл: {e2}")
