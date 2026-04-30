# -*- coding: utf-8 -*-
"""
簽到邏輯服務
處理每日簽到、連續簽到計算、積分發放
"""
import logging
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional, Tuple

from bot.config.settings import settings
from bot.models.user import User
from bot.services.database import db

logger = logging.getLogger(__name__)


class SigninResult(Enum):
    """簽到結果列舉"""
    SUCCESS = "success"
    ALREADY_SIGNED = "already_signed"
    ERROR = "error"


class CheckinService:
    """簽到服務類別"""

    @staticmethod
    def calculate_gained_points(streak: int) -> int:
        """
        根據連續簽到天數計算應獲得的積分
        1-4 日：1 點
        5-6 日：2 點
        7 日以上：3 點
        """
        if streak <= 4:
            return 1
        elif streak <= 6:
            return 2
        else:
            return 3

    @staticmethod
    def calculate_new_streak(last_signin: Optional[str]) -> int:
        """
        根據上次簽到日期計算新的連續簽天天數
        """
        if not last_signin:
            return 1

        today = datetime.now()
        yesterday = (today - timedelta(days=1)).strftime("%Y-%m-%d")
        today_str = today.strftime("%Y-%m-%d")

        if last_signin == today_str:
            return -1  # 今日已簽到，特殊標記
        elif last_signin == yesterday:
            # 連續簽到，需要查詢當前連續天數後 +1
            return 0  # 標記為需要查詢資料庫
        else:
            return 1  # 斷簽，重新開始

    @classmethod
    async def perform_signin(cls, user_id: int, username: Optional[str] = None) -> Tuple[SigninResult, dict]:
        """
        執行簽到流程
        返回: (結果列舉, 詳細資料字典)
        """
        try:
            # 取得或建立使用者
            user = await db.get_or_create_user(user_id, username)
            today = datetime.now().strftime("%Y-%m-%d")

            # 檢查今日是否已簽到
            if user.last_signin == today:
                return SigninResult.ALREADY_SIGNED, {
                    "user_id": user_id,
                    "username": username,
                    "streak": user.streak,
                    "points": user.points,
                    "gained": 0,
                }

            # 計算新的連續簽天天數
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            if user.last_signin == yesterday:
                new_streak = user.streak + 1
            else:
                new_streak = 1  # 斷簽重置

            # 計算應得積分
            gained = cls.calculate_gained_points(new_streak)
            new_points = user.points + gained

            # 更新資料庫
            await db.update_user_signin(user_id, new_streak, new_points)

            logger.info(
                f"用戶 {username or user_id} 簽到成功，"
                f"連續 {new_streak} 日，獲得 {gained} 點，"
                f"總積分 {new_points}"
            )

            return SigninResult.SUCCESS, {
                "user_id": user_id,
                "username": username,
                "streak": new_streak,
                "points": new_points,
                "gained": gained,
            }

        except Exception as e:
            logger.error(f"簽到處理失敗 (user_id={user_id}): {e}", exc_info=True)
            return SigninResult.ERROR, {
                "user_id": user_id,
                "username": username,
                "streak": 0,
                "points": 0,
                "gained": 0,
                "error": str(e),
            }

    @classmethod
    async def get_user_status(cls, user_id: int) -> Optional[dict]:
        """取得使用者簽到狀態"""
        user = await db.get_user(user_id)
        if not user:
            return None

        return {
            "user_id": user.user_id,
            "username": user.username,
            "points": user.points,
            "streak": user.streak,
            "last_signin": user.last_signin,
            "can_spin": user.can_spin_wheel,
            "signed_today": user.is_signed_today,
        }