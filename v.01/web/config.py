# -*- coding: utf-8 -*-
"""
Web 管理后台配置
集中管理所有页面配置、功能映射等
"""
from typing import Dict, List

# 功能配置映射
FEATURE_CONFIG: Dict[str, Dict[str, str]] = {
    "auto_startup_messages": {
        "name": "开自动发送图文",
        "desc": "开机时推送欢迎图文到各话题",
        "icon": "🚀",
        "color": "#00d4aa"
    },
    "auto_startup_ad": {
        "name": "开机广告",
        "desc": "开机时发送一广告",
        "icon": "📢",
        "color": "#00d4aa"
    },
    "hourly_ads": {
        "name": "每小时广告轮播",
        "desc": "每小时自动轮播广告",
        "icon": "🔄",
        "color": "#ffa502"
    },
    "checkin": {
        "name": "每日签到系统",
        "desc": "连续签到奖励机制",
        "icon": "✅",
        "color": "#2ed573"
    },
    "wheel": {
        "name": "幸运转盘",
        "desc": "消耗积分转盘抽奖",
        "icon": "🎡",
        "color": "#ffa502"
    },
    "dice": {
        "name": "骰子对战功能",
        "desc": "群组骰子比大小对战",
        "icon": "🎲",
        "color": "#ff4757"
    },
    "blacklist_query": {
        "name": "黑名单查询",
        "desc": "封禁用户查询",
        "icon": "🔍",
        "color": "#3742fa"
    },
    "delete_commands": {
        "name": "自动删除指令",
        "desc": "自动删除机器人指令",
        "icon": "🗑️",
        "color": "#00d4aa"
    },
    "scheduled_greeting": {
        "name": "自动问候排程",
        "desc": "定时群组问候",
        "icon": "⏰",
        "color": "#ffa502"
    },
    "log_filter": {
        "name": "日志优化",
        "desc": "过滤 deleteMessage 日志",
        "icon": "📜",
        "color": "#3742fa"
    },
    "all_pages_have_back": {
        "name": "返回主选单按钮",
        "desc": "所有页面统一返回",
        "icon": "🔙",
        "color": "#00d4aa"
    }
}

# 导航菜单配置
NAV_MENU: List[Dict[str, str]] = [
    {"id": "dashboard", "icon": "📊", "title": "主画面概览", "desc": "整体状态监控"},
    {"id": "ads", "icon": "🖼️", "title": "轮播广告图文", "desc": "管理广告内容", "badge": "9"},
    {"id": "features", "icon": "⚙️", "title": "勾选附设功能", "desc": "开关各项功能"},
    {"id": "topics", "icon": "🗂️", "title": "群组信息设定", "desc": "话题状态管理"},
    {"id": "create", "icon": "➕", "title": "创建广告版面", "desc": "上传新广告"},
    {"id": "logs", "icon": "📜", "title": "日志与纪录", "desc": "系统日志查看", "badge": "Live"}
]

# 统计卡片配置
STAT_CARDS: List[Dict[str, any]] = [
    {
        "icon": "📢",
        "color": "green",
        "value": "9",
        "label": "轮播广告数量",
        "trend": "每小时自动轮播"
    },
    {
        "icon": "✅",
        "color": "blue",
        "value": "1,247",
        "label": "今日签到人数",
        "trend": "+86 较昨日"
    },
    {
        "icon": "🎲",
        "color": "orange",
        "value": "328",
        "label": "骰子对战场次",
        "trend": "活跃中"
    },
    {
        "icon": "🚫",
        "color": "pink",
        "value": "3",
        "label": "黑名单用户",
        "trend": "0 新增今日"
    }
]

# 页面标题映射
PAGE_TITLES: Dict[str, str] = {
    "dashboard": "主画面概览",
    "ads": "轮播广告图文",
    "features": "功能开关设置",
    "topics": "话题状态管理",
    "create": "创建新广告",
    "logs": "系统日志"
}

def get_feature_list(features: Dict[str, bool]) -> List[Dict[str, any]]:
    """将原始功能配置转换为前端格式"""
    feature_list = []
    for key, enabled in features.items():
        config = FEATURE_CONFIG.get(key, {
            "name": key.replace("_", " ").title(),
            "desc": "机器人功能模块",
            "icon": "⚙️",
            "color": "#6c757d"
        })
        feature_list.append({
            "key": key,
            "name": config["name"],
            "desc": config["desc"],
            "icon": config["icon"],
            "color": config["color"],
            "enabled": bool(enabled)
        })
    return feature_list