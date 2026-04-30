# -*- coding: utf-8 -*-
"""
Web 管理后台 (重构版)
使用独立的 web 目录，结构清晰，无重复代码
"""
import json
import logging
import threading
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, jsonify

from .config import get_feature_list, NAV_MENU, STAT_CARDS, PAGE_TITLES

logger = logging.getLogger(__name__)

# 创建 Flask 应用
app = Flask(
    __name__,
    template_folder=str(Path(__file__).resolve().parent / "templates"),
    static_folder=str(Path(__file__).resolve().parent / "static")
)


# ========== 数据加载函数 ==========

def get_features_config():
    """读取功能配置"""
    config_file = Path(__file__).resolve().parent.parent / "config" / "features.json"
    try:
        with open(config_file, "r", encoding="utf-8") as f:
            features = json.load(f)
        return get_feature_list(features)
    except Exception as e:
        logger.error(f"读取功能配置失败: {e}")
        return []


def load_ads() -> list:
    """載入所有廣告數據"""
    filepath = Path(__file__).resolve().parent.parent / "config" / "廣告輪播_html.json"
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            ads = data.get("ads", [])
            # 为每条广告添加标题（从html_content提取前50字）
            for ad in ads:
                if not ad.get("title"):
                    content = ad.get("html_content", "") or ad.get("content", "")
                    if content:
                        ad["title"] = (content[:50] + "..." if len(content) > 50 else content)
                    else:
                        ad["title"] = f"廣告 {ad.get('id', 'unknown')}"
            return ads
    except Exception as e:
        logger.error(f"載入廣告失敗: {e}")
        return []


def save_ads(ads: list) -> bool:
    """儲存所有廣告數據"""
    filepath = Path(__file__).resolve().parent.parent / "config" / "廣告輪播_html.json"
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        data["ads"] = ads
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info(f"廣告資料已儲存，共 {len(ads)} 條")
        # 通知廣告服務重新載入
        try:
            from bot.services.ads import ad_service
            ad_service.reload_ads()
        except Exception as e:
            logger.warning(f"重新載入廣告服務失敗: {e}")
        return True
    except Exception as e:
        logger.error(f"儲存廣告失敗: {e}")
        return False


def get_recent_logs(limit: int = 20):
    """从 bot.log 读取最近日志"""
    log_file = Path(__file__).resolve().parent.parent / "logs" / "bot.log"
    logs = []
    try:
        if log_file.exists():
            with open(log_file, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()[-limit:]
            for line in lines:
                if line.strip():
                    logs.append({
                        "time": line.split(" - ")[0] if " - " in line else "00:00:00",
                        "tag": {"class": "info", "text": "系统"},
                        "message": line[-100:].strip()
                    })
    except Exception as e:
        logger.error(f"读取日志失败: {e}")
    return logs[-limit:]


# ========== 路由 ==========

@app.route("/")
def index():
    """Dashboard 主页"""
    features = get_features_config()
    ads = load_ads()
    logs = get_recent_logs()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return render_template(
        "dashboard.html",
        features=features,
        ads=ads,
        logs=logs,
        now=now,
        nav_menu=NAV_MENU,
        stat_cards=STAT_CARDS
    )


# 功能開關 API
@app.route("/api/features", methods=["GET"])
def api_get_features():
    """API: 取得所有功能狀態"""
    return jsonify(get_features_config())


@app.route("/api/features", methods=["POST"])
def api_save_features():
    """API: 儲存功能設定"""
    from flask import request
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400

    # 写入 features.json
    config_file = Path(__file__).resolve().parent.parent / "config" / "features.json"
    try:
        # 读取现有配置
        with open(config_file, "r", encoding="utf-8") as f:
            current = json.load(f)
        # 更新
        current.update(data)
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=2, ensure_ascii=False)

        # 通知机器人重载
        try:
            from bot.utils.features import get_feature_manager
            get_feature_manager().load()
            logger.info("功能配置已更新")
        except Exception as e:
            logger.warning(f"重载功能管理器失败: {e}")

        return jsonify({"status": "success", "features": current})
    except Exception as e:
        logger.error(f"保存功能配置失败: {e}")
        return jsonify({"error": "Save failed"}), 500


# 廣告管理 API
@app.route("/api/ads", methods=["GET"])
def api_get_ads():
    """API: 取得所有廣告"""
    return jsonify(load_ads())


@app.route("/api/ads/<ad_id>", methods=["PUT"])
def api_update_ad(ad_id):
    """API: 更新單條廣告"""
    from flask import request
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    ads = load_ads()
    idx = next((i for i, a in enumerate(ads) if a["id"] == ad_id), None)
    if idx is None:
        return jsonify({"error": "Ad not found"}), 404
    # 合併更新
    ads[idx] = {**ads[idx], **data}
    if save_ads(ads):
        return jsonify({"status": "success", "ad": ads[idx]})
    else:
        return jsonify({"error": "Save failed"}), 500


@app.route("/api/ads/<ad_id>", methods=["DELETE"])
def api_delete_ad(ad_id):
    """API: 刪除單條廣告"""
    ads = load_ads()
    before = len(ads)
    ads = [a for a in ads if a["id"] != ad_id]
    if len(ads) == before:
        return jsonify({"error": "Ad not found"}), 404
    if save_ads(ads):
        return jsonify({"status": "success", "deleted": ad_id})
    else:
        return jsonify({"error": "Delete failed"}), 500


@app.route("/api/restart", methods=["POST"])
def api_restart():
    """API: 重啟機器人（未實現）"""
    return jsonify({"status": "not_implemented", "message": "請手動重啟機器人"})


def start_web_admin(host: str = "0.0.0.0", port: int = 8080) -> threading.Thread:
    """
    在背景線程啟動 Web 管理介面

    Returns:
        threading.Thread: 執行緒對象
    """
    thread = threading.Thread(
        target=lambda: app.run(host=host, port=port, debug=False, use_reloader=False),
        daemon=True,
        name="WebAdmin"
    )
    thread.start()
    logger.info(f"🌐 Web 管理後台已啟動: http://{host}:{port}")
    return thread
