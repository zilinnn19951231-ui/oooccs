# -*- coding: utf-8 -*-
"""
功能設定 API
提供各功能模組的開關、配置
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Dict, Any

router = APIRouter()


class FeatureStatus(BaseModel):
    """功能狀態"""
    name: str
    enabled: bool
    description: str
    config: Dict[str, Any]
    key: str  # 添加 key 欄位


class FeatureUpdateRequest(BaseModel):
    """功能更新請求"""
    enabled: Optional[bool] = None
    config: Optional[Dict[str, Any]] = None


# 模擬功能狀態（實際應從配置或資料庫讀取）
FEATURES = {
    "auto_ads": {
        "name": "自動廣告",
        "enabled": True,
        "description": "定時自動發送廣告",
        "config": {
            "interval": 300,  # 秒
            "enabled_groups": [],
        },
    },
    "checkin": {
        "name": "簽到系統",
        "enabled": True,
        "description": "每日簽到領取積分",
        "config": {
            "daily_points": 10,
            "streak_bonus": 2,
        },
    },
    "dice": {
        "name": "骰子遊戲",
        "enabled": True,
        "description": "擲骰子比大小遊戲",
        "config": {
            "min_bet": 1,
            "max_bet": 1000,
        },
    },
    "blacklist": {
        "name": "黑名單",
        "enabled": True,
        "description": "自動過濾黑名單用戶",
        "config": {
            "auto_kick": True,
        },
    },
    "wheel": {
        "name": "幸運轉盤",
        "enabled": True,
        "description": "轉盤抽獎系統",
        "config": {
            "cost": 50,
            "cooldown": 3600,
        },
    },
    "welcome": {
        "name": "歡迎新成員",
        "enabled": True,
        "description": "新成員加入時發送歡迎訊息",
        "config": {
            "message": "歡迎加入！",
        },
    },
}


@router.get("/", response_model=list[FeatureStatus])
async def get_all_features():
    """取得所有功能狀態"""
    return [
        FeatureStatus(key=key, name=value["name"], enabled=value["enabled"], description=value["description"], config=value["config"])
        for key, value in FEATURES.items()
    ]


@router.get("/{feature_name}", response_model=FeatureStatus)
async def get_feature(feature_name: str):
    """取得特定功能狀態"""
    if feature_name not in FEATURES:
        return {"error": f"功能 {feature_name} 不存在"}
    value = FEATURES[feature_name]
    return FeatureStatus(key=feature_name, name=value["name"], enabled=value["enabled"], description=value["description"], config=value["config"])


@router.put("/{feature_name}")
async def update_feature(feature_name: str, request: FeatureUpdateRequest):
    """更新功能設定"""
    if feature_name not in FEATURES:
        return {"error": f"功能 {feature_name} 不存在"}
    
    if request.enabled is not None:
        FEATURES[feature_name]["enabled"] = request.enabled
    
    if request.config is not None:
        FEATURES[feature_name]["config"].update(request.config)
    
    return {"success": True, "feature": FEATURES[feature_name]}


@router.post("/{feature_name}/toggle")
async def toggle_feature(feature_name: str):
    """切換功能開關"""
    if feature_name not in FEATURES:
        return {"error": f"功能 {feature_name} 不存在"}
    
    FEATURES[feature_name]["enabled"] = not FEATURES[feature_name]["enabled"]
    return {
        "success": True,
        "feature": feature_name,
        "enabled": FEATURES[feature_name]["enabled"],
    }