# -*- coding: utf-8 -*-
"""
JSON 配置載入工具
負責載入所有話題配置、廣告資料、黑名單、按鈕映射等
"""
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from bot.config.settings import settings

logger = logging.getLogger(__name__)


def _clean_image_path(image: str | None) -> str | None:
    """清理圖片路徑中的機器人前綴"""
    if not image:
        return None
    return image.replace("@KooTinLBoT\\", "").replace("@KooTinLBoT/", "").replace("@KooTinLBoT", "")


def load_preset_config(file_path: Path | str | None = None) -> dict[int, dict]:
    """
    載入預設圖文配置
    支援新格式（messages 陣列）與舊格式（單個 text/buttons）
    支援 html_content 字段（HTML 格式配置）
    """
    if file_path is None:
        file_path = settings.PRESET_JSON

    config: dict[int, dict] = {}
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        for topic in data.get("topics", []):
            topic_id = topic["id"]
            image = _clean_image_path(topic.get("image"))
            topic_name = topic.get("name", f"話題{topic_id}")

            # 提取訊息列表，支援三種格式：
            # 1. messages 數組（新格式）
            # 2. variants 數組（簽到版、博彩版等格式）
            # 3. 舊格式（單個 text/html_content + buttons + image）
            messages = []

            if "messages" in topic:
                # 新格式：messages 數組
                for msg in topic["messages"]:
                    text = msg.get("html_content") or msg.get("text", "")
                    text = text.replace('<br>', '\n').replace('<BR>', '\n')
                    messages.append({
                        "text": text,
                        "buttons": msg.get("buttons", []),
                        "image": _clean_image_path(msg.get("image")),
                    })

            elif "variants" in topic:
                # variants 格式：每個 variant 就是一則獨立的圖文
                logger.info(f"[config_loader] 話題 {topic_id} ({topic_name}) 使用 variants 格式，共 {len(topic['variants'])} 個變體")
                for variant in topic["variants"]:
                    text = variant.get("html_content") or variant.get("text", "")
                    text = text.replace('<br>', '\n').replace('<BR>', '\n')
                    messages.append({
                        "text": text,
                        "buttons": variant.get("buttons", []),
                        "image": _clean_image_path(variant.get("image")),
                    })

            else:
                # 舊格式：單個圖文，轉換為 messages 數組以保持一致性
                text = topic.get("html_content") or topic.get("text", "")
                text = text.replace('<br>', '\n').replace('<BR>', '\n')
                messages.append({
                    "text": text,
                    "buttons": topic.get("buttons", []),
                    "image": image,
                })

            config[topic_id] = {
                "name": topic_name,
                "image": image,
                "messages": messages,
                "rotation_interval_hours": topic.get("rotation_interval_hours", 1),
                "current_message_index": 0,
            }

        logger.info(f"預設圖文載入完成，共 {len(config)} 個話題")
    except Exception as e:
        logger.error(f"讀取預設圖文配置失敗: {e}")

    return config


def load_ads_from_json(file_path: Path | str | None = None) -> list[dict]:
    """載入廣告輪播資料，支援 html_content 字段"""
    if file_path is None:
        file_path = settings.ADS_JSON

    ads: list[dict] = []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        for ad in data.get("ads", []):
            if ad.get("image"):
                ad["image"] = _clean_image_path(ad["image"])
            # 支援 html_content 字段，優先使用，並替換 <br> 為 \n
            if "html_content" in ad:
                ad["content"] = ad["html_content"].replace('<br>', '\n').replace('<br>', '\n')
            ads.append(ad)

        logger.info(f"廣告輪播載入完成，共 {len(ads)} 則廣告")
    except Exception as e:
        logger.error(f"讀取廣告輪播配置失敗: {e}")

    return ads


def load_button_mappings(file_path: Path | str | None = None) -> dict[str, str]:
    """載入按鈕回調映射"""
    if file_path is None:
        file_path = settings.BUTTON_MAP_JSON

    mapping: dict[str, str] = {}
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        for item in data.get("button_mappings", []):
            if "callback_data" in item and "handler" in item:
                mapping[item["callback_data"]] = item["handler"]

        logger.info(f"按鈕回調映射載入完成，共 {len(mapping)} 個")
    except Exception as e:
        logger.error(f"讀取按鈕回應配置失敗: {e}")

    return mapping


def load_blacklist_from_json(file_path: Path | str | None = None) -> list[dict]:
    """載入黑名單資料，支援 html_content 字段"""
    if file_path is None:
        file_path = settings.BLACKLIST_JSON

    blacklist: list[dict] = []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        blacklist = data.get("blacklist", [])
        for entry in blacklist:
            if "images" in entry:
                entry["images"] = [_clean_image_path(img) for img in entry["images"]]
            # 支援 html_content 字段，優先使用，並替換 <br> 為 \n
            if "html_content" in entry:
                entry["text"] = entry["html_content"].replace('<br>', '\n').replace('<br>', '\n')
        logger.info(f"黑名單載入完成，共 {len(blacklist)} 則")
    except Exception as e:
        logger.error(f"讀取黑名單配置失敗: {e}")

    return blacklist


def load_prizes(file_path: Path | str | None = None) -> list[list]:
    """載入輪盤獎品配置"""
    if file_path is None:
        file_path = settings.PRIZES_FILE

    try:
        if isinstance(file_path, (str, Path)) and os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                prizes = json.load(f)
            logger.info("獎品配置載入成功")
            return prizes
    except Exception as e:
        logger.error(f"載入獎品配置失敗: {e}")

    # 回傳預設獎品
    logger.info("使用預設獎品配置")
    return settings.DEFAULT_PRIZES.copy()


def get_current_topic_message(preset_config: dict, topic_id: int) -> dict[str, Any] | None:
    """
    取得指定話題目前輪播的圖文訊息
    兼容新舊格式，自動合併 buttons 與 buttons_2（第二行按鈕）
    """
    if topic_id not in preset_config:
        return None

    topic = preset_config[topic_id]
    messages = topic.get("messages", [])

    if messages:
        idx = topic.get("current_message_index", 0)
        if 0 <= idx < len(messages):
            msg = messages[idx]
            # 提取主要按鈕和二階按鈕（如果有），合併為二維數組
            buttons = msg.get("buttons", [])
            buttons_2 = msg.get("buttons_2", [])
            all_buttons = [buttons, buttons_2] if buttons_2 else (buttons if buttons else [])

            return {
                "text": msg.get("text", ""),
                "buttons": all_buttons,
                "image": msg.get("image") or topic.get("image", ""),
            }

    # 舊格式降級：使用話題級別
    buttons = topic.get("buttons", [])
    buttons_2 = topic.get("buttons_2", [])
    all_buttons = [buttons, buttons_2] if buttons_2 else (buttons if buttons else [])

    return {
        "text": topic.get("text", ""),
        "buttons": all_buttons,
        "image": topic.get("image", ""),
    }


def rotate_topic_message(preset_config: dict, topic_id: int) -> int:
    """
    輪播指定話題到下一則訊息
    返回新的索引值
    """
    if topic_id not in preset_config:
        return 0

    topic = preset_config[topic_id]
    messages = topic.get("messages", [])
    if not messages or len(messages) <= 1:
        return 0

    current = topic.get("current_message_index", 0)
    next_idx = (current + 1) % len(messages)
    preset_config[topic_id]["current_message_index"] = next_idx
    return next_idx
