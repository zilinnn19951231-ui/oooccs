# -*- coding: utf-8 -*-
"""
訊息記錄工具
記錄所有接收和發送的訊息詳情
"""
import json
import logging
from datetime import datetime
from typing import Any

from telegram import Update, Message, User, Chat
from telegram.ext import ContextTypes, Application

logger = logging.getLogger(__name__)


def _serialize_buttons(buttons) -> list:
    """序列化按鈕為可記錄的格式"""
    if not buttons:
        return []
    try:
        result = []
        for row in buttons:
            if hasattr(row, '__iter__'):
                row_buttons = []
                for btn in row:
                    if hasattr(btn, 'text') and hasattr(btn, 'callback_data'):
                        row_buttons.append({
                            "text": btn.text,
                            "type": "callback",
                            "data": btn.callback_data,
                        })
                    elif hasattr(btn, 'text') and hasattr(btn, 'url'):
                        row_buttons.append({
                            "text": btn.text,
                            "type": "url",
                            "url": btn.url,
                        })
                    elif hasattr(btn, 'text'):
                        row_buttons.append({
                            "text": btn.text,
                            "type": "unknown",
                        })
                result.append(row_buttons)
        return result
    except Exception as e:
        logger.debug(f"序列化按鈕失敗: {e}")
        return []


async def log_received_message(update: Update, context: ContextTypes.DEFAULT_TYPE = None) -> None:
    """
    記錄接收到的所有訊息（包括 callback query）
    在每個 Handler 的最開始調用
    """
    try:
        # 優先使用 update.message，其次使用 update.callback_query.message
        message: Message = None
        user: User = None
        chat: Chat = None
        msg_type = "unknown"

        if update.message:
            message = update.message
            user = update.effective_user
            chat = update.effective_chat
            msg_type = "text"
            if message.photo:
                msg_type = "photo"
            elif message.video:
                msg_type = "video"
            elif message.document:
                msg_type = "document"
            elif message.sticker:
                msg_type = "sticker"
            elif message.voice:
                msg_type = "voice"
            elif message.text:
                msg_type = "text"

        elif update.callback_query:
            # Callback query 也算一種接收訊息
            cq = update.callback_query
            message = cq.message
            user = cq.from_user
            chat = cq.message.chat if cq.message else None
            msg_type = "callback"
            # 可選：此時的 message 可能為 None（例如 inline 模式的 callback）
            if not message:
                logger.info(
                    f"📥 [接收-CB] 用戶={user.id}({user.full_name}) | "
                    f"聊天室=N/A | 消息類型=callback_query | "
                    f"data={cq.data} | 無原始消息對象"
                )
                return

        else:
            # 其他類型（如 channel_post 等）
            logger.debug(f"收到未處理的更新類型: {type(update)}")
            return

        # 構建詳細日誌
        log_parts = [
            f"📥 [接收-{msg_type.upper()}]",
            f"用戶={user.id}({user.full_name if user.full_name else user.first_name})",
            f"聊天室={chat.id if chat else 'N/A'}({chat.type if chat else 'N/A'})",
            f"訊息ID={message.message_id if message else 'N/A'}",
        ]

        # 根據消息類型添加不同內容
        if msg_type == "text":
            text = message.text or ""
            log_parts.append(f"文字={text[:80]!r}")
        elif msg_type == "callback":
            # callback query 的 data
            cq = update.callback_query
            log_parts.append(f"callback_data={cq.data!r}")
            if message:
                if message.photo:
                    log_parts.append("類型=photo_with_callback")
                    caption = message.caption or ""
                    log_parts.append(f"說明={caption[:50]!r}")
                elif message.text:
                    log_parts.append(f"原始文字={message.text[:50]!r}")
                # 記錄按鈕
                if message.reply_markup:
                    buttons = _serialize_buttons(message.reply_markup.inline_keyboard)
                    if buttons:
                        log_parts.append(f"按鈕數={len(buttons)}")
        elif msg_type == "photo":
            caption = message.caption or ""
            log_parts.append(f"說明={caption[:50]!r}")
            if message.photo:
                log_parts.append(f"照片數={len(message.photo)}")
        elif msg_type in ("video", "document"):
            caption = message.caption or ""
            log_parts.append(f"說明={caption[:50]!r}")

        # 如果有回覆關係
        if message and message.reply_to_message:
            log_parts.append(f"回覆於={message.reply_to_message.message_id}")

        logger.info(" | ".join(log_parts))

    except Exception as e:
        logger.debug(f"記錄接收訊息時出錯: {e}")


def log_sent_message_detailed(
    bot,
    chat_id: int,
    thread_id: int = None,
    msg_type: str = "text",
    content_preview: str = "",
    extra: str = "",
    **kwargs,
) -> None:
    """
    記錄發送的訊息（較底層，可供直接調用）
    """
    thread_info = f"#{thread_id}" if thread_id else "主窗口"
    logger.info(
        f"📤 [發送-{msg_type.upper()}] 聊天室={chat_id}{thread_info} | "
        f"內容前50字: {content_preview[:50]!r} | {extra}"
    )
