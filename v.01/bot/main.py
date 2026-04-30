# -*- coding: utf-8 -*-
"""
機器人啟動入口
負責組裝所有模組、註冊處理器、啟動排程器與輪詢
"""
import asyncio
import logging
import sys
from pathlib import Path

from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    MessageHandler,
    filters,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# 專案根目錄加入 Python 路徑
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# 必須先初始化 bot 模組（UTF-8 編碼修正）
from bot import __version__
from bot.config.settings import settings
from bot.services.database import db
from bot.services.ads import ad_service
from bot.services.blacklist_service import blacklist_service
from bot.services.wheel import get_wheel_service
from bot.services.checkin import CheckinService
from bot.utils.config_loader import (
    load_preset_config,
    load_button_mappings,
    load_blacklist_from_json,
    load_prizes,
)
from bot.utils.features import get_feature_manager
from bot.utils.helpers import log_sent_message, resolve_image_path
from bot.utils.keyboards import build_preset_keyboard
from bot.utils.message_logger import log_received_message

from bot.handlers.commands import (
    start_command,
    help_command,
    sign_command,
    mute_command,
    adsup_command,
    all_ads_command,
    blacklist_add_command,
    access_command,
    reload_command,
    send_all_command,
)
from bot.handlers.callbacks import (
    do_signin_callback,
    signin_callback,
    spin_wheel_callback,
    points_callback,
    profile_callback,
    back_callback,
    back_to_main_callback,
    start_checkin_callback,
    invite_friends_callback,
    call_menu_callback,
    my_account_callback,
    bind_account_callback,
    create_dice_callback,
    check_blacklist_callback,
    history_callback,
    rules_callback,
    handle_menu_button,
)
from bot.handlers.events import (
    new_member_handler,
    left_member_handler,
    channel_member_join_handler,
    status_message_handler,
    message_logger,
)
from bot.handlers.admin import (
    scheduled_checkin_first_ask,
    scheduled_checkin_second_ask,
    event_mini_game_callback,
    event_checkin_callback,
    reset_checkin_response,
    activity_reminder,
)

# 日誌配置
class DeleteMessageFilter(logging.Filter):
    """過濾 deleteMessage, editMessageText, editMessageCaption, getUpdates HTTP 請求日誌（根據功能設定）"""
    def filter(self, record: logging.LogRecord) -> bool:
        # 動態讀取功能設定
        try:
            from bot.utils.features import get_feature_manager
            features = get_feature_manager()
            if not features.get("log_filter", True):
                return True  # 功能關閉時不過濾，顯示全部日誌
        except Exception:
            pass  # 如果載入失敗，維持原有行為

        # 檢查是否為 HTTP 請求日誌（httpx 或其他）
        if hasattr(record, 'msg') and isinstance(record.msg, str):
            msg = record.msg
            # 過濾所有包含這些關鍵字的日志
            if any(keyword in msg for keyword in ['deleteMessage', 'editMessageText', 'editMessageCaption', 'getUpdates']):
                return False
        return True

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    encoding="utf-8",
    handlers=[
        logging.FileHandler(settings.LOGS_DIR / "bot.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# 應用日誌過濾器到根 logger 和 httpx logger
root_logger = logging.getLogger()
root_logger.addFilter(DeleteMessageFilter())

httpx_logger = logging.getLogger("httpx")
httpx_logger.addFilter(DeleteMessageFilter())


async def send_startup_messages(application: Application) -> None:
    """啟動時發送初始化訊息到各話題（使用專用配置）"""
    # 話題列表：ID -> (配置文件, 話題名稱)
    # 黑單版不參與開機自動發送（手動查詢使用）
    topic_map = {
        settings.TOPIC_AD: (settings.ADS_JSON, "廣告板"),
        settings.TOPIC_CHAT: (settings.PRESET_JSON, "聊天版"),
        settings.TOPIC_CHECKIN: (settings.CHECKIN_JSON, "簽到版"),
        settings.TOPIC_GAMBLE: (settings.GAMBLE_JSON, "博彩版"),
        settings.TOPIC_DICE: (settings.DICE_JSON, "骰子版"),
        # 黑單版手動查詢，不自動發送
        # settings.TOPIC_BLACKLIST: (settings.BLACKLIST_JSON, "黑單版"),
    }

    for topic_id, (config_file, topic_name) in topic_map.items():
        try:
            if not config_file.exists():
                logger.warning(f"[開機] 話題 {topic_name}({topic_id}) 配置文件不存在: {config_file}")
                continue

            # 動態載入配置
            with open(config_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 提取話題配置（兼容多種格式）
            topic_data = None
            if data.get("id") == topic_id:
                topic_data = data
            elif "topics" in data:
                for t in data["topics"]:
                    if t["id"] == topic_id:
                        topic_data = t
                        break

            if not topic_data:
                logger.warning(f"[開機] 未在 {config_file.name} 中找到話題 {topic_id}")
                continue

            # 提取消息（支持 messages/variants/單文本）
            messages = []
            if "messages" in topic_data:
                messages = topic_data["messages"]
            elif "variants" in topic_data:
                messages = topic_data["variants"]
            elif "text" in topic_data or "html_content" in topic_data:
                messages = [topic_data]

            if not messages:
                logger.warning(f"[開機] 話題 {topic_name} 暫無圖文內容")
                continue

            # 獲取當前索引（優先从数据库，否则用0）
            current_idx = 0
            try:
                current_idx = await db.get_topic_index(topic_id)
            except Exception:
                current_idx = 0

            if current_idx >= len(messages):
                current_idx = 0

            msg_data = messages[current_idx]

            # 文本处理
            text = msg_data.get("html_content") or msg_data.get("text", "")
            if text:
                text = text.replace('<br>', '\n').replace('<BR>', '\n')
            if not text:
                text = " "

            # 图片处理（fallback 到话题级别）
            image = msg_data.get("image") or topic_data.get("image")

            # 构建键盘
            keyboard = build_preset_keyboard(msg_data.get("buttons", []))

            # 发送
            if image:
                resolved = resolve_image_path(image)
                if resolved and resolved.exists():
                    if resolved.suffix.lower() in (".mov", ".mp4"):
                        with open(resolved, "rb") as f:
                            await application.bot.send_video(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=topic_id,
                                video=f,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                    else:
                        with open(resolved, "rb") as f:
                            await application.bot.send_photo(
                                chat_id=settings.GROUP_ID,
                                message_thread_id=topic_id,
                                photo=f,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                else:
                    logger.warning(f"[開機] 話題 {topic_name} 圖片不存在: {image}")
                    await application.bot.send_message(
                        chat_id=settings.GROUP_ID,
                        message_thread_id=topic_id,
                        text=text,
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
            else:
                await application.bot.send_message(
                    chat_id=settings.GROUP_ID,
                    message_thread_id=topic_id,
                    text=text,
                    reply_markup=keyboard,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )

            # 推进索引
            next_idx = (current_idx + 1) % len(messages)
            await db.save_topic_index(topic_id, next_idx)

            log_sent_message(settings.GROUP_ID, topic_id, "text" if not image else "media", text[:50])
            logger.info(f"[開機] 話題 {topic_name}({topic_id}) 初始化消息發送完成 (索引 {current_idx} → {next_idx})")

        except Exception as e:
            logger.error(f"[開機] 發送話題 {topic_id} 失敗: {e}", exc_info=True)

    logger.info("所有話題初始化消息已發送")


async def send_startup_ad(application: Application) -> None:
    """啟動時發送一則廣告"""
    try:
        await ad_service.send_ad(
            bot=application.bot,
            force=True,
        )
        logger.info("開機廣告已發送")
    except Exception as e:
        logger.error(f"開機廣告發送失敗: {e}")


async def send_channel_welcome(application: Application) -> None:
    """發送頻道歡迎文章"""
    if settings.CHANNEL_ID == 0:
        return

    try:
        channel_text = (
            "✨ 歡迎來到 OSC 娛樂城！ ✨\n\n"
            "感謝您的關注！我們致力於提供最公平、安全且多元的遊戲平台。在此頻道，您可以掌握最新優惠活動、遊戲攻略及即時開獎資訊。"
            "如有任何疑問，請隨時聯繫線上客服。祝您遊戲愉快，旗開得勝！"
        )

        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("🗓️群組簽到", url="https://t.me/KTLL_vip_1/295149")],
            [InlineKeyboardButton("🗯️前往聊天", url="https://t.me/KTLL_vip_1/295147")],
        ])

        msg = await application.bot.send_message(
            chat_id=settings.CHANNEL_ID,
            text=channel_text,
            reply_markup=keyboard,
            parse_mode="HTML",
        )
        # 记录消息ID以便后续删除
        application.bot_data["channel_welcome_msg_id"] = msg.message_id

        log_sent_message(settings.CHANNEL_ID, None, "text", channel_text[:50])
        logger.info(f"[頻道] 已發布歡迎文章")
        
        # 发送第二条消息：入群验证提示
        verify_text = (
            "入群驗證提示：\n"
            "請關注本頻道後，前往群組即可自動通過驗證。\n"
            "私訊機器人 /start 後，驗證消息將自動刪除。"
        )
        verify_msg = await application.bot.send_message(
            chat_id=settings.CHANNEL_ID,
            text=verify_text,
            parse_mode="HTML",
        )
        application.bot_data["channel_verify_msg_id"] = verify_msg.message_id

    except Exception as e:
        logger.error(f"發送頻道歡迎文章失敗: {e}")


async def error_handler(update: object, context) -> None:
    """全域錯誤處理器"""
    
    # 忽略 409 Conflict（多個 bot 實例同時運行）
    error_str = str(context.error)
    if "Conflict" in error_str and "terminated by other getUpdates" in error_str:
        logger.warning("檢測到多個 bot 實例運行，已忽略衝突錯誤")
        return

    logger.error(f"更新 {update} 導致錯誤: {context.error}")

    # 忽略常見的非嚴重錯誤
    if "Query is too old" in error_str:
        return
    if "Message is not modified" in error_str:
        return
    if "message to edit not found" in error_str.lower():
        return

    logger.exception("詳細錯誤資訊:")


def setup_handlers(application: Application) -> None:
    """註冊所有處理器"""

    # === 錯誤處理 ===
    application.add_error_handler(error_handler)

    # === 指令處理（優先級最高，先註冊）===
    logger.info("注册指令处理器...")
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("sign", sign_command))
    application.add_handler(CommandHandler("mute", mute_command))
    application.add_handler(CommandHandler("adsup", adsup_command))
    application.add_handler(CommandHandler("all_ads", all_ads_command))
    application.add_handler(CommandHandler("blacklist", blacklist_add_command))
    application.add_handler(CommandHandler("access", access_command))
    application.add_handler(CommandHandler("reload", reload_command))
    application.add_handler(CommandHandler("send_all", send_all_command))
    logger.info("指令处理器注册完成")

    # === 成員事件 ===
    application.add_handler(
        MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, new_member_handler)
    )
    application.add_handler(
        MessageHandler(filters.StatusUpdate.LEFT_CHAT_MEMBER, left_member_handler)
    )
    application.add_handler(
        MessageHandler(
            filters.StatusUpdate.ALL
            & ~filters.StatusUpdate.NEW_CHAT_MEMBERS
            & ~filters.StatusUpdate.LEFT_CHAT_MEMBER,
            status_message_handler,
        )
    )
    
    # === 訊息記錄（全域）===
    # 記錄所有接收到的非命令訊息（文本、媒體等），排除狀態更新（由專門處理器記錄）
    # group=-1 確保優先執行（先記錄，再交由其他處理器處理）
    application.add_handler(
        MessageHandler(
            (filters.ChatType.GROUPS | filters.ChatType.PRIVATE | filters.ChatType.SUPERGROUP)
            & ~filters.COMMAND
            & ~filters.StatusUpdate.ALL,
            log_received_message,
        ),
        group=-1,
    )

    # === 頻道成員事件 ===
    if settings.CHANNEL_ID != 0:
        application.add_handler(ChatMemberHandler(channel_member_join_handler))

    # === 回調處理 ===

    # === 回調處理 ===
    application.add_handler(CallbackQueryHandler(signin_callback, pattern="^signin$"))
    application.add_handler(CallbackQueryHandler(do_signin_callback, pattern="^do_signin$"))
    application.add_handler(CallbackQueryHandler(points_callback, pattern="^points$"))
    application.add_handler(CallbackQueryHandler(back_callback, pattern="^back$"))
    application.add_handler(CallbackQueryHandler(start_checkin_callback, pattern="^start_checkin$"))
    application.add_handler(CallbackQueryHandler(invite_friends_callback, pattern="^invite_friends$"))
    application.add_handler(CallbackQueryHandler(back_to_main_callback, pattern="^back_to_main$"))
    application.add_handler(CallbackQueryHandler(call_menu_callback, pattern="^call_menu$"))
    application.add_handler(CallbackQueryHandler(my_account_callback, pattern="^my_account$"))
    application.add_handler(CallbackQueryHandler(bind_account_callback, pattern="^bind_account$"))
    application.add_handler(CallbackQueryHandler(spin_wheel_callback, pattern="^spin_wheel$"))
    # 骰子版回調
    application.add_handler(CallbackQueryHandler(create_dice_callback, pattern="^create_dice$"))
    application.add_handler(CallbackQueryHandler(check_blacklist_callback, pattern="^check_blacklist$"))
    application.add_handler(CallbackQueryHandler(history_callback, pattern="^history$"))
    application.add_handler(CallbackQueryHandler(rules_callback, pattern="^rules$"))
    application.add_handler(CallbackQueryHandler(profile_callback, pattern="^profile$"))
    # 管理員活動確認回調
    application.add_handler(CallbackQueryHandler(event_mini_game_callback, pattern="^event_mini_game$"))
    application.add_handler(CallbackQueryHandler(event_checkin_callback, pattern="^event_checkin$"))

    # === 底部選單文字處理（僅私聊）===
    application.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND,
            handle_menu_button,
        )
    )

    logger.info("所有處理器已註冊完成")


def setup_scheduler(application: Application, features) -> AsyncIOScheduler:
    """設定排程器（根據功能設定動態添加任務）"""
    scheduler = AsyncIOScheduler(timezone=settings.TIMEZONE)

    # 廣告輪播 - 每小時整點發送
    if features.get("hourly_ads", True):
        scheduler.add_job(
            ad_service.send_ad,
            "cron",
            hour=settings.AD_CRON_HOUR,
            minute=settings.AD_CRON_MINUTE,
            args=[application.bot],
            id="ad_rotation",
            replace_existing=True,
        )
        logger.info("排程任务新增：廣告輪播 (每小時整點)")
    else:
        logger.info("廣告輪播已停用")

    # Check-in 排程 - 14:50 第一次詢問 & 15:30 第二次詢問（若啟用 signin 功能）
    if features.get("checkin", True) and features.get("scheduled_greeting", True):
        scheduler.add_job(
            scheduled_checkin_first_ask,
            "cron",
            hour=14,
            minute=50,
            args=[application],
            id="checkin_first_ask",
            replace_existing=True,
        )
        scheduler.add_job(
            scheduled_checkin_second_ask,
            "cron",
            hour=15,
            minute=30,
            args=[application],
            id="checkin_second_ask",
            replace_existing=True,
        )
        logger.info("排程任务新增：自動問候 (14:50 / 15:30)")
    else:
        logger.info("自動問候已停用")

    # 每日重置 Check-in 回應狀態（與 checkin 掛鉤）
    if features.get("checkin", True):
        scheduler.add_job(
            reset_checkin_response,
            "cron",
            hour=0,
            minute=0,
            id="reset_checkin_state",
            replace_existing=True,
        )
        logger.info("排程任务新增：重置簽到狀態 (00:00)")
    else:
        logger.info("重置簽到狀態已停用")

    # 活動提醒 - 19:45（暫時無開關，總是啟用）
    scheduler.add_job(
        activity_reminder,
        "cron",
        hour=19,
        minute=45,
        args=[application],
        id="activity_reminder_1945",
        replace_existing=True,
    )

    scheduler.start()
    logger.info(
        f"排程器已啟動:\n"
        f"  - 廣告輪播：{'✅' if features.get('hourly_ads') else '⏸️'} 每小時 {settings.AD_CRON_MINUTE} 分\n"
        f"  - Check-in 第一次詢問：{'✅' if features.get('checkin') and features.get('scheduled_greeting') else '⏸️'} 14:50\n"
        f"  - Check-in 第二次詢問：{'✅' if features.get('checkin') and features.get('scheduled_greeting') else '⏸️'} 15:30\n"
        f"  - 活動提醒：✅ 19:45\n"
        f"  - 重置狀態：{'✅' if features.get('checkin') else '⏸️'} 00:00"
    )

    return scheduler


async def initialize_services(application: Application) -> None:
    """初始化所有服務"""
    # 初始化資料庫
    await db.initialize()

    # 載入靜音狀態
    muted = await db.get_mute_state()
    settings.set_mute(muted)

    # 載入所有配置
    preset_config = load_preset_config()
    application.bot_data["preset_config"] = preset_config

    # 載入按鈕映射
    button_callback_map = load_button_mappings()
    application.bot_data["button_callback_map"] = button_callback_map

    # 載入黑名單
    blacklist_service.reload()

    # 初始化廣告服務
    ad_service.initialize(application)
    await ad_service.load_state()

    # 載入話題索引
    topic_indices = await db.load_all_topic_indices()
    for topic_id, index in topic_indices.items():
        if topic_id in preset_config:
            preset_config[topic_id]["current_message_index"] = index

    # 載入獎品配置
    prizes = load_prizes()
    wheel = get_wheel_service()
    wheel.reload_prizes(prizes)

    logger.info("所有服務初始化完成")


async def main() -> None:
    """主程式入口"""
    print(f"🤖 台水群管機器人 v{__version__} 啟動中...")
    print("=" * 50)

    # 驗證配置
    errors = settings.validate()
    if errors:
        for error in errors:
            logger.error(f"配置錯誤: {error}")
        print(f"❌ 配置驗證失敗，請檢查 .env 檔案")
        return

    # 建立 Application
    application = Application.builder().token(settings.TOKEN).build()

    # 初始化所有服務
    await initialize_services(application)

    # 載入功能設定
    features = get_feature_manager()
    logger.info(f"功能設定已載入: {features.all()}")

    # 啟動 Web 管理後台（背景執行緒）
    try:
        from web.app import start_web_admin
        web_thread = start_web_admin()
        logger.info("🌐 Web 管理後台已啟動: http://0.0.0.0:8080")
    except Exception as e:
        logger.error(f"Web 管理後台啟動失敗: {e}")

    # 註冊處理器
    setup_handlers(application)

    # 設定排程器（會根據功能設定動態添加任務）
    setup_scheduler(application, features)

    # 發送啟動訊息給群主
    try:
        await application.bot.send_message(
            chat_id=settings.OWNER_ID,
            text=f"🤖 <b>台水群管機器人 v{__version__} 已啟動</b>\n所有功能正常運作中！",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning(f"發送啟動通知給群主失敗: {e}")

    # 發送開機廣告（若啟用）
    if features.get("auto_startup_ad"):
        await send_startup_ad(application)
    else:
        logger.info("開機廣告已停用")

    # 發送開機圖文到各話題（若啟用）
    if features.get("auto_startup_messages"):
        await send_startup_messages(application)
    else:
        logger.info("開機自動發送圖文已停用")

    print("✅ 台水群管機器人啟動完成")
    print("✅ 所有功能載入成功")
    print("=" * 50)
    print("📋 目前開啟的功能：")
    print("  ✅ 自動輪播訊息 (簽到版 / 骰子版 / 博彩版 / 廣告版)")
    print("  " + ("✅" if features.get("auto_startup_messages") else "⏸️") + " 開機自動發送圖文")
    print("  ✅ 每日簽到系統 (連續簽到獎勵)")
    print("  ✅ 幸運輪盤 (20積分轉盤)")
    print("  ✅ 個人詳情查詢")
    print("  ✅ 骰子對戰功能 (創建/黑單查詢/歷史/規則)")
    print("  " + ("✅" if features.get("blacklist_query") else "⏸️") + " 黑名單查詢")
    print("  " + ("✅" if features.get("delete_commands") else "⏸️") + " 自動刪除指令消息")
    print("  " + ("✅" if features.get("hourly_ads") else "⏸️") + " 每小時廣告輪播")
    print("  " + ("✅" if features.get("scheduled_greeting") else "⏸️") + " 自動問候 (14:50 / 15:30)")
    print("  ✅ 日誌優化 (過濾 deleteMessage)")
    print("  ✅ 所有頁面返回主選單按鈕")
    print("  🌐 Web 管理後台: http://0.0.0.0:8080")
    print("=" * 50)
    print("機器人運行中，日誌輸出如下:")
    print("=" * 50)

    # 驗證配置
    errors = settings.validate()
    if errors:
        for error in errors:
            logger.error(f"配置錯誤: {error}")
        print(f"❌ 配置驗證失敗，請檢查 .env 檔案")
        return

    # 建立 Application
    application = Application.builder().token(settings.TOKEN).build()

    # 初始化所有服務
    await initialize_services(application)

    # 註冊處理器
    setup_handlers(application)

    # 發送啟動訊息給群主
    try:
        await application.bot.send_message(
            chat_id=settings.OWNER_ID,
            text=f"🤖 <b>台水群管機器人 v{__version__} 已啟動</b>\n所有功能正常運作中！",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.warning(f"發送啟動通知給群主失敗: {e}")

    # 發送開機廣告到廣告版（自動發送一則，若啟用）
    if features.get("auto_startup_ad", True):
        await send_startup_ad(application)
    else:
        logger.info("開機廣告已停用")

    # ⚠️ 暫時關閉開機自動發送圖文到各話題
    # await send_startup_messages(application)

    print("✅ 台水群管機器人啟動完成")
    print("✅ 所有功能載入成功")
    print("=" * 50)
    print("📋 目前開啟的功能：")
    print("  ✅ 自動輪播訊息 (簽到版 / 骰子版 / 博彩版 / 廣告版)")
    print("  ⏸️  開機自動發送圖文 (已停用)")
    print("  ✅ 每日簽到系統 (連續簽到獎勵)")
    print("  ✅ 幸運輪盤 (20積分轉盤)")
    print("  ✅ 個人詳情查詢")
    print("  ✅ 骰子對戰功能 (創建/黑單查詢/歷史/規則)")
    print("  ✅ 黑名單查詢 (手動觸發，不自動輪播)")
    print("  ✅ 自動刪除指令消息")
    print("  ✅ 每小時廣告輪播")
    print("  ✅ 自動問候 (14:50 / 15:30)")
    print("  ✅ 日誌優化 (過濾 deleteMessage)")
    print("  ✅ 所有頁面返回主選單按鈕")
    print("  🌐 Web 管理後台: http://0.0.0.0:8080")
    print("=" * 50)
    print("機器人運行中，日誌輸出如下:")
    print("=" * 50)

    # 啟動輪詢
    await application.run_polling(
        close_loop=False,
        poll_interval=1,      # 更快的輪詢間隔
        timeout=10,
        drop_pending_updates=True,
    )

    # 關閉資料庫連線
    await db.close()


if __name__ == "__main__":
    asyncio.run(main())