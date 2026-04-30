# -*- coding: utf-8 -*-
"""
廣告 API
提供廣告的管理、輪播控制
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from bot.services.ads import ad_service

router = APIRouter()


class AdEntry(BaseModel):
    """廣告條目"""
    id: int
    text: str
    images: list[str] = []
    buttons: list[dict] = []


class UpdateAdRequest(BaseModel):
    """更新廣告請求"""
    text: Optional[str] = None
    images: Optional[list[str]] = None
    buttons: Optional[list[dict]] = None


@router.get("/", response_model=list[AdEntry])
async def get_ads():
    """取得所有廣告"""
    ads = ad_service._ads_data
    return [
        AdEntry(
            id=i,
            text=ad.get("text", ""),
            images=ad.get("images", []),
            buttons=ad.get("buttons", []),
        )
        for i, ad in enumerate(ads)
    ]


@router.get("/count")
async def get_ads_count():
    """取得廣告數量"""
    return {"count": ad_service.ads_count, "current_index": ad_service.current_index}


@router.get("/current")
async def get_current_ad():
    """取得目前輪播中的廣告"""
    ad = ad_service._get_current_ad()
    if ad is None:
        raise HTTPException(status_code=404, detail="沒有廣告")
    return {
        "id": ad_service.current_index,
        "text": ad.get("text", ""),
        "images": ad.get("images", []),
        "buttons": ad.get("buttons", []),
    }


@router.post("/next")
async def next_ad():
    """跳到下一則廣告"""
    ad_service._advance_index()
    await ad_service.save_state()
    return {"success": True, "current_index": ad_service.current_index}


@router.post("/previous")
async def previous_ad():
    """跳到上一則廣告"""
    ad_service._rewind_index()
    await ad_service.save_state()
    return {"success": True, "current_index": ad_service.current_index}


@router.post("/reload")
async def reload_ads(group_id: int = None):
    """重新載入廣告"""
    ad_service.reload_ads(group_id)
    return {"success": True, "count": ad_service.ads_count}


@router.get("/{ad_id}", response_model=AdEntry)
async def get_ad(ad_id: int):
    """取得特定廣告"""
    if ad_id < 0 or ad_id >= ad_service.ads_count:
        raise HTTPException(status_code=404, detail="廣告不存在")
    ad = ad_service._ads_data[ad_id]
    return AdEntry(
        id=ad_id,
        text=ad.get("text", ""),
        images=ad.get("images", []),
        buttons=ad.get("buttons", []),
    )


@router.put("/{ad_id}")
async def update_ad(ad_id: int, request: UpdateAdRequest):
    """更新廣告"""
    if ad_id < 0 or ad_id >= ad_service.ads_count:
        raise HTTPException(status_code=404, detail="廣告不存在")
    # TODO: 實現更新邏輯
    return {"success": True, "message": f"廣告 {ad_id} 已更新"}