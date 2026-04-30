#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
異步排程器管理器
"""
from typing import Dict, Any, Protocol
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from zoneinfo import ZoneInfo

from telegram.ext import Application
from bot.config.settings import get_settings

class SchedulerProtocol(Protocol):
    async def add_job(self, func, **kwargs) -> None: ...
    async def shutdown(self) -> None: ...

class BotScheduler:
    """Bot 專用異步排程器"""
    
    def __init__(self, timezone: str = None):
        self.scheduler = AsyncIOScheduler(timezone=timezone or "Asia/Taipei")
        self.jobs: Dict[str, Any] = {}
    
    async def start(self) -> None:
        """啟動排程器"""
        self.scheduler.start()
    
    async def shutdown(self) -> None:
        """安全關閉"""
        self.scheduler.shutdown()
    
    def add_cron_job(
        self,
        func: callable,
        job_id: str,
        hour: str,
        minute: str,
        args: tuple = (),
        replace: bool = True,
    ) -> None:
        """新增 cron 任務"""
        trigger = CronTrigger(hour=hour, minute=minute, timezone=ZoneInfo("Asia/Taipei"))
        self.scheduler.add_job(
            func, trigger, args=args, id=job_id, replace_existing=replace
        )
        self.jobs[job_id] = trigger
    
    def get_bot_scheduler(app: Application) -> BotScheduler:
        """從 Application 取得或建立"""
        if &#39;scheduler&#39; not in app.bot_data:
            scheduler = BotScheduler()
            app.bot_data[&#39;scheduler&#39;] = scheduler
        return app.bot_data[&#39;scheduler&#39;]
    
__all__ = ["BotScheduler"]

