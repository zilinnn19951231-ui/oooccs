# -*- coding: utf-8 -*-
"""
统一配置管理系统
管理所有功能配置、页面配置、API配置等
"""
from pathlib import Path
from typing import Dict, List, Any
import json

class ConfigManager:
    """配置管理器"""

    def __init__(self, base_path: Path):
        self.base_path = base_path
        self._cache = {}

    def get_features_config(self) -> Dict[str, Dict[str, Any]]:
        """获取功能配置"""
        if 'features_config' not in self._cache:
            config_file = self.base_path / "config" / "features.json"
            try:
                with open(config_file, "r", encoding="utf-8") as f:
                    raw_config = json.load(f)
                self._cache['features_config'] = self._build_features_config(raw_config)
            except Exception:
                self._cache['features_config'] = {}
        return self._cache['features_config']

    def _build_features_config(self, raw: Dict[str, bool]) -> Dict[str, Dict[str, Any]]:
        """构建功能配置"""
        mapping = {
            "auto_startup_messages": {
                "name": "开自动发送图文",
                "desc": "开机时推送欢迎图文到各话题",
                "icon": "🚀", "color": "#00d4aa"
            },
            "auto_startup_ad": {
                "name": "开机广告",
                "desc": "开机时发送一广告",
                "icon": "📢", "color": "#00d4aa"
            },
            "hourly_ads": {
                "name": "每小时广告轮播",
                "desc": "每小时自动轮播广告",
                "icon": "🔄", "color": "#ffa502"
            },
            "checkin": {
                "name": "每日签到系统",
                "desc": "连续签到奖励机制",
                "icon": "✅", "color": "#2ed573"
            },
            "wheel": {
                "name": "幸运转盘",
                "desc": "消耗积分转盘抽奖",
                "icon": "🎡", "color": "#ffa502"
            },
            "dice": {
                "name": "骰子对战功能",
                "desc": "群组骰子比大小对战",
                "icon": "🎲", "color": "#ff4757"
            },
            "blacklist_query": {
                "name": "黑名单查询",
                "desc": "封禁用户查询",
                "icon": "🔍", "color": "#3742fa"
            },
            "delete_commands": {
                "name": "自动删除指令",
                "desc": "自动删除机器人指令",
                "icon": "🗑️", "color": "#00d4aa"
            },
            "scheduled_greeting": {
                "name": "自动问候排程",
                "desc": "定时群组问候",
                "icon": "⏰", "color": "#ffa502"
            },
            "log_filter": {
                "name": "日志优化",
                "desc": "过滤 deleteMessage 日志",
                "icon": "📜", "color": "#3742fa"
            },
            "all_pages_have_back": {
                "name": "返回主选单按钮",
                "desc": "所有页面统一返回",
                "icon": "🔙", "color": "#00d4aa"
            }
        }

        result = {}
        for key, enabled in raw.items():
            config = mapping.get(key, {
                "name": key.replace("_", " ").title(),
                "desc": "机器人功能模块",
                "icon": "⚙️", "color": "#6c757d"
            })
            result[key] = {**config, "enabled": bool(enabled)}
        return result

    def get_nav_menu(self) -> List[Dict[str, str]]:
        """获取导航菜单配置"""
        return [
            {"id": "dashboard", "icon": "📊", "title": "主画面概览", "desc": "整体状态监控"},
            {"id": "ads", "icon": "🖼️", "title": "轮播广告图文", "desc": "管理广告内容", "badge": "9"},
            {"id": "features", "icon": "⚙️", "title": "勾选附设功能", "desc": "开关各项功能"},
            {"id": "topics", "icon": "🗂️", "title": "群组信息设定", "desc": "话题状态管理"},
            {"id": "create", "icon": "➕", "title": "创建广告版面", "desc": "上传新广告"},
            {"id": "logs", "icon": "📜", "title": "日志与纪录", "desc": "系统日志查看", "badge": "Live"}
        ]

    def get_stat_cards(self) -> List[Dict[str, Any]]:
        """获取统计卡片配置"""
        return [
            {"icon": "📢", "color": "green", "value": "9", "label": "轮播广告数量", "trend": "每小时自动轮播"},
            {"icon": "✅", "color": "blue", "value": "1,247", "label": "今日签到人数", "trend": "+86 较昨日"},
            {"icon": "🎲", "color": "orange", "value": "328", "label": "骰子对战场次", "trend": "活跃中"},
            {"icon": "🚫", "color": "pink", "value": "3", "label": "黑名单用户", "trend": "0 新增今日"}
        ]

    def get_page_titles(self) -> Dict[str, str]:
        """获取页面标题映射"""
        return {
            "dashboard": "主画面概览",
            "ads": "轮播广告图文",
            "features": "功能开关设置",
            "topics": "话题状态管理",
            "create": "创建新广告",
            "logs": "系统日志"
        }

    def get_topic_settings(self) -> Dict[str, Any]:
        """获取话题设置"""
        return {
            "TOPIC_CHAT": "聊天版",
            "TOPIC_CHECKIN": "签到版",
            "TOPIC_GAMBLE": "博彩版",
            "TOPIC_DICE": "骰子版",
            "TOPIC_AD": "广告板",
            "TOPIC_BLACKLIST": "黑单版"
        }

    def clear_cache(self):
        """清除缓存"""
        self._cache = {}

# 全局配置管理器实例
_config_manager = None

def get_config_manager() -> ConfigManager:
    """获取配置管理器单例"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager(Path(__file__).parent.parent)
    return _config_manager