# -*- coding: utf-8 -*-
"""
API 路由總覽
"""
from api.stats_router import router as stats_router
from api.blacklist_router import router as blacklist_router
from api.ads_router import router as ads_router
from api.feature_router import router as feature_router
from api.log_router import router as log_router

__all__ = [
    "stats_router",
    "blacklist_router", 
    "ads_router",
    "feature_router",
    "log_router",
]