#!/usr/bin/env python3
"""
Строгая модерация - сообщения с нарушениями не автоодобряются даже с контактами
"""

import logging
import sys
import os
import re
import asyncio
from datetime import datetime, timedelta
from typing import Dict

# Добавляем пути для импорта
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)
sys.path.insert(0, current_dir)

try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import ContextTypes
    from telegram.constants import ParseMode
    from config import config
    from database import (
        get_session, get_or_create_user, add_pending_message, 
        get_pending_message, add_message, mark_user_contacted,
        User, PendingMessage, Message, Warning,
        get_topic_settings, get_topic_moderation_status, create_or_update_topic_settings,
        extract_contacts_detailed, check_for_violations_detailed
    )
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

logger = logging.getLogger(__name__)

class StrictModerationSystem:
    """Строгая система модерации - нарушения всегда отправляются на проверку"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    async def process_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> Dict:
        """Обработать сообщение с учетом топиков"""
        message = update.effective_message
        user = update.effective_user
        chat = update.effective_chat
        text = message.text or message.caption or ""
        
        # Получаем ID топика
        topic_id = getattr(message, 'message_thread_id', None)
        
        # Логируем полученное сообщение
        self.logger.info(f"📨 Сообщение от {user.id} в чате {chat.id}, топик {topic_id}")
        
        # Администраторы пропускаются
        if user.id in config.ADMIN_IDS:
            self.logger.info(f"👑 Администратор {user.id}, пропускаем")
            return {"action": "allow", "reason": "Администратор"}
        
        session = get_session()
        try:
            # Получаем или создаём пользователя
            db_user = get_or_create_user(
                session,
                user.id,
                username=user.username,
                first_name=user.first_name,
                last_name=user.last_name
            )
            
            # Проверяем, не заблокирован ли пользователь
            if db_user.is_banned:
                self.logger.info(f"🚫 Пользователь {user.id} заблокирован")
                try:
                    await message.delete()
                except:
                    pass
                return {"action": "banned", "reason": "Пользователь заблокирован"}
            
            # Проверяем, не в муте ли пользователь
            if db_user.mute_until and db_user.mute_until > datetime.utcnow():
                self.logger.info(f"🔇 Пользователь {user.id} в муте")
                
                # Удаляем сообщение
                try:
                    await message.delete()
                except:
                    pass
                
                # Вычисляем оставшееся время
                time_left = db_user.mute_until - datetime.utcnow()
                hours = int(time_left.total_seconds() // 3600)
                minutes = int((time_left.total_seconds() % 3600) // 60)
                
                # Отправляем уведомление пользователю
                try:
                    await context.bot.send_message(
                        chat_id=user.id,
                        text=f"🔇 *Вы в муте!*\n\n"
                             f"Вы не можете отправлять сообщения в форум.\n"
                             f"⏳ Мут истечет через: *{hours}ч {minutes}м*\n"
                             f"🕐 До: {db_user.mute_until.strftime('%H:%M, %d.%m.%Y')}\n\n"
                             f"📞 *Ваш ID для обращения к администратору:* `{user.id}`\n"
                             f"_Для размута администратору нужен этот ID_",
                        parse_mode=ParseMode.MARKDOWN
                    )
                except Exception as e:
                    self.logger.error(f"Не удалось уведомить о муте: {e}")
                
                return {"action": "muted", "reason": f"Пользователь в муте ({hours}ч {minutes}м осталось)"}
            
            # ПРОВЕРКА 1: Знаком ли пользователь с ботом?
            if not db_user.has_contacted_bot:
                self.logger.info(f"👤 Пользователь {user.id} не знаком с ботом")
                
                # Удаляем сообщение
                try:
                    await message.delete()
                    self.logger.info(f"🗑️ Сообщение удалено (пользователь не знаком)")
                except Exception as e:
                    self.logger.error(f"❌ Не удалось удалить сообщение: {e}")
                
                # Формируем упоминание
                if user.username:
                    mention = f"@{user.username}"
                else:
                    mention = user.first_name
                
                # Отправляем сообщение в чат с кнопкой
                try:
                    bot_username = context.bot.username
                    start_payload = f"start=forum_{chat.id}_{topic_id or 'general'}"
                    deeplink_url = f"https://t.me/{bot_username}?{start_payload}"
                    
                    keyboard = [[
                        InlineKeyboardButton(
                            "🤖 Начать общение с ботом", 
                            url=deeplink_url
                        )
                    ]]
                    
                    reply_markup = InlineKeyboardMarkup(keyboard)
                    
                    notification = await context.bot.send_message(
                        chat_id=chat.id,
                        message_thread_id=topic_id,
                        text=f"👋 {mention}, чтобы отправлять сообщения в форум, нужно *познакомиться с ботом*!\n\n"
                             f"📱 *Что нужно сделать:*\n"
                             f"1. Нажми кнопку *'🤖 Начать общение с ботом'* ниже\n"
                             f"2. Ты перейдешь в личные сообщения с ботом\n"
                             f"3. Нажми кнопку *'START'\n\n"
                             f"🤖 *Зачем это нужно:*\n"
                             f"• Бот будет уведомлять о статусе твоих сообщений\n"
                             f"• Сообщения с контактами публикуются *автоматически*\n"
                             f"• Без знакомства сообщения не публикуются\n\n"
                             f"⏳ *Это сообщение удалится через 30 секунд*",
                        parse_mode='Markdown',
                        reply_markup=reply_markup,
                        disable_web_page_preview=True
                    )
                    
                    # Удаляем сообщение через 30 секунд
                    async def delete_notification():
                        await asyncio.sleep(30)
                        try:
                            await notification.delete()
                            self.logger.info(f"🗑️ Уведомление удалено")
                        except:
                            pass
                    
                    asyncio.create_task(delete_notification())
                    
                except Exception as e:
                    self.logger.error(f"❌ Ошибка отправки уведомления: {e}")
                
                return {"action": "needs_intro", "reason": "Пользователь не знаком с ботом"}
            
            # ПРОВЕРКА 2: Получаем настройки топика
            topic_settings = get_topic_moderation_status(session, chat.id, topic_id)
            
            # Если топик не настроен - создаем настройки по умолчанию
            if not get_topic_settings(session, chat.id, topic_id) and topic_id:
                create_or_update_topic_settings(
                    session,
                    chat.id,
                    topic_id,
                    topic_name=f"Топик {topic_id}"
                )
                self.logger.info(f"⚙️ Созданы настройки для топика {topic_id}")
            
            # Если в топике отключена пре-модерация - оставляем сообщение пользователя
            if not topic_settings['pre_moderation_enabled']:
                self.logger.info(f"📢 Топик {topic_id}: пре-модерация отключена")
                
                # Сохраняем в базу
                add_message(session, {
                    "message_id": message.message_id,
                    "chat_id": chat.id,
                    "topic_id": topic_id,
                    "user_id": db_user.id,
                    "text": text,
                    "auto_approved": True
                })
                
                # Уведомляем пользователя
                await self._notify_user(
                    user=user,
                    context=context,
                    status="published_no_mod",
                    reason="Сообщение опубликовано (пре-модерация отключена)"
                )
                
                return {"action": "published_no_mod", "reason": "Топик без пре-модерации"}
            
            # ПРОВЕРКА 3: Проверяем контакты и нарушения
            contacts = extract_contacts_detailed(text)
            violations = check_for_violations_detailed(text)
            links = re.findall(r'https?://\S+', text)
            
            # Формируем причину
            reason_parts = []
            if not contacts["has_contacts"] and topic_settings['require_contacts']:
                reason_parts.append("нет контактных данных")
            if violations:
                reason_parts.extend(violations)
            
            reason = "; ".join(reason_parts) if reason_parts else "стандартная проверка"
            
            # ПРОВЕРКА 4: Автоодобрение (если включено для топика)
            # КЛЮЧЕВОЕ ИЗМЕНЕНИЕ: автоодобряем ТОЛЬКО если есть контакты и НЕТ нарушений и НЕТ ссылок больше разрешенного
            max_links = getattr(config, 'MAX_LINKS_PER_MESSAGE', 2)
            
            can_auto_approve = (
                topic_settings['auto_approve_enabled'] and 
                contacts["has_contacts"] and 
                len(violations) == 0 and
                len(links) <= max_links
            )
            
            if can_auto_approve:
                self.logger.info(f"✅ Автоодобрение в топике {topic_id}")
                
                # Формируем финальное сообщение
                author_tag = f"\n\n👤 От: @{db_user.username or db_user.first_name}"
                
                # Добавляем контакты, если есть
                if contacts["phones"]:
                    author_tag += f"\n📞 Телефон: {contacts['phones'][0]}"
                if contacts["usernames"]:
                    author_tag += f"\n👤 Telegram: @{contacts['usernames'][0]}"
                
                # Публикуем в тот же топик
                await context.bot.send_message(
                    chat_id=chat.id,
                    message_thread_id=topic_id,
                    text=text + author_tag
                )
                
                # Сохраняем в базу
                add_message(session, {
                    "message_id": message.message_id,
                    "chat_id": chat.id,
                    "topic_id": topic_id,
                    "user_id": db_user.id,
                    "text": text,
                    "has_contact_info": True,
                    "auto_approved": True
                })
                
                # Уведомляем пользователя
                await self._notify_user(
                    user=user,
                    context=context,
                    status="auto_approved",
                    reason="",
                    has_contact=True
                )
                
                # Удаляем оригинальное сообщение
                try:
                    await message.delete()
                    self.logger.info(f"🗑️ Оригинальное сообщение удалено (автоодобрено)")
                except Exception as e:
                    self.logger.error(f"❌ Не удалось удалить сообщение: {e}")
                
                return {"action": "auto_approved", "reason": reason}
            else:
                # Если есть нарушения или нет контактов - отправляем на модерацию
                self.logger.info(f"⚠️ Отправка на модерацию: контакты={contacts['has_contacts']}, нарушения={len(violations)}, ссылки={len(links)}/{max_links}")
            
            # ПРОВЕРКА 5: Отправка на модерацию
            pending_data = {
                "original_message_id": message.message_id,
                "chat_id": chat.id,
                "topic_id": topic_id,
                "user_id": db_user.id,
                "text": text,
                "has_contact_info": contacts["has_contacts"],
                "violation_reason": reason
            }
            
            pending = add_pending_message(session, pending_data)
            
            self.logger.info(f"📨 Сообщение на модерацию #{pending.id} (топик: {topic_id})")
            
            # Удаляем сообщение из чата
            try:
                await message.delete()
                self.logger.info(f"🗑️ Сообщение удалено из чата")
            except Exception as e:
                self.logger.error(f"❌ Не удалось удалить сообщение: {e}")
            
            # Уведомляем пользователя
            await self._notify_user(
                user=user,
                context=context,
                status="pending",
                reason=reason,
                has_contact=contacts["has_contacts"]
            )
            
            # Отправляем модераторам
            if hasattr(config, 'MOD_CHAT_ID') and config.MOD_CHAT_ID:
                await self._send_to_moderators(
                    pending_id=pending.id,
                    message=message,
                    user=user,
                    context=context,
                    reason=reason,
                    contacts=contacts,
                    topic_id=topic_id,
                    db_user=db_user,
                    violations=violations,
                    links_count=len(links)
                )
            
            return {"action": "pending", "pending_id": pending.id, "reason": reason}
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка пре-модерации: {e}", exc_info=True)
            return {"action": "error", "reason": str(e)}
        finally:
            session.close()
    
    async def _notify_user(self, user, context, status, reason, has_contact=False):
        """Уведомить пользователя"""
        try:
            if status == "auto_approved":
                message_text = (
                    "✅ *Ваше сообщение автоматически опубликовано!*\n\n"
                    "🤖 *Почему так быстро?*\n"
                    "✓ Содержит контактные данные\n"
                    "✓ Не нарушает правила\n"
                    "✓ Прошло автоматическую проверку\n\n"
                    "💡 Всегда добавляйте контакты для быстрой публикации!"
                )
            elif status == "published_no_mod":
                message_text = "✅ *Ваше сообщение опубликовано!*\n\n(В этом топике отключена пре-модерация)"
            elif status == "pending":
                message_text = "📨 *Ваше сообщение отправлено на модерацию*\n\n"
                
                if reason and reason != "стандартная проверка":
                    message_text += f"*Причина проверки:* {reason}\n\n"
                
                if not has_contact:
                    message_text += (
                        "💡 *Совет:* Добавьте контактные данные "
                        "(номер телефона или @username), "
                        "и сообщение будет опубликовано автоматически!\n\n"
                    )
                
                message_text += "⏳ Модератор проверит сообщение в течение 30 минут"
            else:
                message_text = "📨 Ваше сообщение обрабатывается..."
            
            await context.bot.send_message(
                chat_id=user.id,
                text=message_text,
                parse_mode=ParseMode.MARKDOWN
            )
            
        except Exception as e:
            self.logger.warning(f"⚠️ Не удалось уведомить пользователя {user.id}: {e}")
    
    async def _send_to_moderators(self, pending_id, message, user, context, reason, contacts, topic_id, db_user, violations, links_count):
        """Отправить модераторам"""
        try:
            text = message.text or message.caption or ""
            chat = message.chat
            
            # Определяем название топика
            topic_info = f" (топик: {topic_id})" if topic_id else ""
            
            # Получаем информацию о пользователе
            session = get_session()
            try:
                mute_status = "🔇 В муте" if db_user.mute_until and db_user.mute_until > datetime.utcnow() else "🔊 Не в муте"
                ban_status = "🚫 Забанен" if db_user.is_banned else "✅ Активен"
                
                user_info = f"""
👤 *Пользователь:* {user.first_name} {f'(@{user.username})' if user.username else ''}
🆔 *ID:* `{user.id}`
📊 *Репутация:* {db_user.reputation}
⚠️ *Предупреждения:* {db_user.warnings_count}
🚫 *Статус:* {ban_status}
🔇 *Мут:* {mute_status}
"""
                if db_user.mute_until and db_user.mute_until > datetime.utcnow():
                    time_left = db_user.mute_until - datetime.utcnow()
                    hours = int(time_left.total_seconds() // 3600)
                    minutes = int((time_left.total_seconds() % 3600) // 60)
                    user_info += f"⏳ *Осталось мута:* {hours}ч {minutes}м\n"
                    
            except Exception as e:
                user_info = f"👤 *Пользователь:* {user.first_name} (ID: `{user.id}`)"
            finally:
                session.close()
            
            # Добавляем информацию о нарушениях
            violations_info = ""
            if violations:
                violations_info = f"🚨 *Нарушения:* {len(violations)}\n" + "\n".join([f"• {v}" for v in violations]) + "\n\n"
            
            mod_text = f"""
🚨 *НОВОЕ СООБЩЕНИЕ ДЛЯ МОДЕРАЦИИ*

📝 *ID сообщения:* `{pending_id}`
{user_info}
💬 *Чат:* {chat.title}{topic_info}
📞 *Контакты в сообщении:* {'✅ Есть' if contacts['has_contacts'] else '❌ Нет'}
🔗 *Ссылки:* {links_count} шт.
{violations_info}
⚠️ *Причина проверки:* {reason}

📨 *Текст сообщения:*
{text[:400]}{'...' if len(text) > 400 else ''}
"""
            
            # Кнопки для модераторов
            keyboard = [
                [
                    InlineKeyboardButton("✅ Одобрить", callback_data=f"mod_approve_{pending_id}"),
                    InlineKeyboardButton("❌ Отклонить", callback_data=f"mod_reject_{pending_id}")
                ],
                [
                    InlineKeyboardButton("⚠️ Предупредить", callback_data=f"mod_warn_{pending_id}"),
                    InlineKeyboardButton("🔇 Мут 1ч", callback_data=f"mod_mute_{pending_id}"),
                    InlineKeyboardButton("🔇 Мут 24ч", callback_data=f"mod_mute24_{pending_id}")
                ],
                [
                    InlineKeyboardButton("🚫 Бан", callback_data=f"mod_ban_{pending_id}"),
                    InlineKeyboardButton("🔊 Размут", callback_data=f"mod_unmute_{pending_id}"),
                    InlineKeyboardButton("🔓 Разбан", callback_data=f"mod_unban_{pending_id}")
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_message(
                chat_id=int(config.MOD_CHAT_ID),
                text=mod_text,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=reply_markup
            )
            
            self.logger.info(f"📤 Сообщение {pending_id} отправлено модераторам")
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка отправки модераторам: {e}")
    
    async def handle_moderator_action(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Обработка действий модератора"""
        query = update.callback_query
        await query.answer()
        
        data = query.data
        moderator = query.from_user
        
        from config import config
        if moderator.id not in config.ADMIN_IDS:
            await query.edit_message_text("❌ Нет прав.")
            return
        
        if data.startswith("mod_"):
            parts = data.split("_")
            if len(parts) >= 3:
                action = parts[1]
                pending_id = int(parts[2])
                
                if action == "approve":
                    await self._approve_message(pending_id, moderator, query, context)
                elif action == "reject":
                    await self._reject_message(pending_id, moderator, query, context)
                elif action == "warn":
                    await self._warn_user(pending_id, moderator, query, context)
                elif action == "mute":
                    await self._mute_user(pending_id, moderator, query, context, hours=1)
                elif action == "mute24":
                    await self._mute_user(pending_id, moderator, query, context, hours=24)
                elif action == "ban":
                    await self._ban_user(pending_id, moderator, query, context)
                elif action == "unmute":
                    await self._unmute_user(pending_id, moderator, query, context)
                elif action == "unban":
                    await self._unban_user(pending_id, moderator, query, context)
    
    async def _approve_message(self, pending_id, moderator, query, context):
        """Одобрить сообщение"""
        session = get_session()
        try:
            pending = get_pending_message(session, pending_id)
            
            if not pending:
                await query.edit_message_text("❌ Сообщение не найдено.")
                return
            
            # Получаем пользователя
            user = session.query(User).filter_by(id=pending.user_id).first()
            
            # Формируем автора
            if user:
                author_tag = f"\n\n👤 От: @{user.username or user.first_name}"
            else:
                author_tag = ""
            
            # Публикуем в тот же топик
            await context.bot.send_message(
                chat_id=pending.chat_id,
                message_thread_id=pending.topic_id,
                text=pending.text + author_tag
            )
            
            # Сохраняем в историю
            add_message(session, {
                "message_id": pending.original_message_id,
                "chat_id": pending.chat_id,
                "topic_id": pending.topic_id,
                "user_id": pending.user_id,
                "text": pending.text,
                "has_contact_info": pending.has_contact_info
            })
            
            # Обновляем статус
            pending.status = 'approved'
            pending.moderator_id = moderator.id
            pending.reviewed_at = datetime.utcnow()
            session.commit()
            
            await query.edit_message_text(f"✅ Сообщение #{pending_id} одобрено.")
            
            # Уведомляем пользователя
            if user:
                try:
                    await context.bot.send_message(
                        chat_id=user.telegram_id,
                        text="✅ *Ваше сообщение одобрено модератором и опубликовано!*",
                        parse_mode=ParseMode.MARKDOWN
                    )
                except:
                    pass
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка одобрения: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()
    
    async def _reject_message(self, pending_id, moderator, query, context):
        """Отклонить сообщение"""
        session = get_session()
        try:
            pending = get_pending_message(session, pending_id)
            
            if not pending:
                await query.edit_message_text("❌ Сообщение не найдено.")
                return
            
            # Обновляем статус
            pending.status = 'rejected'
            pending.moderator_id = moderator.id
            pending.reviewed_at = datetime.utcnow()
            session.commit()
            
            await query.edit_message_text(f"❌ Сообщение #{pending_id} отклонено.")
            
            # Уведомляем пользователя
            if pending.user:
                try:
                    await context.bot.send_message(
                        chat_id=pending.user.telegram_id,
                        text=f"❌ *Ваше сообщение отклонено.*\nПричина: {pending.violation_reason or 'нарушение правил'}",
                        parse_mode=ParseMode.MARKDOWN
                    )
                except:
                    pass
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка отклонения: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()
    
    async def _warn_user(self, pending_id, moderator, query, context):
        """Выдать предупреждение"""
        session = get_session()
        try:
            pending = get_pending_message(session, pending_id)
            
            if not pending:
                await query.edit_message_text("❌ Сообщение не найдено.")
                return
            
            user = session.query(User).filter_by(id=pending.user_id).first()
            
            if not user:
                await query.edit_message_text("❌ Пользователь не найден.")
                return
            
            # Добавляем предупреждение
            warning = Warning(
                user_id=user.id,
                moderator_id=moderator.id,
                reason=f"Предупреждение за сообщение #{pending_id}: {pending.violation_reason or 'нарушение правил'}"
            )
            session.add(warning)
            
            # Увеличиваем счетчик
            user.warnings_count += 1
            user.reputation = max(0, user.reputation - 10)
            
            # Проверяем на автоматический бан
            if user.warnings_count >= 3:
                user.is_banned = True
                user.mute_until = None
                ban_reason = f"Автоматический бан за {user.warnings_count} предупреждений"
            
            # Отклоняем сообщение
            pending.status = 'rejected'
            pending.moderator_id = moderator.id
            pending.reviewed_at = datetime.utcnow()
            
            session.commit()
            
            await query.edit_message_text(
                f"⚠️ Пользователю @{user.username or user.first_name} выдано предупреждение.\n"
                f"Всего предупреждений: {user.warnings_count}"
            )
            
            # Уведомляем пользователя
            try:
                warning_text = f"⚠️ *Вам выдано предупреждение!*\n\n"
                warning_text += f"Причина: {pending.violation_reason or 'нарушение правил'}\n"
                warning_text += f"Всего предупреждений: {user.warnings_count}/3\n"
                warning_text += f"Репутация: {user.reputation}\n\n"
                
                if user.warnings_count >= 3:
                    warning_text += "🚫 *Вы заблокированы за 3 предупреждения!*"
                else:
                    warning_text += "ℹ️ При получении 3 предупреждений вы будете заблокированы."
                
                await context.bot.send_message(
                    chat_id=user.telegram_id,
                    text=warning_text,
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка предупреждения: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()
    
    async def _mute_user(self, pending_id, moderator, query, context, hours=1):
        """Заглушить пользователя"""
        session = get_session()
        try:
            pending = get_pending_message(session, pending_id)
            
            if not pending:
                await query.edit_message_text("❌ Сообщение не найдено.")
                return
            
            user = session.query(User).filter_by(id=pending.user_id).first()
            
            if not user:
                await query.edit_message_text("❌ Пользователь не найден.")
                return
            
            # Устанавливаем мут
            mute_until = datetime.utcnow() + timedelta(hours=hours)
            user.mute_until = mute_until
            
            # Отклоняем сообщение
            pending.status = 'rejected'
            pending.moderator_id = moderator.id
            pending.reviewed_at = datetime.utcnow()
            session.commit()
            
            await query.edit_message_text(
                f"🔇 Пользователь @{user.username or user.first_name} заглушен на {hours} час(ов).\n"
                f"Мут до: {mute_until.strftime('%Y-%m-%d %H:%M')} UTC"
            )
            
            # Уведомляем пользователя
            try:
                await context.bot.send_message(
                    chat_id=user.telegram_id,
                    text=f"🔇 *Вы заглушены на {hours} час(ов)!*\n\n"
                         f"До: {mute_until.strftime('%Y-%m-%d %H:%M')} UTC\n\n"
                         f"В течение этого времени вы не можете отправлять сообщения в форум.\n\n"
                         f"📞 *Ваш ID для обращения к администратору:* `{user.telegram_id}`",
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка мута: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()
    
    async def _ban_user(self, pending_id, moderator, query, context):
        """Заблокировать пользователя"""
        session = get_session()
        try:
            pending = get_pending_message(session, pending_id)
            
            if not pending:
                await query.edit_message_text("❌ Сообщение не найдено.")
                return
            
            user = session.query(User).filter_by(id=pending.user_id).first()
            
            if not user:
                await query.edit_message_text("❌ Пользователь не найден.")
                return
            
            # Блокируем пользователя
            user.is_banned = True
            user.mute_until = None
            
            # Отклоняем сообщение
            pending.status = 'rejected'
            pending.moderator_id = moderator.id
            pending.reviewed_at = datetime.utcnow()
            session.commit()
            
            await query.edit_message_text(
                f"🚫 Пользователь @{user.username or user.first_name} заблокирован."
            )
            
            # Уведомляем пользователя
            try:
                await context.bot.send_message(
                    chat_id=user.telegram_id,
                    text="🚫 *Вы заблокированы в форуме!*\n\n"
                         "Вы больше не можете отправлять сообщения в форум.\n"
                         "Для разблокировки обратитесь к администратору.\n\n"
                         f"📞 *Ваш ID для обращения:* `{user.telegram_id}`",
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка бана: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()
    
    async def _unmute_user(self, pending_id, moderator, query, context):
        """Снять мут с пользователя"""
        session = get_session()
        try:
            pending = get_pending_message(session, pending_id)
            
            if not pending:
                await query.edit_message_text("❌ Сообщение не найдено.")
                return
            
            user = session.query(User).filter_by(id=pending.user_id).first()
            
            if not user:
                await query.edit_message_text("❌ Пользователь не найден.")
                return
            
            # Снимаем мут
            user.mute_until = None
            session.commit()
            
            await query.edit_message_text(
                f"🔊 С пользователя @{user.username or user.first_name} снят мут."
            )
            
            # Уведомляем пользователя
            try:
                await context.bot.send_message(
                    chat_id=user.telegram_id,
                    text="🔊 *Мут снят!*\n\n"
                         "✅ Теперь вы можете снова отправлять сообщения в форум.",
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка размута: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()
    
    async def _unban_user(self, pending_id, moderator, query, context):
        """Разблокировать пользователя"""
        session = get_session()
        try:
            pending = get_pending_message(session, pending_id)
            
            if not pending:
                await query.edit_message_text("❌ Сообщение не найдено.")
                return
            
            user = session.query(User).filter_by(id=pending.user_id).first()
            
            if not user:
                await query.edit_message_text("❌ Пользователь не найден.")
                return
            
            # Разблокируем пользователя
            user.is_banned = False
            user.mute_until = None
            session.commit()
            
            await query.edit_message_text(
                f"🔓 Пользователь @{user.username or user.first_name} разблокирован."
            )
            
            # Уведомляем пользователя
            try:
                await context.bot.send_message(
                    chat_id=user.telegram_id,
                    text="🔓 *Вы разблокированы!*\n\n"
                         "✅ Теперь вы можете снова отправлять сообщения в форум.\n\n"
                         "_Добро пожаловать обратно!_",
                    parse_mode=ParseMode.MARKDOWN
                )
            except:
                pass
            
        except Exception as e:
            self.logger.error(f"❌ Ошибка разбана: {e}")
            await query.edit_message_text(f"❌ Ошибка: {e}")
        finally:
            session.close()

# Создаём экземпляр
pre_moderation = StrictModerationSystem()
