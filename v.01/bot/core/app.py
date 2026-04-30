#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bot 核心應用 - 依賴注入、初始化、啟動
Python 3.11 async 重構版
"""
import asyncio
import logging
from pathlib import Path
from typing import Self

from telegram.ext import Application, filters
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot.config.settings import get_settings
from bot.core.scheduler import BotScheduler
from bot.core.middleware import (
    AdminMiddleware, 
    LogMiddleware, 
    ErrorMiddleware
)
from bot.handlers import (
    commands, callbacks, events, admin
)
from bot.services import (
    db, ad_service, blacklist_service, 
    checkin_service, wheel_service
)
from bot.utils.features import get_feature_manager

logger = logging.getLogger(__name__)

class BotApp:
    """台水群管機器人核心應用"""
    
    def __init__(self: Self) -> None:
        self.settings = get_settings()
        self.features = get_feature_manager()
        self.application: Application = None
        self.scheduler: BotScheduler = None
        self.db = db
        
        self._initialized = False

    async def initialize(self: Self) -> Self:
        """異步初始化所有服務"""
        if self._initialized:
            logger.warning("BotApp 已初始化，忽略")
            return self
            
        logger.info("🤖 BotApp 初始化開始")
        
        # 驗證配置
        errors = self.settings.validate()
        if errors:
            raise ValueError(f"配置錯誤: {errors}")
        
        # 資料庫
        await self.db.initialize()
        
        # 載入狀態
        await self._load_runtime_state()
        
        # 建立 Application
        self.application = Application.builder().token(self.settings.token).build()
        
        # Middleware (全域)
        self.application.add_error_handler(ErrorMiddleware().handle_error)
        self.application.add_middleware(LogMiddleware(), AdminMiddleware())
        
        # 註冊處理器
        self._register_handlers()
        
        # 排程器
        self.scheduler = BotScheduler(self.application, self.features)
        self.scheduler.start()
        
        # Web 後台
        self._start_web_admin()
        
        self._initialized = True
        logger.info("🤖 BotApp 初始化完成")
        return self

    async def _load_runtime_state(self) -> None:
        """載入運行時狀態 (靜音、索引等)"""
        muted = await self.db.get_mute_state()
        self.settings.set_mute(muted)
        logger.info(f"靜音狀態載入: {muted}")

    def _register_handlers(self) -> None:
        """註冊所有處理器 (依賴注入)"""
        logger.info("註冊處理器...")
        
        # Commands
        for name, handler in commands.__dict__.items():
            if asyncio.iscoroutinefunction(handler):
                self.application.add_handler(CommandHandler(name.replace('_command', ''), handler))
        
        # 事件
        self.application.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, events.new_member_handler))
        # ... (其他事件)
        
        logger.info("處理器註冊完成")

    def _start_web_admin(self) -> None:
        """啟動 Web 管理"""
        try:
            from web.app import start_web_admin
            import threading
            web_thread = threading.Thread(
                target=start_web_admin, daemon=True
            )
            web_thread.start()
            logger.info("🌐 Web 後台: http://0.0.0.0:8080")
        except ImportError:
            logger.warning("Web 後台模組未找到")

    async def startup_broadcast(self) -> None:
        """啟動廣播 (通知群主、開機廣告)"""
        await self.application.bot.send_message(
            chat_id=self.settings.owner_id,
            text=f"🤖 <b>Bot v2.0 重構完成</b>",
            parse_mode="HTML"
        )

    async def run(self: Self) -> None:
        """運行機器人"""
        await self.initialize()
        await self.startup_broadcast()
        
        logger.info("🚀 Bot 啟動輪詢")
        await self.application.run_polling(
            close_loop=False,
            poll_interval=1.0,
            timeout=10,
            drop_pending_updates=True,
        )
        
        await self.shutdown()

    async def shutdown(self) -> None:
        """優雅關閉"""
        logger.info("🛑 Bot 關閉")
        self.scheduler.shutdown()
        await self.db.close()

# CLI 入口
async def main() -> None:
    app = BotApp()
    try:
        await app.run()
    except KeyboardInterrupt:
        logger.info("用戶中斷")
    except Exception as e:
        logger.error(f"Bot 崩潰: {e}", exc_info=True)

if __name__ == "__main__":
    asyncio.run(main())

