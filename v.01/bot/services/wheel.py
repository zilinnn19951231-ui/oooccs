# -*- coding: utf-8 -*-
"""
輪盤抽獎服務
處理積分扣除、獎品抽取、機率計算
"""
import logging
import random
from dataclasses import dataclass
from typing import Optional, Tuple

from bot.config.settings import settings
from bot.services.database import db

logger = logging.getLogger(__name__)


@dataclass
class Prize:
    """獎品資料類別"""
    name: str
    probability: float  # 百分比


@dataclass
class SpinResult:
    """轉盤結果資料類別"""
    success: bool
    prize: str
    points_after: int
    points_before: int
    message: str


class WheelService:
    """幸運輪盤服務"""

    def __init__(self, prizes: Optional[list[list]] = None):
        self._prizes: list[Prize] = []
        self._load_prizes(prizes or settings.DEFAULT_PRIZES)

    def _load_prizes(self, prizes_data: list[list]) -> None:
        """載入獎品配置"""
        self._prizes = [
            Prize(name=name, probability=prob)
            for name, prob in prizes_data
        ]
        # 驗證機率總和
        total = sum(p.probability for p in self._prizes)
        if abs(total - 100.0) > 0.01:
            logger.warning(f"獎品機率總和為 {total}%，不等於 100%")

    @property
    def prizes(self) -> list[Prize]:
        """取得目前獎品列表"""
        return self._prizes.copy()

    def reload_prizes(self, prizes_data: list[list]) -> None:
        """重新載入獎品配置"""
        self._load_prizes(prizes_data)
        logger.info("獎品配置已重新載入")

    def spin(self) -> str:
        """
        執行輪盤抽取，返回獎品名稱
        使用累積機率算法
        """
        rand = random.random() * 100.0
        cumulative = 0.0

        for prize in self._prizes:
            cumulative += prize.probability
            if rand <= cumulative:
                return prize.name

        # 預設返回最後一個獎品（機率保險）
        return self._prizes[-1].name if self._prizes else "銘謝惠顧"

    async def perform_spin(self, user_id: int) -> SpinResult:
        """
        執行完整的轉盤流程（包含積分扣除）
        返回 SpinResult 包含完整結果資訊
        """
        # 查詢使用者
        user = await db.get_user(user_id)
        if user is None:
            return SpinResult(
                success=False,
                prize="",
                points_after=0,
                points_before=0,
                message="您尚未簽到過，請先完成每日簽到！",
            )

        # 檢查積分是否足夠
        if user.points < settings.WHEEL_COST:
            return SpinResult(
                success=False,
                prize="",
                points_after=user.points,
                points_before=user.points,
                message=f"積分不足，無法轉動輪盤。\n"
                        f"目前積分：<code>{user.points}</code> 點\n"
                        f"所需積分：<code>{settings.WHEEL_COST}</code> 點",
            )

        # 扣除積分
        points_before = user.points
        points_after = points_before - settings.WHEEL_COST
        await db.update_user_points(user_id, points_after)

        # 抽取獎品
        prize = self.spin()

        logger.info(
            f"用戶 {user_id} 轉動輪盤，"
            f"消耗 {settings.WHEEL_COST} 點，"
            f"獲得 [{prize}]，"
            f"剩餘 {points_after} 點"
        )

        return SpinResult(
            success=True,
            prize=prize,
            points_after=points_after,
            points_before=points_before,
            message=f"🎉 <b>恭喜您獲得：{prize}！</b>\n\n"
                    f"👛 目前積分：<code>{points_after}</code> 點",
        )


# 全域輪盤服務實例（懶加載）
_wheel_service: Optional[WheelService] = None


def get_wheel_service() -> WheelService:
    """取得輪盤服務實例（單例）"""
    global _wheel_service
    if _wheel_service is None:
        _wheel_service = WheelService()
    return _wheel_service