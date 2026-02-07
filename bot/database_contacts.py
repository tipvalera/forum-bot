#!/usr/bin/env python3
"""
Дополнительные функции для проверки контактов
"""

import re

def extract_contacts(text):
    """Извлечь все контакты из текста"""
    if not text:
        return {"phones": [], "usernames": [], "has_contacts": False}
    
    # Российские телефонные номера
    phone_patterns = [
        r'\b8[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b',
        r'\b\+7[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b',
        r'\b7[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b',
        # Без кода страны
        r'\b\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b',
    ]
    
    # Telegram контакты
    username_patterns = [
        r'\B@([a-zA-Z0-9_]{5,32})\b',  # @username
        r'\bt\.me/([a-zA-Z0-9_]{5,32})\b',  # t.me/username
        r'\btelegram\.me/([a-zA-Z0-9_]{5,32})\b',  # telegram.me/username
        r'\bhttps?://t\.me/([a-zA-Z0-9_]{5,32})\b',  # https://t.me/username
    ]
    
    phones = []
    usernames = []
    
    # Ищем телефоны
    for pattern in phone_patterns:
        matches = re.findall(pattern, text)
        phones.extend(matches)
    
    # Ищем юзернеймы
    for pattern in username_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        usernames.extend(matches)
    
    # Удаляем дубликаты
    phones = list(set(phones))
    usernames = list(set(usernames))
    
    # Очищаем телефоны от лишних символов
    cleaned_phones = []
    for phone in phones:
        # Оставляем только цифры
        digits = re.sub(r'\D', '', phone)
        if len(digits) >= 10:  # Минимум 10 цифр
            # Форматируем: +7XXXXXXXXXX
            if digits.startswith('8') and len(digits) == 11:
                cleaned_phones.append('+7' + digits[1:])
            elif digits.startswith('7') and len(digits) == 11:
                cleaned_phones.append('+' + digits)
            elif len(digits) == 10:
                cleaned_phones.append('+7' + digits)
            else:
                cleaned_phones.append(digits)
    
    return {
        "phones": cleaned_phones,
        "usernames": usernames,
        "has_contacts": len(cleaned_phones) > 0 or len(usernames) > 0
    }

def format_contacts_for_display(contacts):
    """Форматировать контакты для отображения"""
    parts = []
    
    if contacts["phones"]:
        phones_str = ", ".join(contacts["phones"][:3])  # Показываем только первые 3
        if len(contacts["phones"]) > 3:
            phones_str += f" (и ещё {len(contacts['phones']) - 3})"
        parts.append(f"📞 Телефоны: {phones_str}")
    
    if contacts["usernames"]:
        usernames = ["@" + username for username in contacts["usernames"][:3]]
        usernames_str = ", ".join(usernames)
        if len(contacts["usernames"]) > 3:
            usernames_str += f" (и ещё {len(contacts['usernames']) - 3})"
        parts.append(f"👤 Telegram: {usernames_str}")
    
    return "\n".join(parts)

# Обновим функцию check_for_contacts в database.py
def check_for_contacts(text):
    """Проверить текст на наличие контактной информации"""
    contacts = extract_contacts(text)
    return contacts["has_contacts"]
