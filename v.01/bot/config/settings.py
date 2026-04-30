# -*- coding: utf-8 -*-
"""
設定管理 - 從環境變數載入配置
"""
import os
from dotenv import load_dotenv
from functools import lru_cache
from pathlib import Path
from typing import List

class Settings:
    def __init__(self):
        # 載入環境變數
        env_path = Path(__file__).resolve().parent.parent.parent / ".env"
        load_dotenv(dotenv_path=env_path, override=False)
        
        # 基本設定
        self.TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "your_token")
        try:
            self.GROUP_ID = int(os.getenv("GROUP_ID", "-1001234567890"))
        except ValueError:
            self.GROUP_ID = -1001234567890
        try:
            self.OWNER_ID = int(os.getenv("OWNER_ID", "8755009995"))
        except ValueError:
            self.OWNER_ID = 8755009995
        
        # 管理員 ID（可選，多個以逗號分隔）
        admin_ids_str = os.getenv("ADMIN_IDS", "")
        if admin_ids_str:
            try:
                self.admin_ids = [int(id.strip()) for id in admin_ids_str.split(",") if id.strip()]
            except ValueError:
                self.admin_ids = []
        else:
            self.admin_ids = []
        
        # 基礎目錄
        self.base_dir = Path(__file__).resolve().parent.parent.parent
        self.LOGS_DIR = self.base_dir / "bot" / "logs"
        self.CONFIG_DIR = self.base_dir / "config"  # 使用正確的配置目錄
        self.DATABASE_PATH = self.base_dir / "bot" / "data" / "bot.db"
        
        # 話題 ID（使用實際的 topic_id）
        self.TOPIC_AD = 295156
        self.TOPIC_CHAT = 295147
        self.TOPIC_CHECKIN = 295149
        self.TOPIC_GAMBLE = 4
        self.TOPIC_DICE = 5
        self.TOPIC_BLACKLIST = 6
        
        # 話題配置檔案
        self.ADS_JSON = self.base_dir / "bot" / "data" / "ads.json"
        self.PRESET_JSON = self.base_dir / "bot" / "data" / "preset.json"
        self.CHECKIN_JSON = self.base_dir / "bot" / "data" / "checkin.json"
        self.GAMBLE_JSON = self.base_dir / "bot" / "data" / "gamble.json"
        self.DICE_JSON = self.base_dir / "bot" / "data" / "dice.json"
        self.BLACKLIST_JSON = self.base_dir / "bot" / "data" / "blacklist.json"
        self.BUTTON_MAP_JSON = self.base_dir / "bot" / "data" / "button_map.json"
        
        # 獎品配置
        self.PRIZES_FILE = self.base_dir / "bot" / "data" / "prizes.json"
        
        # 輪盤獎品預設配置
        self.DEFAULT_PRIZES = [
            ["銘謝惠顧", 40.00],
            ["15點數", 29.39],
            ["50點數", 15.00],
            ["100點數", 7.00],
            ["獎包 B (IG/WA/Line)", 3.00],
            ["獎包 A (TG/FB)", 3.00],
            ["10USDT", 1.00],
            ["30USDT", 0.50],
            ["50USDT", 0.10],
            ["100USDT", 0.01],
        ]
        
        # 時區
        self.TIMEZONE = "Asia/Taipei"
        
        # 廣告排程
        ad_cron_hour_str = os.getenv("AD_CRON_HOUR", "*")
        if ad_cron_hour_str:
            try:
                self.AD_CRON_HOUR = [int(h.strip()) for h in ad_cron_hour_str.split(",") if h.strip()]
            except ValueError:
                self.AD_CRON_HOUR = "*"
        else:
            self.AD_CRON_HOUR = "*"
        
        try:
            self.AD_CRON_MINUTE = int(os.getenv("AD_CRON_MINUTE", "0"))
        except ValueError:
            self.AD_CRON_MINUTE = 0
        
        # 頻道 ID
        try:
            self.CHANNEL_ID = int(os.getenv("CHANNEL_ID", "0"))
        except ValueError:
            self.CHANNEL_ID = 0
            
        # 靜音狀態
        self._muted = False

    def is_admin(self, user_id: int) -> bool:
        """檢查使用者是否為管理員"""
        return user_id in self.admin_ids or user_id == self.OWNER_ID

    def ensure_directories(self) -> None:
        """確保必要的目錄存在"""
        self.LOGS_DIR.mkdir(parents=True, exist_ok=True)
        self.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    def set_mute(self, muted: bool) -> None:
        """設定靜音狀態"""
        self._muted = muted

    def is_mute(self) -> bool:
        """取得靜音狀態"""
        return self._muted

    def validate(self) -> List[str]:
        """驗證設定，返回錯誤訊息列表"""
        errors = []
        if not self.TOKEN or self.TOKEN == "your_token":
            errors.append("TOKEN 未設定或仍為預設值")
        if self.GROUP_ID == 0:
            errors.append("GROUP_ID 未設定")
        if self.OWNER_ID == 0:
            errors.append("OWNER_ID 未設定")
        return errors

# 建立單例實例
settings = Settings()

if __name__ == "__main__":
    print("Settings OK")
    print(f"TOKEN: {settings.TOKEN[:10]}..." if len(settings.TOKEN) > 10 else settings.TOKEN)
    print(f"GROUP_ID: {settings.GROUP_ID}")
    print(f"OWNER_ID: {settings.OWNER_ID}")