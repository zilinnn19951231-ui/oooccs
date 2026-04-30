
"""
鍵盤生成工具
統一管理所有內聯鍵盤與回覆鍵盤的生成邏輯
"""
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton

from bot.config.settings import settings


def get_main_menu_keyboard() -> ReplyKeyboardMarkup:
    """取得底部主選單鍵盤（固定按鈕）"""
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("📋呼叫選單"), KeyboardButton("📆今日簽到"), KeyboardButton("💌邀請好友")],
        ],
        resize_keyboard=True,
        one_time_keyboard=False,
    )


def get_osc_main_keyboard(has_osc_account: bool = False) -> InlineKeyboardMarkup:
    """
    取得 OSC 完整功能內聯鍵盤（動態按鈕）
    根據帳號綁定狀態顯示不同按鈕
    """
    keyboard_rows = []

    # 第一行：根據帳號狀態顯示不同按鈕
    if has_osc_account:
        keyboard_rows.append([
            InlineKeyboardButton("🎰進入遊戲", web_app={"url": "https://www.osc168.com/#/?superid=JF8431&introducer=JF8431"}),
            InlineKeyboardButton("📋我的帳號", callback_data="my_account"),
        ])
    else:
        keyboard_rows.append([
            InlineKeyboardButton("📝註冊帳號", web_app={"url": "https://www.osc168.com/#/register?superid=JF8431&introducer=JF8431"}),
            InlineKeyboardButton("🔗綁定帳號", callback_data="bind_account"),
        ])

    # 第二行：充值/提現
    keyboard_rows.append([
        InlineKeyboardButton("💰充值中心", web_app={"url": "https://www.osc168.com/#/deposit?superid=JF8431&introducer=JF8431"}),
        InlineKeyboardButton("💳提現中心", web_app={"url": "https://www.osc168.com/#/withdraw?superid=JF8431&introducer=JF8431"}),
    ])

    # 第三行：下載
    keyboard_rows.append([
        InlineKeyboardButton("🍎蘋果下載", url="https://www.osc168.com/app/ios.mobileconfig"),
        InlineKeyboardButton("🤖安卓下載", url="https://www.osc168.com/app/android.apk"),
    ])

    # 第四行：活動/簽到
    keyboard_rows.append([
        InlineKeyboardButton("📢優惠活動", web_app={"url": "https://www.osc168.com/#/activity?superid=JF8431&introducer=JF8431"}),
        InlineKeyboardButton("📆群組簽到", callback_data="do_signin"),
    ])

    # 第五行：關注/客服
    keyboard_rows.append([
        InlineKeyboardButton("🔰關注頻道", url="https://t.me/oscofficial168"),
        InlineKeyboardButton("📢關注群組", url="https://t.me/KTLL_vip_1/"),
        InlineKeyboardButton("👤客服專員", url="https://t.me/osc_168"),
    ])

    # 第六行：返回
    keyboard_rows.append([
        InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main"),
    ])

    return InlineKeyboardMarkup(keyboard_rows)


def get_checkin_result_keyboard(streak: int = 1) -> InlineKeyboardMarkup:
    """取得簽到結果鍵盤（統一按鈕，移除解除限制/來去聊天）"""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("📆今日簽到", callback_data="do_signin"),
            InlineKeyboardButton("🎲幸運輪盤", callback_data="spin_wheel"),
            InlineKeyboardButton("👤個人詳情", callback_data="profile"),
        ],
        [
            InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main"),
        ],
    ])


def get_spin_wheel_keyboard() -> InlineKeyboardMarkup:
    """取得輪盤操作鍵盤"""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🚩轉動輪盤", callback_data="spin_wheel"),
            InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main"),
        ],
    ])


def get_back_keyboard(callback_data: str = "back_to_main") -> InlineKeyboardMarkup:
    """取得僅有返回按鈕的鍵盤"""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙返回主選單", callback_data=callback_data)],
    ])


def get_verification_keyboard() -> InlineKeyboardMarkup:
    """取得新成員驗證鍵盤"""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔰開始驗證", url="https://t.me/KooTinLBoT")],
    ])


def get_channel_welcome_keyboard() -> InlineKeyboardMarkup:
    """取得頻道歡迎鍵盤"""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔰關注頻道", url="https://t.me/oscofficial168")],
    ])


def get_checkin_ask_keyboard() -> InlineKeyboardMarkup:
    """取得管理員確認活動類型鍵盤（🎲辦小活動 / 📮簽到活動）"""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🎲辦小活動", callback_data="event_mini_game"),
            InlineKeyboardButton("📮簽到活動", callback_data="event_checkin"),
        ],
    ])


def build_preset_keyboard(buttons: list[dict] | list[list[dict]], max_per_row: int = 3) -> InlineKeyboardMarkup | None:
    """
    根據按鈕配置建立內聯鍵盤
    支持兩種格式：
    1. 一維數組：[btn1, btn2, ...] - 自動按 max_per_row 換行
    2. 二維數組：[[btn1, btn2], [btn3]] - 精確控制每行按鈕
    
    按鈕格式：
    - 網址按鈕：{"text": str, "url": str}
    - 回調按鈕：{"text": str, "type": "callback", "data": str}
    """
    if not buttons:
        return None

    keyboard = []

    # 檢測是否為二維數組
    if buttons and isinstance(buttons[0], list):
        # 二維數組：直接使用每行的按鈕
        for row in buttons:
            kb_row = []
            for btn in row:
                if btn.get("url"):
                    kb_row.append(InlineKeyboardButton(btn["text"], url=btn["url"]))
                elif btn.get("type") == "callback" and btn.get("data"):
                    kb_row.append(InlineKeyboardButton(btn["text"], callback_data=btn["data"]))
                elif btn.get("type") == "callback" and btn.get("data"):
                    kb_row.append(InlineKeyboardButton(btn["text"], callback_data=btn["data"]))
            if kb_row:
                keyboard.append(kb_row)
    else:
        # 一維數組：自動按 max_per_row 換行（舊格式）
        row = []
        for btn in buttons:
            if btn.get("url"):
                row.append(InlineKeyboardButton(btn["text"], url=btn["url"]))
            elif btn.get("type") == "callback" and btn.get("data"):
                row.append(InlineKeyboardButton(btn["text"], callback_data=btn["data"]))
            elif btn.get("type") == "callback" and btn.get("data"):
                row.append(InlineKeyboardButton(btn["text"], callback_data=btn["data"]))
            if len(row) == max_per_row:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)

    return InlineKeyboardMarkup(keyboard) if keyboard else None


def build_ad_keyboard(buttons: list[dict]) -> InlineKeyboardMarkup | None:
    """建立廣告專用鍵盤（每行最多3個），支持 url 和 callback 按鈕"""
    if not buttons:
        return None

    keyboard = []
    row = []
    for btn in buttons:
        if btn.get("url"):
            row.append(InlineKeyboardButton(btn["text"], url=btn["url"]))
        elif btn.get("type") == "callback" and btn.get("data"):
            row.append(InlineKeyboardButton(btn["text"], callback_data=btn["data"]))
        if len(row) == 3:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)

    return InlineKeyboardMarkup(keyboard) if keyboard else None


def get_dice_menu_keyboard() -> InlineKeyboardMarkup:
    """取得骰子版選單鍵盤"""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🎲創建對戰", callback_data="create_dice"),
            InlineKeyboardButton("🚫黑單查詢", callback_data="check_blacklist"),
        ],
        [
            InlineKeyboardButton("📈歷史戰績", callback_data="history"),
            InlineKeyboardButton("📃規則說明", callback_data="rules"),
        ],
        [
            InlineKeyboardButton("🔙返回主選單", callback_data="back_to_main"),
        ],
    ])