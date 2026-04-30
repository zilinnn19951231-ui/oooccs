# -*- coding: utf-8 -*-
"""
Web 管理後台
提供圖形化介面控制機器人功能開關
"""
import json
import logging
import threading
from pathlib import Path
from flask import Flask, render_template, request, jsonify

logger = logging.getLogger(__name__)

# 創建 Flask 應用
app = Flask(__name__,
            template_folder=str(Path(__file__).parent / "templates"),
            static_folder=str(Path(__file__).parent / "static"))


def get_features_file() -> Path:
    """取得功能設定檔路徑"""
    from bot.config.settings import settings
    return settings.CONFIG_DIR / "features.json"


def load_features() -> dict:
    """載入功能設定"""
    filepath = get_features_file()
    if not filepath.exists():
        logger.error(f"功能設定檔不存在: {filepath}")
        return {}
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"載入功能設定失敗: {e}")
        return {}


def save_features(features: dict) -> bool:
    """儲存功能設定"""
    filepath = get_features_file()
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(features, f, indent=2, ensure_ascii=False)
        logger.info(f"功能設定已儲存: {features}")
        return True
    except Exception as e:
        logger.error(f"儲存功能設定失敗: {e}")
        return False


def load_ads() -> list:
    """載入所有廣告數據"""
    # 修正路径：web_admin.py 在 telegram-bot/ 目录下
    filepath = Path(__file__).resolve().parent / "config" / "廣告輪播_html.json"
    if not filepath.exists():
        logger.error(f"广告设定档不存在: {filepath}")
        return []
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
        logger.error(f"載入廣告失敗: {e}", exc_info=True)
        return []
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
        logger.error(f"載入廣告失敗: {e}", exc_info=True)
        return []


def save_ads(ads: list) -> bool:
    """儲存所有廣告數據"""
    filepath = Path(__file__).resolve().parent / "config" / "廣告輪播_html.json"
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


@app.route("/")
def index():
    """管理介面首頁 - Dashboard"""
    try:
        features = load_features()
        ads = load_ads()
        return render_template("dashboard.html", features=features, ads=ads)
    except Exception as e:
        logger.error(f"首頁載入失敗: {e}", exc_info=True)
        return f"伺服器錯誤: {str(e)}", 500
    except Exception as e:
        logger.error(f"首頁載入失敗: {e}", exc_info=True)
        return f"伺服器錯誤: {str(e)}", 500


# 功能開關 API
@app.route("/api/features", methods=["GET"])
def api_get_features():
    """API: 取得所有功能狀態"""
    return jsonify(load_features())


@app.route("/api/features", methods=["POST"])
def api_save_features():
    """API: 儲存功能設定"""
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400

    # 驗證 data 是否為布林值 dict
    for key, value in data.items():
        if not isinstance(value, bool):
            return jsonify({"error": f"Invalid value for {key}: must be boolean"}), 400

    if save_features(data):
        # 重新載入全域功能管理器（讓機器人即時生效）
        try:
            from bot.utils.features import get_feature_manager
            get_feature_manager().load()
            logger.info("功能設定已更新，全域管理器已重載")
        except Exception as e:
            logger.error(f"重新載入功能管理器失敗: {e}")
        return jsonify({"status": "success", "features": data})
    else:
        return jsonify({"error": "儲存失敗"}), 500


# 廣告管理 API
@app.route("/api/ads", methods=["GET"])
def api_get_ads():
    """API: 取得所有廣告"""
    return jsonify(load_ads())


@app.route("/api/ads", methods=["POST"])
def api_create_ad():
    """API: 創建新廣告"""
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    ads = load_ads()
    # 生成新 ID
    new_id = str(max([int(a.get("id", 0)) for a in ads] + [0]) + 1)
    data["id"] = new_id
    ads.append(data)
    if save_ads(ads):
        return jsonify({"status": "success", "ad": data})
    else:
        return jsonify({"error": "Create failed"}), 500


@app.route("/api/ads/<ad_id>", methods=["PUT"])
def api_update_ad(ad_id):
    """API: 更新單條廣告"""
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    ads = load_ads()
    idx = next((i for i, a in enumerate(ads) if a["id"] == ad_id), None)
    if idx is None:
        return jsonify({"error": "Ad not found"}), 404
    # 合併更新（保留未傳送的欄位）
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
