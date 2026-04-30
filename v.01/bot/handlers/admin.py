# -*- coding: utf-8 -*-
"""
管理員功能處理器
處理 Check-in 排程、活動確認、定時任務
"""
import logging
from datetime import datetime

from telegram import Update
from telegram.ext import ContextTypes

from bot.config.settings import settings
from bot.utils.helpers import log_sent_message
from bot.utils.keyboards import get_checkin_ask_keyboard
from bot.utils.message_logger import log_received_message
from bot.handlers.callbacks import _edit_message_safe

logger = logging.getLogger(__name__)

# 全域狀態變數（用於追蹤 Check-in 排程狀態）
_checkin_response_received: bool = False
_activity_type: str = ""  # "mini_game" 或 "checkin"
_activity_type: str = ""  # "mini_game" 或 "checkin"


async def scheduled_checkin_first_ask(context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    排程任務：14:50 私信詢問管理員活動選擇
    "請問今日 20:00 是選擇舉辦小活動還是簽到活動 ? [🎲辦小活動] [📮簽到活動]"
    """
    global _checkin_response_received
    _checkin_response_received = False

    if settings.VIP_USER_1_ID == 0:
        logger.warning("VIP_USER_1_ID 未設定，跳過 14:50 私信任務")
        return

    try:
        # 私信發送詢問
        text = (
            f"<b>📢 每日活動確認</b>\n\n"
            f"請問今日 20:00 是選擇舉辦小活動還是簽到活動？\n\n"
            f"請選擇："
        )

        msg = await context.bot.send_message(
            chat_id=settings.VIP_USER_1_ID,
            text=text,
            reply_markup=get_checkin_ask_keyboard(),
            parse_mode="HTML",
        )
        log_sent_message(
            settings.VIP_USER_1_ID, None,
            "text", "每日活動確認 - 第一次詢問（私信）", f"Message ID: {msg.message_id}",
        )
        logger.info(f"14:50 排程：已私信給管理員 {settings.VIP_USER_1_ID} 發送活動確認詢問")

    except Exception as e:
        logger.error(f"14:50 Check-in 排程任務失敗: {e}")


async def scheduled_checkin_second_ask(context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    排程任務：15:30 若尚未收到答覆，私信詢問第二管理員
    """
    global _checkin_response_received

    # 如果已經收到回應，則不再詢問
    if _checkin_response_received:
        logger.info("已收到活動確認回應，跳過 15:30 詢問")
        return

    if settings.VIP_USER_2_ID == 0:
        logger.warning("VIP_USER_2_ID 未設定，跳過 15:30 私信任務")
        return

    try:
        text = (
            f"<b>📢 每日活動確認（追蹤）</b>\n\n"
            f"尚未收到回覆，請問今日 20:00 是選擇舉辦小活動還是簽到活動？\n\n"
            f"請選擇："
        )

        msg = await context.bot.send_message(
            chat_id=settings.VIP_USER_2_ID,
            text=text,
            reply_markup=get_checkin_ask_keyboard(),
            parse_mode="HTML",
        )
        log_sent_message(
            settings.VIP_USER_2_ID, None,
            "text", "每日活動確認 - 第二次詢問（私信）", f"Message ID: {msg.message_id}",
        )
        logger.info(f"15:30 排程：已私信給管理員 {settings.VIP_USER_2_ID} 發送活動確認詢問")

    except Exception as e:
        logger.error(f"15:30 Check-in 排程任務失敗: {e}")


async def event_mini_game_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    處理 🎲辦小活動 按鈕點擊
    由管理員點擊後記錄選擇，並立即發送活動預告到博彩版
    """
    log_received_message(update, context)
    global _checkin_response_received
    query = update.callback_query
    user = query.from_user

    # 檢查是否為管理員
    if not settings.is_admin(user.id):
        await query.answer("⚠️ 僅管理員可操作", show_alert=True)
        return

    await query.answer()
    _checkin_response_received = True
    global _activity_type
    _activity_type = "mini_game"

    # 更新訊息顯示已選擇
    text = (
        f"<b>✅ 活動已確認</b>\n\n"
        f"今日 20:00 活動類型：<b>🎲 辦小活動</b>\n"
        f"確認人：{user.mention_html()}\n"
        f"確認時間：{datetime.now().strftime('%Y/%m/%d %H:%M:%S')}"
    )
    await _edit_message_safe(query, text)
    logger.info(f"管理員 {user.first_name} 確認今日活動為：辦小活動")

    # 立即發送活動預告到博彩版（6）
    try:
        preset_config = context.bot_data.get("preset_config", {})
        if 6 in preset_config:
            topic = preset_config[6]
            messages = topic.get("messages", [])
            # 查找「週末狂歡預告」消息（假設是第3條，索引2）
            if len(messages) >= 3:
                msg_data = messages[2]  # 第3條訊息
                keyboard = build_preset_keyboard(msg_data.get("buttons", []))
                text = msg_data.get("text", "")
                image_path = msg_data.get("image")

                if image_path:
                    from bot.utils.helpers import resolve_image_path
                    resolved = resolve_image_path(image_path)
                    if resolved and resolved.exists():
                        with open(resolved, "rb") as f:
                            await context.bot.send_photo(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=settings.TOPIC_GAMBLE,
                                photo=f,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                    else:
                        await context.bot.send_message(
                            chat_id=settings.GROUP_ID,
                            message_thread_id=settings.TOPIC_GAMBLE,
                            text=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                else:
                    await context.bot.send_message(
                        chat_id=settings.GROUP_ID,
                        message_thread_id=settings.TOPIC_GAMBLE,
                        text=text,
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                log_sent_message(settings.GROUP_ID, settings.TOPIC_GAMBLE, "text", text[:50])
                logger.info(f"[博彩版] 已發送週末狂歡預告")
    except Exception as e:
        logger.error(f"發送週末狂歡預告失敗: {e}")


async def event_checkin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    處理 📮簽到活動 按鈕點擊
    由管理員點擊後記錄選擇，並立即發送活動預告到簽到版
    """
    log_received_message(update, context)
    global _checkin_response_received
    query = update.callback_query
    user = query.from_user

    # 檢查是否為管理員
    if not settings.is_admin(user.id):
        await query.answer("⚠️ 僅管理員可操作", show_alert=True)
        return

    await query.answer()
    _checkin_response_received = True
    global _activity_type
    _activity_type = "checkin"

    # 更新訊息顯示已選擇
    text = (
        f"<b>✅ 活動已確認</b>\n\n"
        f"今日 20:00 活動類型：<b>📮 簽到活動</b>\n"
        f"確認人：{user.mention_html()}\n"
        f"確認時間：{datetime.now().strftime('%Y/%m/%d %H:%M:%S')}"
    )
    await _edit_message_safe(query, text)
    logger.info(f"管理員 {user.first_name} 確認今日 actividad 為：簽到活動")

    # 立即發送活動預告到簽到版（4）
    try:
        preset_config = context.bot_data.get("preset_config", {})
        if 4 in preset_config:
            topic = preset_config[4]
            messages = topic.get("messages", [])
            # 查找「週末狂歡預告」消息（第2條，索引1）
            if len(messages) >= 2:
                msg_data = messages[1]  # 第2條訊息
                keyboard = build_preset_keyboard(msg_data.get("buttons", []))
                text = msg_data.get("text", "")
                image_path = msg_data.get("image")

                if image_path:
                    from bot.utils.helpers import resolve_image_path
                    resolved = resolve_image_path(image_path)
                    if resolved and resolved.exists():
                        with open(resolved, "rb") as f:
                            await context.bot.send_photo(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=settings.TOPIC_CHECKIN,
                                photo=f,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                    else:
                        await context.bot.send_message(
                            chat_id=settings.GROUP_ID,
                            message_thread_id=settings.TOPIC_CHECKIN,
                            text=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                else:
                    await context.bot.send_message(
                        chat_id=settings.GROUP_ID,
                        message_thread_id=settings.TOPIC_CHECKIN,
                        text=text,
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                log_sent_message(settings.GROUP_ID, settings.TOPIC_CHECKIN, "text", text[:50])
                logger.info(f"[簽到版] 已發送週末狂歡預告")
    except Exception as e:
        logger.error(f"發送週末狂歡預告失敗: {e}")

    # 立即發送活動預告到簽到版（4）
    try:
        preset_config = context.bot_data.get("preset_config", {})
        if 4 in preset_config:
            topic = preset_config[4]
            messages = topic.get("messages", [])
            # 查找「週末狂歡預告」消息（第2條，索引1）
            if len(messages) >= 2:
                msg_data = messages[1]  # 第2條訊息
                keyboard = build_preset_keyboard(msg_data.get("buttons", []))
                text = msg_data.get("text", "")
                image_path = msg_data.get("image")

                if image_path:
                    from bot.utils.helpers import resolve_image_path
                    resolved = resolve_image_path(image_path)
                    if resolved and resolved.exists():
                        with open(resolved, "rb") as f:
                            await context.bot.send_photo(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=settings.TOPIC_CHECKIN,
                                photo=f,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                    else:
                        await context.bot.send_message(
                            chat_id=settings.GROUP_ID,
                            message_thread_id=settings.TOPIC_CHECKIN,
                            text=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                else:
                    await context.bot.send_message(
                        chat_id=settings.GROUP_ID,
                        message_thread_id=settings.TOPIC_CHECKIN,
                        text=text,
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                log_sent_message(settings.GROUP_ID, settings.TOPIC_CHECKIN, "text", text[:50])
                logger.info(f"[簽到版] 已發送週末狂歡預告")
    except Exception as e:
        logger.error(f"發送週末狂歡預告失敗: {e}")


def get_checkin_response_status() -> bool:
    """取得 Check-in 回應狀態"""
    global _checkin_response_received
    return _checkin_response_received


def reset_checkin_response() -> None:
    """重置 Check-in 回應狀態"""
    global _checkin_response_received
    _checkin_response_received = False



async def activity_reminder(context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    排程任務：19:45 發送活動前15分鐘提醒
    根據 _activity_type 決定發送內容和目標話題
    """
    global _activity_type

    # 辦小活動：發送「最後 15 分鐘」到聊天版（2）
    if _activity_type == "mini_game":
        try:
            text = (
                "🔥 最後 15 分鐘！你的積分加碼包準備好了嗎？\n\n"
                "還有最後 15 分鐘！今晚 8 點到 9 點，只要完成 【二簽】，直接領取 +4 積分！\n\n"
                "這可是升級您的娛樂額度、加速兌換發財金的最快捷徑。活動區已經準備好，就等您來挑戰！\n\n"
                "👇 現在就點擊下方按鈕進行簽到，為今晚的活動蓄力！\n"
                "⚠️ 溫馨提醒：二簽活動僅限 20:00-21:00，逾期不候，把握積分翻倍機會！\n"
                "━━━━━━━━━━━━━━"
            )
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🎰 直達活動區遊樂", url="https://t.me/KTLL_vip_1/295149")]
            ])
            await context.bot.send_message(
                chat_id=settings.GROUP_ID,
                message_thread_id=settings.TOPIC_CHAT,
                text=text,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
            log_sent_message(settings.GROUP_ID, settings.TOPIC_CHAT, "text", text[:50])
            logger.info(f"[聊天版] 已發送最後15分鐘提醒")
        except Exception as e:
            logger.error(f"發送最後15分鐘提醒失敗: {e}")

    # 簽到活動：發送「倒數15分鐘」到簽到版（4）
    elif _activity_type == "checkin":
        try:
            preset_config = context.bot_data.get("preset_config", {})
            if 4 in preset_config:
                topic = preset_config[4]
                messages = topic.get("messages", [])
                # 查找「最後15分鐘」消息（第4條，索引3）
                if len(messages) >= 4:
                    msg_data = messages[3]  # 第4條訊息
                    keyboard = build_preset_keyboard(msg_data.get("buttons", []))
                    text = msg_data.get("text", "")
                    image_path = msg_data.get("image")

                    if image_path:
                        from bot.utils.helpers import resolve_image_path
                        resolved = resolve_image_path(image_path)
                        if resolved and resolved.exists():
                            with open(resolved, "rb") as f:
                                await context.bot.send_photo(
                                    chat_id=settings.GROUP_ID,
                                    message_thread_id=settings.TOPIC_CHECKIN,
                                    photo=f,
                                    caption=text,
                                    reply_markup=keyboard,
                                    parse_mode="HTML",
                                )
                        else:
                            await context.bot.send_message(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=settings.TOPIC_CHECKIN,
                                text=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                                disable_web_page_preview=True,
                            )
                    else:
                        await context.bot.send_message(
                            chat_id=settings.GROUP_ID,
                            message_thread_id=settings.TOPIC_CHECKIN,
                            text=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                    log_sent_message(settings.GROUP_ID, settings.TOPIC_CHECKIN, "text", text[:50])
                    logger.info(f"[簽到版] 已發送倒數15分鐘提醒")
        except Exception as e:
            logger.error(f"發倒數15分鐘提醒失敗: {e}")
