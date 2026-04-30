# -*- coding: utf-8 -*-
"""
統計數據 API
提供儀表板所需的各種統計數據
"""
from fastapi import APIRouter
from pydantic import BaseModel

from bot.services.database import db
from bot.services.ads import ad_service
from bot.services.blacklist_service import blacklist_service

router = APIRouter()


class DashboardStats(BaseModel):
    """儀表板統計數據"""
    ads_count: int
    checkin_count: int
    dice_games: int
    blacklist_count: int
    users_count: int


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard_stats():
    """取得儀表板統計數據"""
    try:
        # 獲取各項統計
        ads_count = ad_service.ads_count
        checkin_count = await db.get_today_checkin_count()
        dice_games = await db.get_active_dice_games_count()
        blacklist_count = blacklist_service.count
        users_count = await db.get_total_users_count()
        
        return DashboardStats(
            ads_count=ads_count,
            checkin_count=checkin_count,
            dice_games=dice_games,
            blacklist_count=blacklist_count,
            users_count=users_count,
        )
    except Exception as e:
        # 如果數據庫還沒初始化，返回默認值
        return DashboardStats(
            ads_count=ad_service.ads_count,
            checkin_count=0,
            dice_games=0,
            blacklist_count=blacklist_service.count,
            users_count=0,
        )


@router.get("/module-status")
async def get_module_status():
    """取得各功能模組狀態"""
    return {
        "auto_ads": ad_service.ads_count > 0,
        "checkin": True,
        "dice": True,
        "blacklist": blacklist_service.count > 0,
    }


@router.get("/recent-activity")
async def get_recent_activity(limit: int = 20):
    """取得最近活動記錄"""
    try:
        activities = await db.get_recent_activities(limit)
        return {"activities": activities}
    except Exception:
        return {"activities": []}