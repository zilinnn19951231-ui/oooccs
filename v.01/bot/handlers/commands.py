
"""
指令處理器
處理所有斜線指令：start, help, sign, adsup, all_ads 等
"""
import json
import logging
from datetime import datetime
from typing import TYPE_CHECKING

from telegram import Update
from telegram.ext import ContextTypes

# 类型检查时避免循环导入
if TYPE_CHECKING:
    from telegram import Bot

from bot.config.settings import settings
from bot.services.ads import ad_service
from bot.services.checkin import CheckinService, SigninResult
from bot.services.database import db
from bot.services.blacklist_service import blacklist_service
from bot.services.wheel import get_wheel_service
from bot.utils.helpers import (
    format_checkin_message,
    get_help_text,
    log_sent_message,
    resolve_image_path,
    safe_delete_message,
)
from bot.utils.keyboards import (
    build_preset_keyboard,
    get_back_keyboard,
    get_channel_welcome_keyboard,
    get_checkin_result_keyboard,
    get_dice_menu_keyboard,
    get_main_menu_keyboard,
    get_osc_main_keyboard,
    get_verification_keyboard,
)
from bot.utils.config_loader import (
    get_current_topic_message,
    load_preset_config,
    rotate_topic_message,
)
from bot.utils.features import get_feature_manager
from bot.utils.message_logger import log_received_message

logger = logging.getLogger(__name__)

# 載入功能設定
features = get_feature_manager()


# ==================== 通用指令 ====================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /start 指令處理
    根據不同聊天環境（私聊/群組/話題）顯示對應內容
    """
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    # 機器人靜音檢查
    if settings.is_muted():
        logger.debug(f"機器人處於靜音狀態，忽略 /start")
        return

    # === 私聊：發送底部選單 ===
    if chat.type == "private":
        text = (
            "👋 歡迎使用 <b>☻ OSC 智能機器人</b>\n\n"
            f"🆔 您的 Telegram ID：<code>{user.id}</code>\n\n"
            "請點擊下方選單按鈕開始："
        )

        await context.bot.send_message(
            chat_id=chat.id,
            text=text,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="HTML",
        )
        await context.bot.send_message(
            chat_id=chat.id,
            text="🔰 請點擊下方按鈕關注頻道：",
            reply_markup=get_channel_welcome_keyboard(),
        )
        
        # 發送驗證訊息並自動刪除（使用者輸入 /start 後立刻刪除）
        verify_text = (
            "👋 歡迎使用 <b>☻ OSC 智能機器人</b>\n\n"
            f"🆔 您的 Telegram ID：<code>{user.id}</code>\n\n"
            "請點擊下方按鈕關注頻道："
        )
        verify_msg = await context.bot.send_message(
            chat_id=chat.id,
            text=verify_text,
            reply_markup=get_channel_welcome_keyboard(),
            parse_mode="HTML",
        )
        # 記錄訊息 ID 以便後續刪除
        context.user_data["verify_msg_id"] = verify_msg.message_id
        
        # 嘗試刪除之前的驗證訊息（如果存在）
        try:
            if "old_verify_msg_id" in context.user_data:
                old_msg_id = context.user_data["old_verify_msg_id"]
                await context.bot.delete_message(
                    chat_id=chat.id,
                    message_id=old_msg_id,
                )
        except Exception:
            pass
        
        # 更新舊的驗證訊息 ID
        context.user_data["old_verify_msg_id"] = verify_msg.message_id
        
        log_sent_message(chat.id, None, "text", text[:50])
        logger.info(f"[私聊] 用戶 {user.first_name} {user.id} 觸發 /start")
        return

    # === 群組話題處理 ===
    if chat.id != settings.GROUP_ID:
        return

    thread_id = update.message.message_thread_id if update.message else None

    # 博彩版
    if thread_id == settings.TOPIC_GAMBLE:
        await _send_topic_content(
            update, context, settings.TOPIC_GAMBLE,
            "⚡️ 歡迎來到博彩版\n\n請發送廣告或查看相關推廣資訊。",
        )
        return

    # 簽到版
    if thread_id == settings.TOPIC_CHECKIN:
        await _send_topic_content(
            update, context, settings.TOPIC_CHECKIN,
            "🌟 每日簽到，好禮轉不停！\n\n"
            "每日登入領點數，連續簽到積分多更多\n"
            "每滿 20 積分，即可轉動輪盤乙次\n\n"
            "⚠️ 斷簽歸零：記得天天來，中斷一天積分重算\n"
            "👇 點擊底部按鈕即可簽到",
        )
        return

    # 骰子版
    if thread_id == settings.TOPIC_DICE:
        await _send_topic_content(
            update, context, settings.TOPIC_DICE,
            "🎲 歡迎來到骰子娛樂場\n\n"
            "支援單場、五場連戰、包台半小時三種遊戲模式。\n"
            "支援雙人、三人、五人競賽三種人數配對。\n"
            "支援單顆、紅黑單雙、骰子牛牛三種娛樂方式。",
            use_dice_keyboard=True,
        )
        return

    # 黑單版
    if thread_id == settings.TOPIC_BLACKLIST:
        await _send_topic_content(
            update, context, settings.TOPIC_BLACKLIST,
            "⚠️ 歡迎來到台水群 - 全網黑名單公告版\n\n"
            "本群宗旨：揭露全網交易風險，保護每一位玩家權益。\n\n"
            "【入群須知】\n\n"
            "本版僅供「黑名單查詢」與「避雷」使用。\n\n"
            "嚴禁任何私下交易與廣告發布，違者直接永久封禁。\n\n"
            "若有發現黑單，請提供完整的「對話截圖」與「匯款紀錄」，經核實後即刻入庫。\n\n"
            "📌 查詢功能：\n"
            "請直接輸入目標 ID 或名稱，或是點擊下方按鈕查看最新通緝名單。",
        )
        return

    # 聊天版（或其他話題）
    if thread_id == settings.TOPIC_CHAT or thread_id is not None:
        # 發送聊天版內容
        preset_config = context.bot_data.get("preset_config", {})
        msg_data = get_current_topic_message(preset_config, settings.TOPIC_CHAT)

        if msg_data and msg_data.get("text"):
            text = msg_data["text"]
            keyboard = build_preset_keyboard(msg_data.get("buttons", []))
            image = msg_data.get("image")

            if image:
                resolved = resolve_image_path(image)
                if resolved and resolved.exists():
                    with open(resolved, "rb") as f:
                        await context.bot.send_photo(
                            chat_id=chat.id,
                            message_thread_id=thread_id,
                            photo=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                        )
                else:
                    await context.bot.send_message(
                        chat_id=chat.id,
                        message_thread_id=thread_id,
                        text=text,
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
            else:
                await context.bot.send_message(
                    chat_id=chat.id,
                    message_thread_id=thread_id,
                    text=text,
                    reply_markup=keyboard,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )

            # 輪播到下一則
            if settings.TOPIC_CHAT in preset_config:
                next_idx = rotate_topic_message(preset_config, settings.TOPIC_CHAT)
                await db.save_topic_index(settings.TOPIC_CHAT, next_idx)

        logger.info(f"[話題{thread_id}] 用戶 {user.first_name} {user.id} 觸發 /start")


async def _send_topic_content(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    topic_id: int,
    fallback_text: str,
    use_dice_keyboard: bool = False,
) -> None:
    """輔助函數：發送話題內容"""
    chat = update.effective_chat
    thread_id = update.message.message_thread_id if update.message else None
    preset_config = context.bot_data.get("preset_config", {})

    msg_data = get_current_topic_message(preset_config, topic_id)

    if msg_data and msg_data.get("text"):
        text = msg_data["text"]
        if use_dice_keyboard:
            keyboard = get_dice_menu_keyboard()
        else:
            keyboard = build_preset_keyboard(msg_data.get("buttons", []))
        image = msg_data.get("image")
    else:
        text = fallback_text
        keyboard = build_preset_keyboard([])
        image = None
        logger.warning(f"話題 {topic_id} 文宣為空，使用預設內容")

    try:
        if image:
            resolved = resolve_image_path(image)
            if resolved and resolved.exists():
                if resolved.suffix.lower() in (".mov", ".mp4"):
                    with open(resolved, "rb") as f:
                        msg = await context.bot.send_video(
                            chat_id=chat.id,
                            message_thread_id=thread_id,
                            video=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                        )
                else:
                    with open(resolved, "rb") as f:
                        msg = await context.bot.send_photo(
                            chat_id=chat.id,
                            message_thread_id=thread_id,
                            photo=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                        )
            else:
                msg = await context.bot.send_message(
                    chat_id=chat.id,
                    message_thread_id=thread_id,
                    text=text,
                    reply_markup=keyboard,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )
        else:
            msg = await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=thread_id,
                text=text,
                reply_markup=keyboard,
                parse_mode="HTML",
                disable_web_page_preview=True,
            )

        log_sent_message(chat.id, thread_id, "text" if not image else "media", text[:50])

        # 輪播到下一則
        if topic_id in preset_config:
            messages = preset_config[topic_id].get("messages", [])
            if len(messages) > 1:
                next_idx = rotate_topic_message(preset_config, topic_id)
                await db.save_topic_index(topic_id, next_idx)

    except Exception as e:
        logger.error(f"發送話題 {topic_id} 內容失敗: {e}")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 /help 指令"""
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    help_text = get_help_text()

    await context.bot.send_message(
        chat_id=chat.id,
        message_thread_id=update.message.message_thread_id if update.message else None,
        text=help_text,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )
    log_sent_message(chat.id, update.message.message_thread_id if update.message else None, "text", "使用教程")
    logger.info(f"[話題{update.message.message_thread_id if update.message else None}] 用戶 {user.first_name} {user.id} 觸發 /help")


async def sign_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 /sign 指令"""
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    # 檢查功能是否啟用
    if not features.get("checkin", True):
        await context.bot.send_message(
            chat_id=chat.id,
            text="❌ <b>簽到功能目前已關閉</b>",
            parse_mode="HTML",
        )
        logger.info(f"用戶 {user.first_name} {user.id} 嘗試簽到但功能已關閉")
        return

    await safe_delete_message(update)

    # 私聊：引导前往群组签到版
    if chat.type == "private":
        text = (
            "📌 請切换到群組 environment 進行簽到！\n\n"
            "🔹 進入群組後，點擊 📆<b>今日簽到</b> 按鈕即可完成簽到\n"
            "🔹 或直接在群組輸入 /sign 指令\n\n"
            "👉 群組連結：https://t.me/KTLL_vip_1/"
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🚀 前往簽到版", url="https://t.me/KTLL_vip_1/295149")],
        ])
        await context.bot.send_message(
            chat_id=chat.id,
            text=text,
            reply_markup=keyboard,
            parse_mode="HTML",
            disable_web_page_preview=True,
        )
        log_sent_message(chat.id, None, "text", "引導前往簽到版")
        logger.info(f"[私聊] 用戶 {user.first_name} {user.id} 觸發 /sign，已導引至群組")
        return

    # 群組：檢查是否在簽到版話題
    if chat.id != settings.GROUP_ID:
        return

    thread_id = update.message.message_thread_id if update.message else None
    if thread_id != settings.TOPIC_CHECKIN and thread_id is not None:
        msg = await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=thread_id,
            text="<b>⚠️ 請在簽到版或私訊中執行此指令</b>",
            parse_mode="HTML",
        )
        log_sent_message(chat.id, thread_id, "text", "請在簽到版執行")
        return

    # 在簽到版话题执行签到
    result, data = await CheckinService.perform_signin(user.id, user.username)
    # ... 后续代码保持不变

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

    else:  # ERROR
        text = "<b>❌ 簽到處理失敗，請稍後重試</b>"
        keyboard = get_back_keyboard()

    target_chat = chat.id if chat.type == "private" else settings.GROUP_ID
    target_thread = None if chat.type == "private" else settings.TOPIC_CHECKIN

    await context.bot.send_message(
        chat_id=target_chat,
        message_thread_id=target_thread,
        text=text,
        reply_markup=keyboard,
        parse_mode="HTML",
    )
    log_sent_message(target_chat, target_thread, "text", text[:50])
    logger.info(f"用戶 {user.first_name} {user.id} 透過 /sign 簽到，結果: {result.value}")


# ==================== 管理員指令 ====================

async def mute_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """處理 /mute 指令（僅管理員）"""
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    # 權限檢查
    if not settings.is_admin(user.id):
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 無權限</b>\n此指令僅限管理員使用。",
            parse_mode="HTML",
        )
        return

    # 切換靜音狀態
    new_state = settings.toggle_mute()
    await db.set_mute_state(new_state)

    status_text = "🔇 <b>機器人已靜音</b>\n機器人將不再回應一般指令。" if new_state else "🔊 <b>機器人已解除靜音</b>\n機器人恢復正常運作。"

    await context.bot.send_message(
        chat_id=chat.id,
        message_thread_id=update.message.message_thread_id if update.message else None,
        text=status_text,
        parse_mode="HTML",
    )
    logger.info(f"管理員 {user.first_name} {user.id} 切換靜音狀態為: {new_state}")


async def adsup_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /adsup 指令 - 無視時間限制，當下話題發送下一則廣告/圖文
    僅管理員可用
    """
    log_received_message(update, context)
    # 断点日志 - 确保这行出现在日志中
    user = update.effective_user
    chat = update.effective_chat

    logger.info(f"[adsup] 管理員 {user.first_name}({user.id}) 觸發指令，聊天室: {chat.id}, 消息对象存在: {update.message is not None}")

    # 嘗試刪除指令訊息（如果存在）
    if update.message:
        try:
            await update.message.delete()
            logger.info(f"[adsup] 已删除指令消息")
        except Exception as e:
            logger.debug(f"[adsup] 删除消息失败（可能无权限）: {e}")

    # 權限檢查
    if not settings.is_admin(user.id):
        logger.warning(f"[adsup] 權限拒絕: 用戶 {user.id} 不是管理員")
        try:
            await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=update.message.message_thread_id if update.message else None,
                text="<b>⚠️ 无权限</b>",
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"[adsup] 发送权限失败消息出错: {e}")
        return

    logger.info(f"[adsup] 权限检查通过")

    # 确定目标话题
    thread_id = None
    if update.message and update.message.message_thread_id:
        thread_id = update.message.message_thread_id
    elif chat.is_forum and settings.TOPIC_AD:
        thread_id = settings.TOPIC_AD
        logger.info(f"[adsup] 未指定话题，使用预设广告版: {thread_id}")

    logger.info(f"[adsup] 目标话题ID: {thread_id}")

    if not thread_id:
        logger.warning("[adsup] 无法确定话题ID")
        try:
            await context.bot.send_message(
                chat_id=chat.id,
                text="<b>❌ 此指令必须在话题中使用</b>",
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"[adsup] 发送错误消息出错: {e}")
        return

    logger.info(f"[adsup] 權限檢查通過")

    # 確定目標話題
    thread_id = None
    if update.message and update.message.message_thread_id:
        thread_id = update.message.message_thread_id
    elif chat.is_forum and settings.TOPIC_AD:  # 如果是論壇群組且未指定話題，使用廣告版
        thread_id = settings.TOPIC_AD
        logger.info(f"[adsup] 未指定話題，使用預設廣告版: {thread_id}")

    logger.info(f"[adsup] 目標話題ID: {thread_id}")

    if not thread_id:
        logger.warning("[adsup] 無法確定話題ID")
        await context.bot.send_message(
            chat_id=chat.id,
            text="<b>❌ 此指令必須在話題中使用</b>",
            parse_mode="HTML",
        )
        return

    # 廣告版（357）：使用廣告輪播服務
    if thread_id == settings.TOPIC_AD:
        logger.info(f"[adsup] 檢測到廣告版，呼叫 ad_service.send_ad()")
        logger.info(f"[adsup] 廣告資料狀態: ads_count={ad_service.ads_count}, current_index={ad_service.current_index}")

        try:
            success = await ad_service.send_ad(
                bot=context.bot,
                chat_id=chat.id,
                thread_id=thread_id,
                force=True,
            )
            logger.info(f"[adsup] ad_service.send_ad() 返回: {success}")
        except Exception as e:
            logger.error(f"[adsup] ad_service.send_ad() 拋出異常: {e}", exc_info=True)
            success = False

        if not success:
            await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=thread_id,
                text="<b>❌ 廣告發送失敗</b>\n可能原因：\n• 廣告配置為空\n• 夜間時段（00:00-07:00）\n• 圖片檔案不存在\n• 權限不足\n請檢查日誌獲取詳細錯誤資訊。",
                parse_mode="HTML",
            )
        logger.info(f"管理員 {user.first_name} {user.id} 手動發送廣告到話題 {thread_id}, 結果: {success}")

    # 其他話題：從對應的配置文件載入圖文
    else:
        logger.info(f"[adsup] 非廣告版話題({thread_id})，使用對應配置文件模式")
        logger.info(f"[adsup] settings 检查: TOPIC_CHAT={settings.TOPIC_CHAT}, TOPIC_CHECKIN={settings.TOPIC_CHECKIN}, TOPIC_GAMBLE={settings.TOPIC_GAMBLE}, TOPIC_DICE={settings.TOPIC_DICE}, TOPIC_BLACKLIST={settings.TOPIC_BLACKLIST}")

        # 根據話題ID決定使用哪個配置文件（優先使用專用配置文件）
        config_file = None
        if thread_id == settings.TOPIC_CHAT:
            config_file = settings.PRESET_JSON  # 聊天版使用預設圖文
            logger.info(f"[adsup] 匹配到聊天版，使用 {settings.PRESET_JSON}")
        elif thread_id == settings.TOPIC_CHECKIN:
            config_file = settings.CHECKIN_JSON  # 签到版使用簽到版_html.json
            logger.info(f"[adsup] 匹配到签到版，使用 {settings.CHECKIN_JSON}")
        elif thread_id == settings.TOPIC_GAMBLE:
            config_file = settings.GAMBLE_JSON  # 博彩版使用博弈版
            logger.info(f"[adsup] 匹配到博彩版，使用 {settings.GAMBLE_JSON}")
        elif thread_id == settings.TOPIC_DICE:
            config_file = settings.DICE_JSON  # 骰子版使用骰子版
            logger.info(f"[adsup] 匹配到骰子版，使用 {settings.DICE_JSON}")
        elif thread_id == settings.TOPIC_BLACKLIST:
            config_file = settings.BLACKLIST_JSON  # 黑單版使用黑名單
            logger.info(f"[adsup] 匹配到黑单版，使用 {settings.BLACKLIST_JSON}")
        else:
            logger.error(f"[adsup] 話題 {thread_id} 未被任何條件匹配！检查 settings 中的 TOPIC_* 常數")

        if not config_file or not config_file.exists():
            logger.warning(f"[adsup] 配置文件不存在: {config_file}")
            await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=thread_id,
                text=f"<b>❌ 話題 {thread_id} 配置文件不存在</b>",
                parse_mode="HTML",
            )
            return

        logger.info(f"[adsup] 使用配置文件: {config_file}")

        # 動態載入對應的配置文件（兼容新舊格式）
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 提取該話題的圖文內容
            topic_data = None

            # 方法1：直接比對文件 id
            if data.get("id") == thread_id:
                topic_data = data
                logger.info(f"[adsup] 直接匹配文件 id={thread_id}")

            # 方法2：在 topics 數組中查找
            if not topic_data and "topics" in data:
                for topic in data["topics"]:
                    if topic["id"] == thread_id:
                        topic_data = topic
                        logger.info(f"[adsup] 在 topics 中找到 id={thread_id}")
                        break

            # 方法3：对于单话题文件，如果仍不匹配但文件路径暗示了话题类型，则直接使用
            if not topic_data:
                # 检查文件路径是否暗示了话题类型
                file_stem = config_file.stem.lower()
                expected_topic_id = None
                if "checkin" in file_stem or "signin" in file_stem or "签到" in file_stem:
                    expected_topic_id = settings.TOPIC_CHECKIN
                elif "dice" in file_stem or "骰子" in file_stem:
                    expected_topic_id = settings.TOPIC_DICE
                elif "blacklist" in file_stem or "黑名單" in file_stem or "黑单" in file_stem:
                    expected_topic_id = settings.TOPIC_BLACKLIST
                elif "gamble" in file_stem or "博弈" in file_stem or "博彩" in file_stem:
                    expected_topic_id = settings.TOPIC_GAMBLE

                if expected_topic_id == thread_id:
                    topic_data = data
                    logger.info(f"[adsup] 根據文件名推斷使用該配置 (file={file_stem}, thread_id={thread_id})")

            if not topic_data:
                logger.warning(f"[adsup] 未在配置文件 {config_file.name} 中找到話題 {thread_id}，該文件 id={data.get('id')}, topics存在={('topics' in data)}")
                await context.bot.send_message(
                    chat_id=chat.id,
                    message_thread_id=thread_id,
                    text=f"<b>❌ 配置文件 {config_file.name} 中未找到話題 {thread_id}</b>",
                    parse_mode="HTML",
                )
                return

            # 提取消息列表，並確保 text/html_content 被正確提取
            messages = []
            if "messages" in topic_data:
                for msg in topic_data["messages"]:
                    text = msg.get("html_content") or msg.get("text", "")
                    text = text.replace('<br>', '\n').replace('<BR>', '\n')
                    messages.append({
                        "text": text,
                        "buttons": msg.get("buttons", []),
                        "image": msg.get("image")
                    })
            elif "variants" in topic_data:
                # 處理 variants 格式（如簽到版、骰子版）
                for variant in topic_data["variants"]:
                    text = variant.get("html_content") or variant.get("text", "")
                    text = text.replace('<br>', '\n').replace('<BR>', '\n')
                    messages.append({
                        "text": text,
                        "buttons": variant.get("buttons", []),
                        "image": variant.get("image")
                    })
            elif "text" in topic_data or "html_content" in topic_data:
                text = topic_data.get("html_content") or topic_data.get("text", "")
                text = text.replace('<br>', '\n').replace('<BR>', '\n')
                messages = [{
                    "text": text,
                    "buttons": topic_data.get("buttons", []),
                    "image": topic_data.get("image")
                }]

            if not messages:
                logger.warning(f"[adsup] 話題 {thread_id} 暫無圖文內容")
                await context.bot.send_message(
                    chat_id=chat.id,
                    message_thread_id=thread_id,
                    text="<b>❌ 此話題暫無圖文內容</b>",
                    parse_mode="HTML",
                )
                return

            logger.info(f"[adsup] 話題 {thread_id} 有 {len(messages)} 則圖文")

            # 從持久化存儲中獲取當前索引
            current_idx = 0
            try:
                current_idx = await db.get_topic_index(thread_id)
                logger.info(f"[adsup] 從資料庫讀取索引: {current_idx}")
            except Exception as e:
                logger.warning(f"[adsup] 讀取話題索引失敗，使用默認0: {e}")
                current_idx = 0

            if current_idx >= len(messages):
                logger.warning(f"[adsup] 索引 {current_idx} 超出範圍 {len(messages)}，重置為0")
                current_idx = 0

            msg_data = messages[current_idx]
            logger.debug(f"[adsup] msg_data keys: {list(msg_data.keys())}")

            # 構建鍵盤
            keyboard = build_preset_keyboard(msg_data.get("buttons", []))

            text = msg_data.get("text", "") or None
            image_path = msg_data.get("image")
            # 如果消息没有图片，尝试使用话题级别的图片（兼容配置）
            if not image_path and topic_data.get("image"):
                image_path = topic_data["image"]
            logger.info(f"[adsup] 準備發送: text_len={len(text) if text else 0}, image={image_path}")

            # 發送圖文
            try:
                if image_path:
                    from bot.utils.helpers import resolve_image_path
                    resolved = resolve_image_path(image_path)
                    logger.info(f"[adsup] 圖片路徑 {image_path} -> {resolved}, exists={resolved.exists() if resolved else False}")
                    if resolved and resolved.exists():
                        if resolved.suffix.lower() in (".mov", ".mp4"):
                            with open(resolved, "rb") as f:
                                msg = await context.bot.send_video(
                                    chat_id=chat.id,
                                    message_thread_id=thread_id,
                                    video=f,
                                    caption=text,
                                    reply_markup=keyboard,
                                    parse_mode="HTML",
                                )
                        else:
                            with open(resolved, "rb") as f:
                                msg = await context.bot.send_photo(
                                    chat_id=chat.id,
                                    message_thread_id=thread_id,
                                    photo=f,
                                    caption=text,
                                    reply_markup=keyboard,
                                    parse_mode="HTML",
                                )
                    else:
                        logger.warning(f"[adsup] 圖片不存在，發送純文字")
                        msg = await context.bot.send_message(
                            chat_id=chat.id,
                            message_thread_id=thread_id,
                            text=text or " ",
                            reply_markup=keyboard,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                else:
                    logger.info(f"[adsup] 無圖片，發送純文字")
                    msg = await context.bot.send_message(
                        chat_id=chat.id,
                        message_thread_id=thread_id,
                        text=text or " ",
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )

                # 推进索引
                next_idx = (current_idx + 1) % len(messages)
                await db.save_topic_index(thread_id, next_idx)

                # 只记录日志，不发送确认消息
                logger.info(f"管理員 {user.first_name} {user.id} 手動發送圖文到話題 {thread_id} (索引 {current_idx} → {next_idx})")

            except Exception as e:
                logger.error(f"[adsup] 發送圖文到話題 {thread_id} 失敗: {e}", exc_info=True)
                await context.bot.send_message(
                    chat_id=chat.id,
                    message_thread_id=thread_id,
                    text=f"<b>❌ 發送失敗</b>\n{str(e)[:100]}",
                    parse_mode="HTML",
                )

        except Exception as e:
            logger.error(f"[adsup] 處理話題 {thread_id} 失敗: {e}", exc_info=True)
            await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=thread_id,
                text=f"<b>❌ 處理失敗</b>\n{str(e)[:100]}",
                parse_mode="HTML",
            )


async def all_ads_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /all_ads 指令 - 無視時間限制，當下話題發送所有圖文
    僅管理員可用
    """
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    # 權限檢查
    if not settings.is_admin(user.id):
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 無權限</b>",
            parse_mode="HTML",
        )
        return

    # 必須在話題中使用
    thread_id = update.message.message_thread_id if update.message else None
    if not thread_id:
        await context.bot.send_message(
            chat_id=chat.id,
            text="<b>❌ 此指令必須在話題中使用</b>",
            parse_mode="HTML",
        )
        return

    # 廣告版：使用廣告輪播服務
    if thread_id == settings.TOPIC_AD:
        sent_count = await ad_service.send_all_ads(
            bot=context.bot,
            chat_id=chat.id,
            thread_id=thread_id,
        )
        summary = f"✅ <b>已批量發送 {sent_count} 則廣告</b>\n當前索引: {ad_service.current_index}"
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=thread_id,
            text=summary,
            parse_mode="HTML",
        )
        logger.info(f"管理員 {user.first_name} {user.id} 批量發送 {sent_count} 則廣告到話題 {thread_id}")
    else:
        # 其他話題：批量發送該話題的所有圖文
        preset_config = context.bot_data.get("preset_config", {})
        if thread_id not in preset_config:
            await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=thread_id,
                text=f"<b>❌ 話題 {thread_id} 不存在或未載入配置</b>",
                parse_mode="HTML",
            )
            return

        topic = preset_config[thread_id]
        messages = topic.get("messages", [])
        if not messages:
            await context.bot.send_message(
                chat_id=chat.id,
                message_thread_id=thread_id,
                text="<b>❌ 此話題暫無圖文內容</b>",
                parse_mode="HTML",
            )
            return

        # 從當前索引開始發送所有圖文
        sent_count = 0
        total_msgs = len(messages)
        start_idx = topic.get("current_message_index", 0)

        for i in range(total_msgs):
            current_idx = (start_idx + i) % total_msgs
            msg_data = messages[current_idx]
            keyboard = build_preset_keyboard(msg_data.get("buttons", []))
            text = msg_data.get("text", "") or None
            image_path = msg_data.get("image")

            try:
                if image_path:
                    resolved = resolve_image_path(image_path)
                    if resolved and resolved.exists():
                        if resolved.suffix.lower() in (".mov", ".mp4"):
                            with open(resolved, "rb") as f:
                                msg = await context.bot.send_video(
                                    chat_id=chat.id,
                                    message_thread_id=thread_id,
                                    video=f,
                                    caption=text,
                                    reply_markup=keyboard,
                                    parse_mode="HTML",
                                )
                        else:
                            with open(resolved, "rb") as f:
                                msg = await context.bot.send_photo(
                                    chat_id=chat.id,
                                    message_thread_id=thread_id,
                                    photo=f,
                                    caption=text,
                                    reply_markup=keyboard,
                                    parse_mode="HTML",
                                )
                    else:
                        await context.bot.send_message(
                            chat_id=chat.id,
                            message_thread_id=thread_id,
                            text=text or " ",
                            reply_markup=keyboard,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                else:
                    await context.bot.send_message(
                        chat_id=chat.id,
                        message_thread_id=thread_id,
                        text=text or " ",
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                sent_count += 1
            except Exception as e:
                logger.error(f"批量發送圖文失敗 (話題 {thread_id}, 索引 {current_idx}): {e}")

        # 更新话题轮播索引
        next_idx = (start_idx + sent_count) % total_msgs
        preset_config[thread_id]["current_message_index"] = next_idx
        await db.save_topic_index(thread_id, next_idx)

        # 只记录日志，不发送确认消息
        logger.info(f"管理員 {user.first_name} {user.id} 批量發送 {sent_count}/{total_msgs} 則圖文到話題 {thread_id}，新索引: {next_idx}")

async def blacklist_add_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /blacklist 指令 - 回覆訊息後，存取為黑單信息
    僅管理員可用
    """
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    # 權限檢查
    if not settings.is_admin(user.id):
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 無權限</b>",
            parse_mode="HTML",
        )
        return

    # 檢查是否有回覆訊息
    if not update.message or not update.message.reply_to_message:
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 請回覆要加入黑名單的訊息</b>\n使用方式：回覆目標訊息後輸入 /blacklist",
            parse_mode="HTML",
        )
        return

    # 新增黑名單條目
    replied = update.message.reply_to_message
    success = await blacklist_service.add_entry_from_reply(replied, user.id)

    if success:
        # 發送確認
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="✅ <b>已新增至黑名單資料庫</b>",
            parse_mode="HTML",
        )

        # 重新載入並發送黑名單
        blacklist_service.reload()
        await blacklist_service.send_blacklist(
            bot=context.bot,
            chat_id=settings.GROUP_ID,
            thread_id=settings.TOPIC_BLACKLIST,
        )
    else:
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>❌ 新增黑名單失敗</b>",
            parse_mode="HTML",
        )

    logger.info(f"管理員 {user.first_name} {user.id} 新增黑名單條目")


async def access_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /access 指令 - 回覆訊息後，存取為廣告輪播
    僅管理員可用
    """
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    # 權限檢查
    if not settings.is_admin(user.id):
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 無權限</b>",
            parse_mode="HTML",
        )
        return

    # 檢查是否有回覆訊息
    if not update.message or not update.message.reply_to_message:
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 請回覆要加入廣告輪播的訊息</b>\n使用方式：回覆目標訊息後輸入 /access",
            parse_mode="HTML",
        )
        return

    # 提取回覆訊息內容並存入資料庫
    replied = update.message.reply_to_message
    try:
        text_content = replied.text or replied.caption or ""
        image_paths = []

        if replied.photo:
            photo = replied.photo[-1]
            image_paths.append(f"photo_{photo.file_id}")
        elif replied.document:
            image_paths.append(f"doc_{replied.document.file_id}")

        import json
        await db.add_ad_entry(
            source_message_id=replied.message_id,
            text_content=text_content,
            image_paths=json.dumps(image_paths, ensure_ascii=False),
            buttons="[]",
            added_by=user.id,
        )

        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="✅ <b>已新增至廣告輪播資料庫</b>",
            parse_mode="HTML",
        )
        logger.info(f"管理員 {user.first_name} {user.id} 新增廣告輪播條目")

    except Exception as e:
        logger.error(f"新增廣告輪播條目失敗: {e}")
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text=f"<b>❌ 新增廣告輪播失敗</b>\n{str(e)}",
            parse_mode="HTML",
        )


async def reload_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /reload 指令 - 重新載入所有配置文件
    僅管理員可用
    """
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    # 權限檢查
    if not settings.is_admin(user.id):
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 無權限</b>",
            parse_mode="HTML",
        )
        return

    try:
        # 重新載入配置
        context.bot_data["preset_config"] = load_preset_config()
        ad_service.reload_ads()
        blacklist_service.reload()

        # 載入持久化狀態
        await db.load_all_topic_indices()
        await ad_service.load_state()

        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="✅ <b>所有配置已重新載入</b>",
            parse_mode="HTML",
        )
        logger.info(f"管理員 {user.first_name} {user.id} 執行 /reload，配置已更新")

    except Exception as e:
        logger.error(f"Reload 失敗: {e}")
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text=f"<b>❌ 配置重新載入失敗</b>\n{str(e)}",
            parse_mode="HTML",
        )


# ==================== 管理員指令：手動發送所有話題圖文 ====================

async def send_all_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    /send_all 指令 - 將所有話題的圖文一次全部發送（測試用）
    僅管理員可用
    """
    log_received_message(update, context)
    user = update.effective_user
    chat = update.effective_chat

    await safe_delete_message(update)

    # 權限檢查
    if not settings.is_admin(user.id):
        await context.bot.send_message(
            chat_id=chat.id,
            message_thread_id=update.message.message_thread_id if update.message else None,
            text="<b>⚠️ 無權限</b>\n此指令僅限管理員使用。",
            parse_mode="HTML",
        )
        return

    # 必須在群組中執行
    if chat.id != settings.GROUP_ID:
        await context.bot.send_message(
            chat_id=chat.id,
            text="<b>❌ 此指令必須在群組中使用</b>",
            parse_mode="HTML",
        )
        return

    # 话题列表：ID -> (配置文件, 话题名称, 是否使用variants格式)
    topic_map = {
        settings.TOPIC_AD: (settings.ADS_JSON, "廣告板", False),
        settings.TOPIC_CHAT: (settings.PRESET_JSON, "聊天版", False),  # 聊天版在預設圖文中
        settings.TOPIC_CHECKIN: (settings.CHECKIN_JSON, "簽到版", True),  # 签到版专用文件，variants格式
        settings.TOPIC_GAMBLE: (settings.GAMBLE_JSON, "博彩版", False),
        settings.TOPIC_DICE: (settings.DICE_JSON, "骰子版", True),  # 骰子版专用文件，variants格式
        settings.TOPIC_BLACKLIST: (settings.BLACKLIST_JSON, "黑單版", False),
    }

    preset_config = context.bot_data.get("preset_config", {})
    results = []

    for topic_id, (config_file, topic_name) in topic_map.items():
        try:
            if not config_file.exists():
                results.append(f"❌ {topic_name}：配置文件不存在")
                continue

            # 讀取配置文件
            with open(config_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 提取该话题的图文内容（兼容新旧格式）
            messages = []
            if data.get("id") == topic_id:
                # 单话题文件（如黑名单、骰子版）
                if "messages" in data:
                    messages = data["messages"]
                elif "variants" in data:
                    for variant in data["variants"]:
                        text = variant.get("html_content") or variant.get("text", "")
                        text = text.replace('<br>', '\n').replace('<BR>', '\n')
                        messages.append({
                            "text": text,
                            "buttons": variant.get("buttons", []),
                            "image": variant.get("image")
                        })
                elif "html_content" in data:
                    messages = [{"text": data["html_content"], "buttons": data.get("buttons", []), "image": data.get("image")}]
            elif "topics" in data:
                # 多话题文件（如预设图文、博弈版）
                for topic in data["topics"]:
                    if topic["id"] == topic_id:
                        if "messages" in topic:
                            messages = topic.get("messages", [])
                        elif "variants" in topic:
                            for variant in topic["variants"]:
                                text = variant.get("html_content") or variant.get("text", "")
                                text = text.replace('<br>', '\n').replace('<BR>', '\n')
                                messages.append({
                                    "text": text,
                                    "buttons": variant.get("buttons", []),
                                    "image": variant.get("image")
                                })
                        break

            if not messages:
                results.append(f"⚠️ {topic_name}：暫無圖文內容")
                continue

            # 獲取當前索引
            current_idx = 0
            try:
                current_idx = await db.get_topic_index(topic_id)
            except Exception:
                current_idx = 0

            if current_idx >= len(messages):
                current_idx = 0

            msg_data = messages[current_idx]

            # 构建键盘
            keyboard = build_preset_keyboard(msg_data.get("buttons", []))

            text = msg_data.get("text", "") or None
            image_path = msg_data.get("image")
            # 如果消息没有图片，尝试使用话题级别的图片（兼容配置）
            if not image_path and topic_data.get("image"):
                image_path = topic_data["image"]

            # 發送圖文
            if image_path:
                resolved = resolve_image_path(image_path)
                if resolved and resolved.exists():
                    if resolved.suffix.lower() in (".mov", ".mp4"):
                        with open(resolved, "rb") as fh:
                            await context.bot.send_video(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=topic_id,
                                video=fh,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                    else:
                        with open(resolved, "rb") as fh:
                            await context.bot.send_photo(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=topic_id,
                                photo=fh,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                else:
                    await context.bot.send_message(
                        chat_id=settings.GROUP_ID,
                        message_thread_id=topic_id,
                        text=text or " ",
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
            else:
                await context.bot.send_message(
                    chat_id=settings.GROUP_ID,
                    message_thread_id=topic_id,
                    text=text or " ",
                    reply_markup=keyboard,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )

            # 推進索引
            next_idx = (current_idx + 1) % len(messages)
            await db.save_topic_index(topic_id, next_idx)

            results.append(f"✅ {topic_name}：已發送 (索引 {current_idx} → {next_idx})")
            logger.info(f"管理員 {user.first_name} {user.id} 手動發送 {topic_name} (話題{topic_id})")

        except Exception as e:
            logger.error(f"發送 {topic_name} 失敗: {e}")
            results.append(f"❌ {topic_name}：{str(e)[:30]}")

    # 發送總結
    summary = "<b>📊 手動發送所有話題結果</b>\n\n" + "\n".join(results)
    await context.bot.send_message(
        chat_id=chat.id,
        text=summary,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )
