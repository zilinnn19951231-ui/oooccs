# -*- coding: utf-8 -*-
"""
日誌 API
提供系統日誌查詢
"""
from fastapi import APIRouter, Query
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import logging

router = APIRouter()

logger = logging.getLogger(__name__)


class LogEntry(BaseModel):
    """日誌條目"""
    timestamp: str
    level: str
    message: str
    source: Optional[str] = None


@router.get("/", response_model=list[LogEntry])
async def get_logs(
    level: Optional[str] = Query(None, description="日誌級別: DEBUG, INFO, WARNING, ERROR"),
    limit: int = Query(100, description="返回數量上限"),
):
    """取得日誌"""
    # TODO: 從日誌文件或資料庫讀取真實日誌
    # 這裡返回模擬數據
    return [
        LogEntry(
            timestamp=datetime.now().isoformat(),
            level="INFO",
            message="系統運行中",
            source="system",
        ),
    ]


@router.get("/levels")
async def get_log_levels():
    """取得可用的日誌級別"""
    return {"levels": ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]}


@router.get("/recent-errors")
async def get_recent_errors(limit: int = Query(20)):
    """取得最近的錯誤日誌"""
    # TODO: 實現錯誤日誌查詢
    return {"errors": []}