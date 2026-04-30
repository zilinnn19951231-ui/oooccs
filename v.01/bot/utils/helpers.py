# -*- coding: utf-8 -*-
"""
輔助函數集合
提供日誌記錄、訊息發送、權限檢查等通用功能
"""
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from telegram import Update
from telegram.ext import ContextTypes

from bot.config.settings import settings
from bot.utils.features import get_feature_manager

logger = logging.getLogger(__name__)

# 載入功能管理器
features = get_feature_manager()


def prepare_html_text(text: str | None) -> str | None:
    """
    预处理 HTML 文本，修复 Telegram 不支持的标签
    Telegram HTML 模式不支持 <br>，需要替换为 \n
    """
    if not text:
        return text
    # Telegram HTML 模式不支持 <br>，替换为换行符
    text = text.replace('<br>', '\n').replace('<br>', '\n')
    return text


def log_sent_message(
    chat_id: int,
    thread_id: Optional[int],
    content_type: str,
    content_summary: str,
    extra: str = "",
) -> None:
    """記錄機器人發送的所有訊息"""
    thread_info = f"話題{thread_id}" if thread_id else "私聊/預設"
    extra_str = f" | {extra}" if extra else ""
    logger.debug(f"[發送] {thread_info} | {content_type} | {content_summary[:50]}{extra_str}")


async def safe_delete_message(update: Update) -> None:
    """安全刪除訊息，忽略權限錯誤（若功能啟用）"""
    # 檢查功能是否啟用
    if not features.get("delete_commands", True):
        return

    if update.message:
        try:
            await update.message.delete()
        except Exception as e:
            logger.debug(f"無法刪除訊息: {e}")


async def reply_permission_denied(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    thread_id: Optional[int] = None,
) -> None:
    """回覆權限不足訊息"""
    chat_id = update.effective_chat.id if update.effective_chat else settings.GROUP_ID
    target_thread = thread_id or (update.message.message_thread_id if update.message else None)

    try:
        msg = await context.bot.send_message(
            chat_id=chat_id,
            message_thread_id=target_thread,
            text="<b>⚠️ 無權限</b>\n此指令僅限管理員使用。",
            parse_mode="HTML",
        )
        log_sent_message(chat_id, target_thread, "text", "權限不足", f"Message ID: {msg.message_id}")
    except Exception as e:
        logger.warning(f"發送權限不足訊息失敗: {e}")


def format_checkin_message(
    user_name: str,
    user_id: int,
    gained: int,
    streak: int,
    points: int,
    success: bool = True,
) -> str:
    """格式化簽到結果訊息"""
    now = datetime.now().strftime("%Y/%m/%d %H:%M:%S")
    status = "✅簽到成功" if success else "🛑請勿重複簽到"
    gained_str = f"此次積分 {gained} 點" if success else "此次積分 0 點"

    return (
        f"🔰{user_name}({user_id}) {status}\n"
        f"-\n"
        f"<b>🌟{now}</b>\n\n"
        f"👛<code>{gained_str}</code>\n"
        f"📆<code>連續簽到 {streak} 日</code>\n"
        f"⚡<code>目前總分 {points} 點</code>"
    )


def format_wheel_prizes_message() -> str:
    """格式化輪盤獎品列表"""
    return (
        "<b>-🧧積分功能-</b>\n"
        "一等獎　0.01%　<code>100USDT</code>\n"
        "二等獎　0.10%　<code>50USDT</code>\n"
        "三等獎　0.50%　<code>30USDT</code>\n"
        "四等獎　1.00%　<code>10USDT</code>\n"
        "帳號獎　3.00%　<code>獎包 A (TG/FB)</code>\n"
        "帳號獎　3.00%　<code>獎包 B (IG/WA/Line)</code>\n"
        "點數獎　7.00%　<code>100點數</code>\n"
        "點數獎　15.00%　<code>50點數</code>\n"
        "點數獎　29.39%　<code>15點數</code>\n"
        "再接再厲　40.00%　<code>銘謝惠顧</code>"
    )


def format_user_profile(user: "User") -> str:
    """格式化使用者個人資料"""
    from bot.models.user import User

    osc_info = ""
    if user.osc_username:
        osc_info = (
            f"\n👤 會員帳號：<code>{user.osc_username}</code>\n"
            f"🔑 會員密碼：<code>{user.osc_password}</code>\n"
            f"💎 會員等級：Normal\n"
            f"💰 會員餘額：<code>{user.osc_balance} USDT</code>\n"
        )
    else:
        osc_info = (
            "\n👤 會員帳號：<b>尚未綁定</b>\n"
            "<i>💡 提示：請先註冊並綁定 OSC 帳號</i>\n"
        )

    return (
        f"<b>👤 個人詳情</b>\n\n"
        f"🆔 Telegram ID：<code>{user.user_id}</code>\n"
        f"👛 目前積分：<code>{user.points} 點</code>\n"
        f"📆 連續簽到：<code>{user.streak} 日</code>\n"
        f"📅 上次簽到：<code>{user.last_signin or '無'}</code>"
        f"{osc_info}"
        f"\n📊 更新時間：{datetime.now().strftime('%Y/%m/%d %H:%M:%S')}"
    )


def get_help_text() -> str:
    """取得使用教程文字"""
    return (
        "<b>📖 台水群管 v3 使用教程</b>\n\n"
        "<b>【通用指令】</b>\n"
        "• /start — 啟動機器人\n"
        "• /help — 顯示本教程\n"
        "• /sign — 立即執行今日簽到\n\n"
        "<b>【管理員指令】</b>\n"
        "• /mute — 切換機器人靜音狀態\n"
        "• /adsup — 當下話題發送下一則廣告\n"
        "• /all_ads — 當下話題發送所有廣告\n"
        "• /blacklist — 回覆訊息以存取為黑單\n"
        "• /access — 回覆訊息以存取為廣告輪播\n\n"
        "<b>【積分規則】</b>\n"
        "• 每日簽到獲得積分\n"
        "• 連續 1-4 日：1 點/日\n"
        "• 連續 5-6 日：2 點/日\n"
        "• 連續 7 日以上：3 點/日\n"
        "• 每滿 20 積分可轉動輪盤乙次\n\n"
        "<b>【廣告輪播】</b>\n"
        "• 每小時自動輪播一則廣告\n"
        "• 夜間 00:00-07:00 自動暫停\n"
        "• 斷簽歸零，請每日準時簽到！"
    )


def is_night_time() -> bool:
    """檢查目前是否為夜間時段（0-7點）"""
    return settings.AD_NIGHT_SKIP_START <= datetime.now().hour < settings.AD_NIGHT_SKIP_END


def resolve_image_path(image_path: str | None) -> Path | None:
    """解析圖片路徑，檢查是否存在"""
    if not image_path:
        return None

    # 處理 account/ 前綴（配置文件中的路徑可能帶有此前綴）
    if image_path.startswith("account/"):
        image_path = image_path[len("account/"):]

    # 嘗試直接路徑
    direct = Path(image_path)
    if direct.exists():
        return direct

    # 嘗試 assets/account 路徑
    assets = settings.ASSETS_DIR / image_path
    if assets.exists():
        return assets

    # 嘗試相對於專案根目錄
    base = settings.BASE_DIR / image_path
    if base.exists():
        return base

    return None