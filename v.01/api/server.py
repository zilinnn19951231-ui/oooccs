# -*- coding: utf-8 -*-
"""
FastAPI Web Server
提供 REST API 給前端 app 調用
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 專案根目錄加入 Python 路徑
project_root = Path(__file__).resolve().parent.parent
import sys
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from bot.config.settings import settings
from bot.services.database import db
from bot.services.ads import ad_service
from bot.services.blacklist_service import blacklist_service

from api import (
    stats_router,
    blacklist_router,
    ads_router,
    feature_router,
    log_router,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """應用生命週期管理"""
    # 啟動時初始化
    logger.info("正在初始化服務...")
    
    await db.initialize()
    await ad_service.load_state()
    blacklist_service.reload()
    
    logger.info("服務初始化完成")
    yield
    
    # 關閉時保存狀態
    await ad_service.save_state()
    logger.info("服務已關閉")


app = FastAPI(
    title="台水群管機器人 API",
    description="提供給前端儀表板的 REST API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS 設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 註冊路由
app.include_router(stats_router, prefix="/api/stats")
app.include_router(blacklist_router, prefix="/api/blacklist")
app.include_router(ads_router, prefix="/api/ads")
app.include_router(feature_router, prefix="/api/features")
app.include_router(log_router, prefix="/api/logs")


@app.get("/")
async def root():
    return {"status": "ok", "service": "台水群管機器人 API"}


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "database": db._db is not None,
    }