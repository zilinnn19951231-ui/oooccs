# -*- coding: utf-8 -*-
"""
黑名單管理服務
處理黑名單資料載入、發送、動態新增
"""
import json
import logging
from pathlib import Path
from typing import Optional, List

from telegram import Bot, InputMediaPhoto
from telegram.ext import Application

from bot.config.settings import settings
from bot.services.database import db
from bot.utils.helpers import log_sent_message, resolve_image_path
from bot.utils.keyboards import build_preset_keyboard
from bot.utils.config_loader import load_blacklist_from_json

logger = logging.getLogger(__name__)


class BlacklistService:
    """黑名單管理服務"""

    def __init__(self):
        self._blacklist_data: list[dict] = []

    @property
    def entries(self) -> list[dict]:
        """取得目前黑名單條目"""
        return self._blacklist_data.copy()

    @property
    def count(self) -> int:
        """黑名單條目數量"""
        return len(self._blacklist_data)

    def reload(self) -> None:
        """重新載入黑名單資料"""
        self._blacklist_data = load_blacklist_from_json()
        logger.info(f"黑名單資料已重新載入，共 {self.count} 則")

    async def send_blacklist(
        self,
        bot: Bot,
        chat_id: Optional[int] = None,
        thread_id: Optional[int] = None,
    ) -> int:
        """
        發送所有黑名單條目到指定話題
        返回成功發送的數量

        注意：每個黑名單條目若是多圖片，會整合為一個媒體組（Media Group）發送
        """
        target_chat = chat_id or settings.GROUP_ID
        target_thread = thread_id or settings.TOPIC_BLACKLIST

        if not self._blacklist_data:
            logger.warning("黑名單資料為空")
            return 0

        sent_count = 0
        for entry in self._blacklist_data:
            try:
                images: List[str] = entry.get("images", [])
                text = entry.get("text", "")

                if images:
                    # 收集所有有效的圖片路徑
                    valid_images = []
                    for img_path in images:
                        resolved = resolve_image_path(img_path)
                        if not resolved or not resolved.exists():
                            logger.error(f"黑名單圖片不存在: {img_path}")
                            continue
                        valid_images.append((img_path, resolved))

                    if not valid_images:
                        logger.warning(f"黑名單條目 {entry.get('id', '?')} 所有圖片都無效，跳過")
                        continue

                    # 構建媒體組：所有圖片整合為一個訊息
                    media_group = []
                    for i, (img_path, resolved_path) in enumerate(valid_images):
                        # 只有第一張圖片加上文字說明
                        caption = text if i == 0 else None
                        # 讀取圖片為 bytes，避免文件句柄保持打開
                        with open(resolved_path, "rb") as f:
                            img_bytes = f.read()
                        media_group.append(
                            InputMediaPhoto(
                                media=img_bytes,
                                caption=caption,
                                parse_mode="HTML" if caption else None,
                            )
                        )

                    # 發送媒體組（一則訊息包含所有圖片）
                    messages = await bot.send_media_group(
                        chat_id=target_chat,
                        message_thread_id=target_thread,
                        media=media_group,
                    )

                    # 詳細日誌：記錄媒體組所有資訊
                    first_msg = messages[0] if messages else None
                    logger.info(
                        f"📤 [黑單發送] 條目 #{entry.get('id', '?')} | "
                        f"聊天室: {target_chat} | 話題: {target_thread} | "
                        f"媒體組: {len(media_group)}張圖片 | "
                        f"訊息ID: {first_msg.message_id if first_msg else 'N/A'} | "
                        f"文字前50字: {text[:50]!r}"
                    )

                else:
                    # 僅文字，發送單條訊息
                    msg = await bot.send_message(
                        chat_id=target_chat,
                        message_thread_id=target_thread,
                        text=text,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                    logger.info(
                        f"📤 [黑單發送] 條目 #{entry.get('id', '?')} | "
                        f"聊天室: {target_chat} | 話題: {target_thread} | "
                        f"類型: text | 訊息ID: {msg.message_id} | "
                        f"文字前50字: {text[:50]!r}"
                    )

                sent_count += 1

            except Exception as e:
                logger.error(f"發送黑名單條目失敗: {e}", exc_info=True)

        logger.info(f"黑名單發送完成，共 {sent_count} 則")
        return sent_count

    async def add_entry_from_reply(
        self,
        replied_message: "Message",
        added_by: int,
    ) -> bool:
        """
        從回覆的訊息新增黑名單條目
        提取文字和圖片資訊存入資料庫
        """
        try:
            text_content = replied_message.text or replied_message.caption or ""
            image_paths = []

            # 提取圖片
            if replied_message.photo:
                # 取得最大尺寸的圖片
                photo = replied_message.photo[-1]
                image_paths.append(f"photo_{photo.file_id}")
            elif replied_message.document:
                image_paths.append(f"doc_{replied_message.document.file_id}")

            # 存入資料庫
            await db.add_blacklist_entry(
                source_message_id=replied_message.message_id,
                text_content=text_content,
                image_paths=json.dumps(image_paths, ensure_ascii=False),
                added_by=added_by,
            )

            logger.info(f"黑名單條目已新增（由 {added_by} 添加）")
            return True

        except Exception as e:
            logger.error(f"新增黑名單條目失敗: {e}")
            return False


# 全域黑名單服務實例
blacklist_service = BlacklistService()