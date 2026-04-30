# -*- coding: utf-8 -*-
"""
按鈕回調處理器
處理所有 InlineKeyboardButton 的 callback_data
"""
import json
import logging

from telegram import Update
from telegram.ext import ContextTypes

from bot.config.settings import settings
from bot.services.checkin import CheckinService, SigninResult
from bot.services.database import db
from bot.services.wheel import get_wheel_service
from bot.services.blacklist_service import blacklist_service
from bot.utils.helpers import (
    format_checkin_message,
    format_user_profile,
    format_wheel_prizes_message,
    log_sent_message,
)
from bot.utils.keyboards import (
    get_back_keyboard,
    get_channel_welcome_keyboard,
    get_checkin_result_keyboard,
    get_dice_menu_keyboard,
    get_main_menu_keyboard,
    get_osc_main_keyboard,
    get_spin_wheel_keyboard,
)
from bot.utils.message_logger import log_received_message

from bot.utils.features import get_feature_manager

logger = logging.getLogger(__name__)

# 載入功能管理器
features = get_feature_manager()


async def _answer_query(update: Update, text: str | None = None, show_alert: bool = False) -> None:
    """安全回應 callback query"""
    try:
        await update.callback_query.answer(text=text, show_alert=show_alert)
    except Exception as e:
        logger.debug(f"Callback query answer failed: {e}")


# ==================== 簽到相關回調 ====================

async def _edit_message_safe(query, text: str, reply_markup=None, parse_mode: str = "HTML"):
    """安全編輯訊息，自動判斷是否為媒體訊息（有照片/影片等）"""
    try:
        is_media = query.message.text is None

        # 檢查回覆鍵盤是否包含 web_app 按鈕（此類按鈕無法編輯）
        has_web_app = False
        if reply_markup and hasattr(reply_markup, 'inline_keyboard'):
            for row in reply_markup.inline_keyboard:
                for btn in row:
                    if hasattr(btn, 'web_app') and btn.web_app:
                        has_web_app = True
                        break
                if has_web_app:
                    break

        if has_web_app:
            # 包含 web_app 按鈕時，發送新訊息而非編輯
            raise ValueError("Message contains web_app buttons, cannot edit. Use send_message instead.")

        if is_media:
            await query.edit_message_caption(caption=text, reply_markup=reply_markup, parse_mode=parse_mode)
        else:
            await query.edit_message_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)

    except Exception as e:
        error_msg = str(e)
        # 如果是按鈕類型錯誤或 web_app 相關，發送新訊息
        if "Button_type_invalid" in error_msg or "web_app" in error_msg or "Button_type" in error_msg:
            logger.warning(f"編輯訊息失败（按鈕類型不支持），改用發送新訊息: {error_msg[:100]}")
            try:
                # 使用 query.message.bot 發送新訊息到相同聊天室和話題
                await query.message.bot.send_message(
                    chat_id=query.message.chat.id,
                    message_thread_id=query.message.message_thread_id,
                    text=text,
                    reply_markup=reply_markup,
                    parse_mode=parse_mode,
                )
            except Exception as e2:
                logger.error(f"發送新訊息也失敗: {e2}")
                # 最後嘗試無按鈕發送
                try:
                    await query.message.bot.send_message(
                        chat_id=query.message.chat.id,
                        message_thread_id=query.message.message_thread_id,
                        text=text,
                        parse_mode=parse_mode,
                    )
                except Exception as e3:
                    logger.error(f"發送無按鈕訊息也失敗: {e3}")
        else:
            logger.error(f"編輯訊息失敗: {e}")
            # 其他錯誤，嘗試回覆新訊息
            try:
                await query.message.reply_text(text=text, reply_markup=reply_markup, parse_mode=parse_mode)
            except Exception as e2:
                logger.error(f"回覆訊息也失敗: {e2}")


async def do_signin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 📆今日簽到 按鈕點擊"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    # 檢查簽到功能是否啟用
    if not features.get("checkin", True):
        await _edit_message_safe(query, "❌ <b>簽到功能目前已關閉</b>", get_back_keyboard())
        logger.info(f"用戶 {user.first_name} {user.id} 嘗試簽到但功能已關閉")
        return

    result, data = await CheckinService.perform_signin(user.id, user.username)

    if result == SigninResult.SUCCESS:
        text = format_checkin_message(
            user.first_name, user.id,
            data["gained"], data["streak"], data["points"],
            success=True,
        )
        keyboard = get_checkin_result_keyboard(data["streak"])
    elif result == SigninResult.ALREADY_SIGNED:
        text = format_checkin_message(
            user.first_name, user.id,
            0, data["streak"], data["points"],
            success=False,
        )
        keyboard = get_checkin_result_keyboard(data["streak"])
    else:
        text = "<b>❌ 簽到處理失敗，請稍後重試</b>"
        keyboard = get_back_keyboard()

    await _edit_message_safe(query, text, keyboard)
    logger.info(f"用戶 {user.first_name} {user.id} 點擊簽到按鈕，結果: {result.value}")


async def signin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 ✈️前往簽到 按鈕（簡單引導）"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)

    # 檢查簽到功能是否啟用
    if not features.get("checkin", True):
        await _edit_message_safe(query, "❌ <b>簽到功能目前已關閉</b>", get_back_keyboard())
        logger.info(f"用戶 {query.from_user.first_name} {query.from_user.id} 嘗試前往簽到但功能已關閉")
        return

    text = (
        "🌟 <b>每日簽到，好禮轉不停！</b>\n\n"
        "每日登入領點數，連續簽到積分多更多\n"
        "每滿 20 積分，即可轉動輪盤乙次\n\n"
        "⚠️ 斷簽歸零：記得天天來，中斷一天積分重算\n"
        "👇 點擊下方按鈕即可簽到"
    )
    keyboard = get_checkin_result_keyboard()
    await _edit_message_safe(query, text, keyboard)


async def start_checkin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 📆開始簽到（從頻道引導過來）"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    # 檢查簽到功能是否啟用
    if not features.get("checkin", True):
        await _edit_message_safe(query, "❌ <b>簽到功能目前已關閉</b>", get_back_keyboard())
        logger.info(f"用戶 {user.first_name} {user.id} 嘗試從頻道簽到但功能已關閉")
        return

    # 發送簽到版內容到群組簽到版
    preset_config = context.bot_data.get("preset_config", {})
    from bot.utils.config_loader import get_current_topic_message
    from bot.utils.keyboards import build_preset_keyboard
    from bot.utils.helpers import resolve_image_path

    msg_data = get_current_topic_message(preset_config, settings.TOPIC_CHECKIN)

    if msg_data and msg_data.get("text"):
        text = msg_data["text"]
        keyboard = build_preset_keyboard(msg_data.get("buttons", []))
        image_path = msg_data.get("image")
    else:
        text = (
            "🌟 每日簽到，好禮轉不停！\n\n"
            "每日登入領點數，連續簽到積分多更多\n"
            "每滿 20 積分，即可轉動輪盤乙次\n\n"
            "⚠️ 斷簽歸零：記得天天來，中斷一天積分重算\n"
            "👇 點擊底部按鈕即可簽到"
        )
        keyboard = None
        image_path = None

    try:
        # 如果有圖片，發送照片（說明文字為 caption）
        if image_path:
            resolved = resolve_image_path(image_path)
            if resolved and resolved.exists():
                with open(resolved, "rb") as f:
                    msg = await context.bot.send_photo(
                        chat_id=settings.GROUP_ID,
                        message_thread_id=settings.TOPIC_CHECKIN,
                        photo=f,
                        caption=text,
                        reply_markup=keyboard,
                        parse_mode="HTML",
                    )
                    logger.info(
                        f"📤 [簽到引導-照片] 用戶={user.id}({user.first_name}) | "
                        f"聊天室={settings.GROUP_ID} | 話題={settings.TOPIC_CHECKIN} | "
                        f"訊息ID={msg.message_id} | 圖片={image_path} | "
                        f"文字前50字: {text[:50]!r}"
                    )
            else:
                # 圖片不存在，發送純文字
                msg = await context.bot.send_message(
                    chat_id=settings.GROUP_ID,
                    message_thread_id=settings.TOPIC_CHECKIN,
                    text=text,
                    reply_markup=keyboard,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )
                logger.info(
                    f"📤 [簽到引導-文字] 用戶={user.id}({user.first_name}) | "
                    f"聊天室={settings.GROUP_ID} | 話題={settings.TOPIC_CHECKIN} | "
                    f"訊息ID={msg.message_id}（圖片不存在，改發文字）| "
                    f"文字前50字: {text[:50]!r}"
                )
        else:
            # 無圖片，發送純文字
            msg = await context.bot.send_message(
                chat_id=settings.GROUP_ID,
                message_thread_id=settings.TOPIC_CHECKIN,
                text=text,
                reply_markup=keyboard,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
            logger.info(
                f"📤 [簽到引導-文字] 用戶={user.id}({user.first_name}) | "
                f"聊天室={settings.GROUP_ID} | 話題={settings.TOPIC_CHECKIN} | "
                f"訊息ID={msg.message_id} | "
                f"文字前50字: {text[:50]!r}"
            )
        logger.info(f"✅ 用戶 {user.first_name} {user.id} 透過頻道引導進入簽到區")
    except Exception as e:
        logger.error(f"❌ [發送簽到引導訊息失敗] 用戶={user.id} | 錯誤: {e}")
        await _answer_query(update, "操作失敗，請重試", show_alert=True)


# ==================== 輪盤相關回調 ====================

async def spin_wheel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 🎲幸運輪盤 / 🚩轉動輪盤 按鈕點擊"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    # 檢查輪盤功能是否啟用
    if not features.get("wheel", True):
        await _edit_message_safe(query, "❌ <b>幸運輪盤功能目前已關閉</b>", get_back_keyboard())
        logger.info(f"用戶 {user.first_name} {user.id} 嘗試轉盤但功能已關閉")
        return

    wheel = get_wheel_service()
    result = await wheel.perform_spin(user.id)

    if result.success:
        keyboard = get_spin_wheel_keyboard()
        await _edit_message_safe(query, result.message, keyboard)
        logger.info(f"用戶 {user.first_name} {user.id} 轉盤獲得 {result.prize}，剩餘 {result.points_after} 點")
    else:
        # 積分不足或其他錯誤，在新訊息中回覆（包含返回主選單）
        keyboard = get_back_keyboard()
        await _edit_message_safe(query, result.message, keyboard)
        logger.info(f"用戶 {user.first_name} {user.id} 轉盤失敗: {result.message}")


async def points_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理積分功能說明按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)

    # 檢查輪盤功能是否啟用
    if not features.get("wheel", True):
        await _edit_message_safe(query, "❌ <b>幸運輪盤功能目前已關閉</b>", get_back_keyboard())
        logger.info(f"用戶 {query.from_user.first_name} {query.from_user.id} 查看積分說明但功能已關閉")
        return

    text = format_wheel_prizes_message()
    keyboard = get_spin_wheel_keyboard()
    await _edit_message_safe(query, text, keyboard)


async def profile_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 👤個人詳情 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    # 查詢使用者資料
    user_data = await db.get_user(user.id)
    if user_data is None:
        user_data = await db.create_user(user.id, user.username)

    text = format_user_profile(user_data)
    keyboard = get_back_keyboard()
    await _edit_message_safe(query, text, keyboard)
    logger.info(f"用戶 {user.first_name} {user.id} 查看個人詳情")


# ==================== 導航回調 ====================

async def back_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 ⬅️返回上頁 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)

    text = (
        "🌟 <b>驗證成功！</b>\n"
        "每日簽到，好禮轉不停！\n\n"
        "每日登入領點數，連續簽到積分多更多\n"
        "每滿 20 積分，即可轉動輪盤乙次\n\n"
        "⚠️ 斷簽歸零：記得天天來，中斷一天積分重算\n"
        "👇 點擊按鈕即可簽到"
    )
    keyboard = get_checkin_result_keyboard()
    await _edit_message_safe(query, text, keyboard)


async def back_to_main_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 🔙返回主選單 按鈕（發送當前話題的最新圖文，類似 /adsup 的先刪後發）"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    # 嘗試刪除當前訊息（類似 /adsup 行為）
    try:
        await query.message.delete()
    except Exception as e:
        logger.debug(f"無法刪除返回主選單的訊息: {e}")
        # 刪除失敗沒關係，後續仍會發送新訊息

    # 獲取當前訊息所在的話題 ID
    current_topic_id = query.message.message_thread_id

    # 如果不在話題中（例如私聊），則返回通用主選單
    if not current_topic_id:
        text = (
            f"👋 歡迎使用 <b>☻ OSC 智能機器人</b>\n\n"
            f"🆔 您的 Telegram ID：<code>{user.id}</code>\n\n"
            f"請選擇您要執行的操作："
        )
        has_account = False
        try:
            user_data = await db.get_user(user.id)
            if user_data and user_data.osc_username:
                has_account = True
        except Exception:
            pass
        keyboard = get_osc_main_keyboard(has_account)
        await context.bot.send_message(
            chat_id=query.message.chat.id,
            text=text,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        logger.info(f"用戶 {user.first_name} {user.id} 返回主選單（私聊）")
        return

    # 使用统一的预设配置加载函数
    from bot.utils.config_loader import load_preset_config
    preset_config = load_preset_config()
    topic_data = preset_config.get(current_topic_id)

    if not topic_data:
        logger.warning(f"[返回主選單] 找不到話題 {current_topic_id} 的配置")
        text = (
            f"👋 歡迎使用 <b>☻ OSC 智能機器人</b>\n\n"
            f"🆔 您的 Telegram ID：<code>{user.id}</code>\n\n"
            f"請選擇您要執行的操作："
        )
        has_account = False
        try:
            user_data = await db.get_user(user.id)
            if user_data and user_data.osc_username:
                has_account = True
        except Exception:
            pass
        keyboard = get_osc_main_keyboard(has_account)
        await context.bot.send_message(
            chat_id=query.message.chat.id,
            text=text,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        return

    # 提取消息列表（支持 messages / variants / 單消息）
    messages = topic_data.get("messages", [])
    if not messages:
        messages = topic_data.get("variants", [])
    if not messages and ("text" in topic_data or "html_content" in topic_data):
        messages = [topic_data]

    if not messages:
        logger.warning(f"[返回主選單] 話題 {current_topic_id} 無消息內容")
        text = (
            f"👋 歡迎使用 <b>☻ OSC 智能機器人</b>\n\n"
            f"🆔 您的 Telegram ID：<code>{user.id}</code>\n\n"
            f"請選擇您要執行的操作："
        )
        has_account = False
        try:
            user_data = await db.get_user(user.id)
            if user_data and user_data.osc_username:
                has_account = True
        except Exception:
            pass
        keyboard = get_osc_main_keyboard(has_account)
        await context.bot.send_message(
            chat_id=query.message.chat.id,
            text=text,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        return

    # 從數據庫獲取當前話題的索引（最新顯示的圖文）
    try:
        current_idx = await db.get_topic_index(current_topic_id)
    except Exception:
        current_idx = 0

    if current_idx >= len(messages):
        current_idx = 0

    msg_data = messages[current_idx]

    # 處理文本
    text = msg_data.get("html_content") or msg_data.get("text", "")
    if text:
        text = text.replace('<br>', '\n').replace('<BR>', '\n')
    if not text:
        text = " "

    # 根據話題類型選擇鍵盤（固定不變）
    if current_topic_id == settings.TOPIC_CHECKIN:
        keyboard = get_checkin_result_keyboard()
    elif current_topic_id == settings.TOPIC_DICE:
        keyboard = get_dice_menu_keyboard()
    elif current_topic_id == settings.TOPIC_GAMBLE:
        keyboard = get_back_keyboard()
    elif current_topic_id == settings.TOPIC_AD:
        keyboard = build_preset_keyboard(msg_data.get("buttons", []))
    else:  # TOPIC_CHAT 或其他
        has_account = False
        try:
            user_data = await db.get_user(user.id)
            if user_data and user_data.osc_username:
                has_account = True
        except Exception:
            pass
        keyboard = get_osc_main_keyboard(has_account)

    # 直接發送新訊息到相同話題
    try:
        await context.bot.send_message(
            chat_id=query.message.chat.id,
            message_thread_id=current_topic_id,
            text=text,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"發送回主選單訊息失敗: {e}")
        # 嘗試不指定話題發送
        try:
            await context.bot.send_message(
                chat_id=query.message.chat.id,
                text=text,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
        except Exception as e2:
            logger.error(f"發送無話題訊息也失敗: {e2}")

    logger.info(f"用戶 {user.first_name} {user.id} 返回主選單（話題 {current_topic_id}，索引 {current_idx}）")


# ==================== OSC 功能回調 ====================

async def call_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 📋呼叫選單 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    text = (
        f"📋 <b>☻ OSC 智能機器人 - 主選單</b>\n\n"
        f"請選擇您要執行的操作："
    )

    has_account = False
    try:
        user_data = await db.get_user(user.id)
        if user_data and user_data.osc_username:
            has_account = True
    except Exception:
        pass

    keyboard = get_osc_main_keyboard(has_account)
    await _edit_message_safe(query, text, keyboard)
    logger.info(f"用戶 {user.first_name} {user.id} 呼叫主選單")


async def my_account_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 📋我的帳號 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    user_data = await db.get_user(user.id)
    if user_data is None:
        user_data = await db.create_user(user.id, user.username)

    if user_data.osc_username:
        text = (
            f"<b>👤 會員資訊</b>\n\n"
            f"🆔 Telegram ID：<code>{user.id}</code>\n"
            f"👤 會員帳號：<code>{user_data.osc_username}</code>\n"
            f"🔑 會員密碼：<code>{user_data.osc_password}</code>\n"
            f"💎 會員等級：Normal\n"
            f"💰 會員餘額：<code>{user_data.osc_balance} USDT</code>\n\n"
            f"📊 更新時間：{__import__('datetime').datetime.now().strftime('%Y/%m/%d %H:%M:%S')}"
        )
        keyboard = get_osc_main_keyboard(has_osc_account=True)
    else:
        text = (
            f"<b>👤 會員資訊</b>\n\n"
            f"🆔 Telegram ID：<code>{user.id}</code>\n"
            f"👤 會員帳號：<b>尚未綁定</b>\n\n"
            f"<i>💡 提示：請先註冊並綁定 OSC 帳號以查看完整資訊</i>"
        )
        keyboard = get_osc_main_keyboard(has_osc_account=False)

    await _edit_message_safe(query, text, keyboard)
    logger.info(f"用戶 {user.first_name} {user.id} 查看我的帳號")


async def bind_account_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 🔗綁定帳號 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)

    text = (
        "<b>🔗 綁定 OSC 帳號</b>\n\n"
        "綁定後可同步您的餘額與遊戲數據！\n\n"
        "<b>綁定方式：</b>\n"
        "1️⃣ 點擊下方「📝 綁定指引」查看詳細步驟\n"
        "2️⃣ 完成綁定後即可在此查看完整資訊\n\n"
        "<i>💡 提醒：如果還沒有註冊，請先註冊帳號</i>"
    )
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📝綁定指引", url="https://t.me/osc_support")],
        [InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main")],
    ])
    await _edit_message_safe(query, text, keyboard)


async def invite_friends_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 💌邀請好友 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)
    user = query.from_user

    invite_link = f"https://t.me/{context.bot.username}?start=invite-{user.id}"

    text = (
        f"💌 <b>邀請好友賺取佣金</b>\n\n"
        f"━━━━━━━━━━━━━━━\n\n"
        f"🚀 邀請您的好友，好友所有有效投注，您皆可獲得高額佣金返利！\n\n"
        f"🔗 您的專屬邀請連結：\n"
        f"<code>{invite_link}</code>\n\n"
        f"<i>💡 點擊上方連結即可複製，發送給好友即可建立代理關係</i>\n\n"
        f"━━━━━━━━━━━━━━━\n\n"
        f"📊 當前累計邀請人數：查詢中...\n"
        f"💰 待領取佣金：0 USDT"
    )
    keyboard = get_back_keyboard()
    await _edit_message_safe(query, text, keyboard)
    logger.info(f"用戶 {user.first_name} {user.id} 查看邀請好友")


# ==================== 骰子版回調 ====================

async def create_dice_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 🎲創建對戰 按鈕"""
    query = update.callback_query
    # 檢查骰子功能是否啟用
    if not features.get("dice", True):
        await _answer_query(update, "❌ 骰子對戰功能目前已關閉", show_alert=True)
        return

    await _answer_query(update, "敬請期待！骰子對戰功能即將上線 🎲", show_alert=True)
    # 功能未開放，返回骰子版選單（有返回主選單按鈕）
    text = (
        "<b>🎲 骰子對戰</b>\n\n"
        "🎮 此功能目前正在開發中，敬請期待！\n\n"
        "👇 請選擇其他操作或返回主選單"
    )
    keyboard = get_dice_menu_keyboard()
    await _edit_message_safe(query, text, keyboard)


async def check_blacklist_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 🚫黑單查詢 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)

    # 檢查黑名單查詢功能是否啟用
    if not features.get("blacklist_query", True):
        await _edit_message_safe(query, "❌ <b>黑名單查詢功能目前已關閉</b>", get_dice_menu_keyboard())
        logger.info(f"用戶 {query.from_user.first_name} {query.from_user.id} 嘗試查詢黑名單但功能已關閉")
        return

    # 發送黑名單內容
    await blacklist_service.send_blacklist(context.bot)

    text = (
        "<b>🚫 黑名單查詢</b>\n\n"
        "已將最新黑名單發送至黑單版！\n\n"
        "如需查詢特定人員，請輸入 ID 或名稱。"
    )
    keyboard = get_back_keyboard()
    await _edit_message_safe(query, text, keyboard)


async def history_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 📈歷史戰績 按鈕"""
    query = update.callback_query
    # 檢查骰子功能是否啟用
    if not features.get("dice", True):
        await _answer_query(update, "❌ 骰子對戰功能目前已關閉", show_alert=True)
        return

    await _answer_query(update, "歷史戰績功能即將上線 📊", show_alert=True)
    # 功能未開放，返回骰子版選單（有返回主選單按鈕）
    text = (
        "<b>📈 歷史戰績</b>\n\n"
        "📊 此功能目前正在開發中，敬請期待！\n\n"
        "👇 請選擇其他操作或返回主選單"
    )
    keyboard = get_dice_menu_keyboard()
    await _edit_message_safe(query, text, keyboard)


async def rules_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 📃規則說明 按鈕"""
    log_received_message(update, context)
    query = update.callback_query
    await _answer_query(update)

    # 檢查骰子功能是否啟用
    if not features.get("dice", True):
        await _edit_message_safe(query, "❌ <b>骰子對戰功能目前已關閉</b>", get_dice_menu_keyboard())
        logger.info(f"用戶 {query.from_user.first_name} {query.from_user.id} 嘗試查看規則但功能已關閉")
        return

    text = (
        "<b>🎲 骰子遊戲規則</b>\n\n"
        "<b>📌 遊戲模式</b>\n"
        "• 🎲單場遊戲 - 單場對決\n"
        "• 🎲五場連戰 - 五場連戰\n"
        "• 🎲包台半小時 - 30分鐘無限對戰\n\n"
        "<b>📌 遊戲人數</b>\n"
        "• 2️⃣雙人遊戲\n"
        "• 👪三人遊戲\n"
        "• 🤸‍♂️五人遊戲\n\n"
        "<b>📌 娛樂方式</b>\n"
        "• 🎲單顆大小 - 比大或比小\n"
        "• 💣紅黑單雙 - 紅黑單雙猜測\n"
        "• 🐮骰子牛牛 - 經典牛牛玩法\n\n"
        "<b>💰 公積金機制</b>\n"
        "每場收取下注籌碼的 10% 作為公積金。\n"
        "集滿 100 即發紅包！"
    )
    keyboard = get_dice_menu_keyboard()
    await _edit_message_safe(query, text, keyboard)


# ==================== 底部選單處理 ====================

async def handle_menu_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理用戶點擊底部選單按鈕（ReplyKeyboardMarkup）"""
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat
    text = update.message.text

    if text == "📋呼叫選單":
        menu_text = (
            "📋 <b>☻ OSC 智能機器人 - 主選單</b>\n\n"
            "請選擇您要執行的操作："
        )
        has_account = False
        try:
            user_data = await db.get_user(user.id)
            if user_data and user_data.osc_username:
                has_account = True
        except Exception:
            pass

        msg = await context.bot.send_message(
            chat_id=chat.id,
            text=menu_text,
            reply_markup=get_osc_main_keyboard(has_account),
            parse_mode="HTML",
        )
        log_sent_message(chat.id, None, "text", menu_text[:50], f"Message ID: {msg.message_id}")

    elif text == "📆今日簽到":
        # 私聊：引导前往群组签到版（不直接签到）
        if chat.type == "private":
            guide_text = (
                "📌 <b>請到群組簽到版進行簽到</b>\n\n"
                "🔹 點擊下方按鈕直接進入簽到版\n"
                "🔹 進入後點擊 📆<b>今日簽到</b> 按鈕完成簽到\n\n"
                "✅ 簽到後可在簽到版查看積分與輪盤"
            )
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("🚀 前往簽到版", url="https://t.me/KTLL_vip_1/295149")],
            ])
            await context.bot.send_message(
                chat_id=chat.id,
                text=guide_text,
                reply_markup=keyboard,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )
            log_sent_message(chat.id, None, "text", "引導前往簽到版")
            logger.info(f"[私聊] 用戶 {user.first_name} {user.id} 點擊今日簽到，已導引至群組")
        else:
            # 群組中直接执行签到
            result, data = await CheckinService.perform_signin(user.id, user.username)

            if result == SigninResult.SUCCESS:
                sign_text = format_checkin_message(
                    user.first_name, user.id,
                    data["gained"], data["streak"], data["points"],
                    success=True,
                )
            elif result == SigninResult.ALREADY_SIGNED:
                sign_text = format_checkin_message(
                    user.first_name, user.id,
                    0, data["streak"], data["points"],
                    success=False,
                )
            else:
                sign_text = "<b>❌ 簽到處理失敗，請稍後重試</b>"

            keyboard = get_checkin_result_keyboard(data.get("streak", 1))

            await context.bot.send_message(
                chat_id=settings.GROUP_ID,
                message_thread_id=settings.TOPIC_CHECKIN,
                text=sign_text,
                reply_markup=keyboard,
                parse_mode="HTML",
            )
            log_sent_message(settings.GROUP_ID, settings.TOPIC_CHECKIN, "text", sign_text[:50])
            logger.info(f"[群組] 用戶 {user.first_name} {user.id} 在簽到版完成簽到")

    elif text == "💌邀請好友":
        invite_link = f"https://t.me/{context.bot.username}?start=invite-{user.id}"

        msg = await context.bot.send_message(
            chat_id=chat.id,
            text=(
                f"💌 <b>邀請好友賺取佣金</b>\n\n"
                f"━━━━━━━━━━━━━━━\n\n"
                f"🚀 邀請您的好友，好友所有有效投注，您皆可獲得高額佣金返利！\n\n"
                f"🔗 您的專屬邀請連結：\n"
                f"<code>{invite_link}</code>\n\n"
                f"<i>💡 點擊上方連結即可複製，發送給好友即可建立代理關係</i>\n\n"
                f"━━━━━━━━━━━━━━━\n\n"
                f"📊 當前累計邀請人數：查詢中...\n"
                f"💰 待領取佣金：0 USDT"
            ),
            parse_mode="HTML",
        )
        log_sent_message(chat.id, None, "text", "💌 邀請好友", f"Message ID: {msg.message_id}")
        logger.info(f"[私聊] 用戶 {user.first_name} {user.id} 查看邀請好友")

    else:
        logger.debug(f"收到未知選單文字: {text}")