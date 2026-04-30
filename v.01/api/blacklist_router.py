# -*- coding: utf-8 -*-
"""
黑名單 API
提供黑名單的查詢、新增、刪除操作
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional

from bot.services.blacklist_service import blacklist_service

router = APIRouter()


class BlacklistEntry(BaseModel):
    """黑名單條目"""
    id: str
    text: str
    images: list[str] = []
    reason: Optional[str] = None


class AddBlacklistRequest(BaseModel):
    """新增黑名單請求"""
    text: str
    images: list[str] = []
    reason: Optional[str] = None


@router.get("/", response_model=list[BlacklistEntry])
async def get_blacklist():
    """取得所有黑名單"""
    entries = blacklist_service.entries
    return [
        BlacklistEntry(
            id=str(i),
            text=entry.get("text", ""),
            images=entry.get("images", []),
            reason=entry.get("reason"),
        )
        for i, entry in enumerate(entries)
    ]


@router.get("/count")
async def get_blacklist_count():
    """取得黑名單數量"""
    return {"count": blacklist_service.count}


@router.post("/")
async def add_blacklist(request: AddBlacklistRequest):
    """新增黑名單條目"""
    # TODO: 實現寫入邏輯
    return {"success": True, "message": "黑名單條目已新增"}


@router.delete("/{entry_id}")
async def delete_blacklist(entry_id: str):
    """刪除黑名單條目"""
    # TODO: 實現刪除邏輯
    return {"success": True, "message": f"已刪除黑名單條目 {entry_id}"}


@router.post("/reload")
async def reload_blacklist():
    """重新載入黑名單"""
    blacklist_service.reload()
    return {"success": True, "count": blacklist_service.count}