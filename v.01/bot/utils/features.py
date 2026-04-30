# -*- coding: utf-8 -*-
"""
功能開關管理器
讀取和管理所有功能的啟用狀態
"""
import json
import logging
from pathlib import Path
from typing import Dict

logger = logging.getLogger(__name__)

class FeatureManager:
    """功能管理器"""

    def __init__(self, filepath: Path):
        self.filepath = filepath
        self._features: Dict[str, bool] = {}
        self.load()

    def load(self) -> None:
        """從檔案載入功能設定"""
        if not self.filepath.exists():
            logger.warning(f"功能設定檔案不存在: {self.filepath}")
            return

        try:
            with open(self.filepath, "r", encoding="utf-8") as f:
                self._features = json.load(f)
            logger.info(f"功能設定已載入: {self._features}")
        except Exception as e:
            logger.error(f"載入功能設定失敗: {e}")

    def save(self, features: Dict[str, bool]) -> bool:
        """儲存功能設定"""
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(features, f, indent=2, ensure_ascii=False)
            self._features = features
            logger.info(f"功能設定已儲存: {features}")
            return True
        except Exception as e:
            logger.error(f"儲存功能設定失敗: {e}")
            return False

    def get(self, name: str, default: bool = True) -> bool:
        """取得功能狀態"""
        return self._features.get(name, default)

    def all(self) -> Dict[str, bool]:
        """取得所有功能狀態"""
        return self._features.copy()

    def toggle(self, name: str, enabled: bool) -> None:
        """切換功能狀態"""
        self._features[name] = enabled


# 全域功能管理器實例（延遲初始化）
_feature_manager = None


def get_feature_manager() -> FeatureManager:
    """取得功能管理器單例"""
    global _feature_manager
    if _feature_manager is None:
        from bot.config.settings import settings
        _feature_manager = FeatureManager(settings.CONFIG_DIR / "features.json")
    return _feature_manager
