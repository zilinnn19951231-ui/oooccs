#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用者資料模型 - dataclass + type hints
支援 SQLite ORM 映射。
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
from datetime import datetime
from typing import Optional, Dict

from pydantic import BaseModel, ConfigDict, Field
from typing_extensions import Self

@dataclass(slots=True, frozen=False)
class User:
    """Telegram 使用者資料模型"""
    tg_id: int  # Telegram ID (PK)
    username: Optional[str] = None  # Telegram username
    osc_username: Optional[str] = None  # OSC 帳號
    osc_password: Optional[str] = None  # OSC 密碼 (加密儲存)
    
    points: int = 0  # 積分
    streak_days: int = 0  # 連簽天數
    last_signin: Optional[datetime] = None  # 上次簽到時間
    
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, any]:
        """轉 dict (DB 儲存)"""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, any]) -> Self:
        """從 dict 建構"""
        return cls(**data)

    def update_points(self, delta: int) -> None:
        """更新積分"""
        self.points = max(0, self.points + delta)
        self.updated_at = datetime.now()

class UserPydantic(BaseModel):
    """API 序列化模型"""
    model_config = ConfigDict(from_attributes=True)
    
    tg_id: int = Field(..., description="Telegram ID")
    username: Optional[str] = Field(None, description="Telegram username")
    osc_username: Optional[str] = Field(None, description="OSC 帳號")
    points: int = Field(0, description="積分")
    streak_days: int = Field(0, description="連簽天數")
    
    created_at: datetime = Field(..., description="建立時間")
    updated_at: Optional[datetime] = Field(None, description="更新時間")

__all__ = ["User", "UserPydantic"]

