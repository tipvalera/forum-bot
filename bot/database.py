#!/usr/bin/env python3
"""
Модуль базы данных для бота-модератора - ИСПРАВЛЕННАЯ ВЕРСИЯ
"""

import sys
import os
import re
from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Boolean, Text, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

# Добавляем путь для импорта config
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from config import config
    DATABASE_URL = getattr(config, 'DATABASE_URL', 'sqlite:///data/bot.db')
except ImportError:
    DATABASE_URL = "sqlite:///data/bot.db"

Base = declarative_base()

class User(Base):
    """Модель пользователя"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False)
    username = Column(String(100))
    first_name = Column(String(100))
    last_name = Column(String(100))
    reputation = Column(Integer, default=100)
    warnings_count = Column(Integer, default=0)
    is_banned = Column(Boolean, default=False)
    mute_until = Column(DateTime, nullable=True)
    has_contacted_bot = Column(Boolean, default=False)  # Знаком ли с ботом
    created_at = Column(DateTime, default=datetime.utcnow)
    last_activity = Column(DateTime, default=datetime.utcnow)
    
    # Связи
    messages = relationship("Message", back_populates="user")
    warnings = relationship("Warning", back_populates="user")
    pending_messages = relationship("PendingMessage", back_populates="user")

class Message(Base):
    """Модель сообщения"""
    __tablename__ = 'messages'
    
    id = Column(Integer, primary_key=True)
    message_id = Column(Integer, nullable=False)
    chat_id = Column(Integer, nullable=False)
    topic_id = Column(Integer, nullable=True)  # ID топика (message_thread_id)
    user_id = Column(Integer, ForeignKey('users.id'))
    text = Column(Text)
    has_links = Column(Boolean, default=False)
    has_bad_words = Column(Boolean, default=False)
    has_contact_info = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    delete_reason = Column(String(200))
    auto_approved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="messages")

class Warning(Base):
    """Модель предупреждения"""
    __tablename__ = 'warnings'
    
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    moderator_id = Column(Integer)
    reason = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    user = relationship("User", back_populates="warnings")

class PendingMessage(Base):
    """Модель сообщения на модерации"""
    __tablename__ = 'pending_messages'
    
    id = Column(Integer, primary_key=True)
    original_message_id = Column(Integer, nullable=False)
    chat_id = Column(Integer, nullable=False)
    topic_id = Column(Integer, nullable=True)  # ID топика
    user_id = Column(Integer, ForeignKey('users.id'))
    text = Column(Text, nullable=False)
    status = Column(String(20), default='pending')  # pending, approved, rejected
    moderator_id = Column(Integer, nullable=True)
    has_contact_info = Column(Boolean, default=False)
    violation_reason = Column(String(200))
    created_at = Column(DateTime, default=datetime.utcnow)
    reviewed_at = Column(DateTime, nullable=True)
    
    user = relationship("User", back_populates="pending_messages")

class TopicSettings(Base):
    """Настройки топика форума"""
    __tablename__ = 'topic_settings'
    
    id = Column(Integer, primary_key=True)
    chat_id = Column(Integer, nullable=False)
    topic_id = Column(Integer, nullable=False)  # message_thread_id
    topic_name = Column(String(200))
    pre_moderation_enabled = Column(Boolean, default=True)
    auto_approve_enabled = Column(Boolean, default=True)
    require_contacts = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# Создаём движок и таблицы
engine = create_engine(DATABASE_URL)
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)

print(f"✅ База данных подключена: {DATABASE_URL}")

# ==================== ФУНКЦИИ ДЛЯ РАБОТЫ С БАЗОЙ ====================

def get_session():
    """Получить сессию базы данных"""
    return Session()

def get_or_create_user(session, telegram_id, username=None, first_name=None, last_name=None):
    """Получить или создать пользователя"""
    user = session.query(User).filter_by(telegram_id=telegram_id).first()
    
    if not user:
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            last_name=last_name
        )
        session.add(user)
        session.commit()
        print(f"📝 Создан пользователь: {telegram_id} (@{username or 'нет'})")
    
    # Обновляем последнюю активность
    user.last_activity = datetime.utcnow()
    session.commit()
    
    return user

def mark_user_contacted(session, telegram_id):
    """Отметить, что пользователь связался с ботом"""
    user = session.query(User).filter_by(telegram_id=telegram_id).first()
    if user and not user.has_contacted_bot:
        user.has_contacted_bot = True
        session.commit()
        print(f"✅ Пользователь {telegram_id} отмечен как знакомый с ботом")

def add_message(session, message_data):
    """Добавить сообщение в базу"""
    message = Message(**message_data)
    session.add(message)
    session.commit()
    return message

def add_pending_message(session, pending_data):
    """Добавить сообщение на модерацию"""
    pending = PendingMessage(**pending_data)
    session.add(pending)
    session.commit()
    return pending

def get_pending_message(session, pending_id):
    """Получить сообщение на модерации по ID"""
    return session.query(PendingMessage).filter_by(id=pending_id).first()

# ==================== ФУНКЦИИ ДЛЯ ТОПИКОВ ====================

def get_topic_settings(session, chat_id, topic_id):
    """Получить настройки топика"""
    return session.query(TopicSettings).filter_by(
        chat_id=chat_id, 
        topic_id=topic_id
    ).first()

def create_or_update_topic_settings(session, chat_id, topic_id, topic_name=None, **kwargs):
    """Создать или обновить настройки топика"""
    settings = get_topic_settings(session, chat_id, topic_id)
    
    if not settings:
        settings = TopicSettings(
            chat_id=chat_id,
            topic_id=topic_id,
            topic_name=topic_name,
            **kwargs
        )
        session.add(settings)
    else:
        for key, value in kwargs.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        if topic_name:
            settings.topic_name = topic_name
    
    session.commit()
    return settings

def get_topic_moderation_status(session, chat_id, topic_id):
    """Получить статус модерации для топика"""
    settings = get_topic_settings(session, chat_id, topic_id)
    
    if settings:
        return {
            'pre_moderation_enabled': settings.pre_moderation_enabled,
            'auto_approve_enabled': settings.auto_approve_enabled,
            'require_contacts': settings.require_contacts,
            'topic_name': settings.topic_name
        }
    
    # Настройки по умолчанию
    return {
        'pre_moderation_enabled': True,
        'auto_approve_enabled': True,
        'require_contacts': True,
        'topic_name': None
    }

def get_all_topics(session, chat_id):
    """Получить все топики для чата"""
    return session.query(TopicSettings).filter_by(chat_id=chat_id).all()

# ==================== ФУНКЦИИ ДЛЯ ПРОВЕРКИ КОНТЕНТА ====================

def extract_contacts_detailed(text):
    """Извлечь контакты из текста"""
    if not text:
        return {"phones": [], "usernames": [], "has_contacts": False}
    
    # Телефонные номера (российские форматы)
    phone_patterns = [
        r'\b8[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b',
        r'\b\+7[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b',
        r'\b7[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b',
    ]
    
    # Telegram юзернеймы
    username_patterns = [
        r'\B@([a-zA-Z0-9_]{5,32})\b',
        r'\bt\.me/([a-zA-Z0-9_]{5,32})\b',
        r'\btelegram\.me/([a-zA-Z0-9_]{5,32})\b',
    ]
    
    phones = []
    usernames = []
    
    for pattern in phone_patterns:
        matches = re.findall(pattern, text)
        phones.extend(matches)
    
    for pattern in username_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        usernames.extend(matches)
    
    phones = list(set(phones))
    usernames = list(set(usernames))
    
    return {
        "phones": phones,
        "usernames": usernames,
        "has_contacts": len(phones) > 0 or len(usernames) > 0
    }

def check_for_contacts(text):
    """Проверить наличие контактов (упрощенная версия)"""
    contacts = extract_contacts_detailed(text)
    return contacts["has_contacts"]

def check_for_violations_detailed(text):
    """Проверить текст на нарушения"""
    violations = []
    
    if not text:
        return violations
    
    # Запрещенные слова (из config)
    try:
        from config import config
        for word in getattr(config, 'BAD_WORDS', []):
            if word and word.lower() in text.lower():
                violations.append(f"запрещенное слово: '{word}'")
    except:
        pass
    
    # Проверка ссылок
    links = re.findall(r'https?://\S+', text)
    if len(links) > getattr(config, 'MAX_LINKS_PER_MESSAGE', 2):
        violations.append(f"слишком много ссылок ({len(links)})")
    
    # Спам (повторяющиеся символы)
    if re.search(r'(.)\1{10,}', text):
        violations.append("повторяющиеся символы")
    
    return violations
