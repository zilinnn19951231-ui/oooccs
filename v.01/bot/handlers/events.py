# -*- coding: utf-8 -*-
"""
事件處理器
處理成員加入/離開、頻道事件、系統狀態訊息等
"""
import logging

from telegram import ChatMember, ChatPermissions, Update
from telegram.ext import ContextTypes

from bot.config.settings import settings
from bot.services.database import db
from bot.utils.helpers import log_sent_message
from bot.utils.keyboards import (
    get_channel_welcome_keyboard,
    get_verification_keyboard,
)
from bot.utils.message_logger import log_received_message

logger = logging.getLogger(__name__)


async def new_member_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    處理新成員加入群組事件
    - 限制新成員發言權限
    - 發送驗證引導訊息
    - 刪除系統加入通知
    """
    log_received_message(update, context)
    if not update.message or not update.message.new_chat_members:
        return

    for member in update.message.new_chat_members:
        # 忽略機器人本身
        if member.is_bot:
            continue

        full_name = f"{member.first_name} {member.last_name}".strip() if member.last_name else member.first_name

        try:
            # 限制新成員發言權限（僅允許互動）
            perms = ChatPermissions(
                can_send_messages=False,
                can_send_other_messages=True,
                can_add_web_page_previews=False,
                can_send_polls=False,
                can_change_info=False,
                can_invite_users=False,
                can_pin_messages=False,
            )
            await context.bot.restrict_chat_member(
                chat_id=update.effective_chat.id,
                user_id=member.id,
                permissions=perms,
            )

            # 發送驗證引導訊息到簽到版
            text = (
                f"<b>你好！{full_name}</b> <code>{member.id}</code>\n"
                f"<b>歡迎來到台水群！</b>\n\n"
                f"<i>請點擊下方按鈕開始驗證流程！</i>"
            )
            msg = await context.bot.send_message(
                chat_id=update.effective_chat.id,
                message_thread_id=settings.TOPIC_CHECKIN,
                text=text,
                reply_markup=get_verification_keyboard(),
                parse_mode="HTML",
            )
            log_sent_message(
                update.effective_chat.id, settings.TOPIC_CHECKIN,
                "text", text[:50], f"Message ID: {msg.message_id}",
            )

            # 刪除系統加入通知訊息
            try:
                await update.message.delete()
            except Exception:
                pass

            logger.info(f"[話題{settings.TOPIC_CHECKIN}] 新成員 {full_name} {member.id} 已限制發話")

        except Exception as e:
            logger.error(f"處理新成員 {member.id} 失敗: {e}")


async def left_member_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    處理成員離開群組事件
    - 刪除系統離開通知
    """
    log_received_message(update, context)
    if not update.message or not update.message.left_chat_member:
        return

    try:
        await update.message.delete()
        member = update.message.left_chat_member
        thread_id = getattr(update.effective_chat, "message_thread_id", None) or "main"
        logger.info(f"[話題{thread_id}] 成員 {member.first_name} {member.id} 已離開")
    except Exception as e:
        logger.error(f"處理離開訊息失敗: {e}")


async def channel_member_join_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    處理用戶加入頻道事件
    - 發送歡迎訊息 + 簽到引導
    - 刪除之前的驗證訊息（如果已關注）
    """
    if not update.chat_member:
        return

    # 確保是指定頻道
    if settings.CHANNEL_ID == 0:
        return

    chat = update.chat_member.chat
    if chat.id != settings.CHANNEL_ID:
        return

    old_status = update.chat_member.old_chat_member.status
    new_status = update.chat_member.new_chat_member.status
    user = update.chat_member.new_chat_member.user

    # 只處理加入事件（從 left/kicked/restricted 變為 member）
    if old_status not in ["left", "kicked", "restricted"] or new_status != "member":
        return

    if user.is_bot:
        return

    full_name = f"{user.first_name} {user.last_name}".strip() if user.last_name else user.first_name

    try:
        # 發送頻道歡迎訊息
        text = (
            "✨ 歡迎來到 OSC 娛樂城！ ✨\n\n"
            "感謝您的關注！我們致力於提供最公平、安全且多元的遊戲平台。在此頻道，您可以掌握最新優惠活動、遊戲攻略及即時開獎資訊。"
            "如有任何疑問，請隨時聯繫線上客服。祝您遊戲愉快，旗開得勝！"
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🗓️群組簽到", url="https://t.me/KTLL_vip_1/295149")],
            [InlineKeyboardButton("🗨️前往聊天", url="https://t.me/KTLL_vip_1/295147")],
        ])
        msg = await context.bot.send_message(
            chat_id=settings.CHANNEL_ID,
            text=text,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        # 記錄訊息 ID 以便後續刪除
        context.bot_data["channel_welcome_msg_id"] = msg.message_id

        log_sent_message(
            settings.CHANNEL_ID, None,
            "text", text[:50], f"Message ID: {msg.message_id}",
        )
        logger.info(f"[頻道] 新成員 {full_name} {user.id} 已加入，發送歡迎訊息")

        # 在聊天版發送解除限制通知
        try:
            unlock_text = f"已為您解除限制！☻ {full_name} {user.id} 已完成驗證！"
            await context.bot.send_message(
                chat_id=settings.GROUP_ID,
                message_thread_id=settings.TOPIC_CHAT,
                text=unlock_text,
                parse_mode="HTML",
            )
            log_sent_message(settings.GROUP_ID, settings.TOPIC_CHAT, "text", unlock_text[:50])
            logger.info(f"[聊天版] 新成員 {full_name} {user.id} 完成驗證，已發送解除限制訊息")
        except Exception as e:
            logger.error(f"發送解除限制訊息失敗: {e}")

        # 刪除私聊中的驗證訊息（如果存在的話）
        try:
            if "verify_msg_id" in context.user_data:
                verify_msg_id = context.user_data["verify_msg_id"]
                await context.bot.delete_message(
                    chat_id=user.id,
                    message_id=verify_msg_id,
                )
                logger.info(f"[私聊] 已刪除用戶 {user.id} 的驗證訊息")
        except Exception as e:
            logger.debug(f"刪除私聊驗證訊息失敗: {e}")

        # 刪除頻道中的驗證提示訊息（如果存在的話）
        try:
            if "channel_verify_msg_id" in context.bot_data:
                verify_msg_id = context.bot_data["channel_verify_msg_id"]
                await context.bot.delete_message(
                    chat_id=settings.CHANNEL_ID,
                    message_id=verify_msg_id,
                )
                logger.info(f"[頻道] 已刪除驗證提示訊息")
        except Exception as e:
            logger.debug(f"刪除頻道驗證提示訊息失敗: {e}")

    except Exception as e:
        logger.error(f"發送頻道歡迎訊息失敗: {e}")


async def status_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    處理系統狀態訊息
    - 自動刪除置頂、話題操作、換群名、換頭像等系統訊息
    - 記錄所有訊息（包括刪除的）
    - 跳過命令消息（让 CommandHandler 处理）
    """
    log_received_message(update, context)
    if not update.message:
        return

    # 跳過命令消息（以 / 开头的文本）
    if update.message.text and update.message.text.startswith('/'):
        logger.debug(f"[status_message_handler] 跳过命令消息: {update.message.text[:30]}")
        return

    try:
        # 記錄訊息（包括即將被刪除的）
        chat = update.effective_chat
        user = update.effective_user
        msg = update.message
        timestamp = msg.date.strftime("%H:%M:%S") if msg.date else "00:00:00"

        if msg.text:
            log_text = f"{timestamp} {user.first_name if user else 'System'}: {msg.text[:50]}"
            logger.info(f"[訊息記錄] {log_text}")
        elif msg.photo:
            log_text = f"{timestamp} {user.first_name if user else 'System'}: [圖片]"
            logger.info(f"[訊息記錄] {log_text}")
        elif msg.video:
            log_text = f"{timestamp} {user.first_name if user else 'System'}: [影片]"
            logger.info(f"[訊息記錄] {log_text}")
        else:
            log_text = f"{timestamp} {user.first_name if user else 'System'}: [其他訊息]"
            logger.info(f"[訊息記錄] {log_text}")

        # 刪除系統狀態訊息
        await update.message.delete()
        logger.debug(f"已刪除系統狀態訊息 (chat_id={update.effective_chat.id})")
    except Exception as e:
        logger.debug(f"刪除狀態訊息失敗: {e}")


async def message_logger(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    記錄群組中所有訊息（包括即將被刪除的）
    格式：00:00:00 *** : 訊息內容
    刪除的訊息：00:00:01 *** : 訊息內容 *** 已刪除此訊息
    """
    if not update.message:
        return

    try:
        chat = update.effective_chat
        user = update.effective_user
        msg = update.message
        timestamp = msg.date.strftime("%H:%M:%S") if msg.date else "00:00:00"
        user_name = user.first_name if user else "Unknown"

        # 檢查是否為刪除的訊息（透過特定標記或回調）
        is_deleted = False
        if hasattr(context, 'deleted_messages'):
            if msg.message_id in context.deleted_messages:
                is_deleted = True

        # 記錄訊息內容
        if msg.text:
            content = msg.text[:100]  # 限制長度
            if is_deleted:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: {content} *** 已刪除此訊息")
            else:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: {content}")
        elif msg.photo:
            caption = msg.caption or ""
            if is_deleted:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [圖片] {caption} *** 已刪除此訊息")
            else:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [圖片] {caption}")
        elif msg.video:
            caption = msg.caption or ""
            if is_deleted:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [影片] {caption} *** 已刪除此訊息")
            else:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [影片] {caption}")
        elif msg.sticker:
            if is_deleted:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [貼圖] *** 已刪除此訊息")
            else:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [貼圖]")
        else:
            if is_deleted:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [其他訊息] *** 已刪除此訊息")
            else:
                logger.info(f"[訊息記錄] {timestamp} {user_name}: [其他訊息]")

        # 如果是群組中的訊息，且頻道歡迎訊息存在，則刪除
        if chat.type in ["group", "supergroup"]:
            if "channel_welcome_msg_id" in context.bot_data:
                welcome_msg_id = context.bot_data["channel_welcome_msg_id"]
                # 如果使用者發送訊息（例如點擊前往簽到），則刪除頻道歡迎訊息
                try:
                    await context.bot.delete_message(
                        chat_id=settings.CHANNEL_ID,
                        message_id=welcome_msg_id,
                    )
                    del context.bot_data["channel_welcome_msg_id"]
                    logger.info(f"[頻道] 已刪除歡迎訊息（使用者 {user_name} 已前往群組）")
                except Exception:
                    pass  # 忽略錯誤（可能已刪除或不存在）

    except Exception as e:
        logger.debug(f"訊息記錄失敗: {e}")