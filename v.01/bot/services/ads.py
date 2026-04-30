# -*- coding: utf-8 -*-
"""
廣告排程服務
處理廣告輪播、夜間自動停播、索引管理
"""
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from telegram import Bot, InlineKeyboardMarkup
from telegram.ext import Application

from bot.config.settings import settings
from bot.services.database import db
from bot.utils.helpers import is_night_time, log_sent_message, resolve_image_path
from bot.utils.keyboards import build_ad_keyboard
from bot.utils.config_loader import load_ads_from_json

logger = logging.getLogger(__name__)


class AdService:
    """廣告輪播服務"""

    def __init__(self):
        self._ads_data: list[dict] = []
        self._ad_index: int = 0
        self._application: Optional[Application] = None

    @property
    def ads_count(self) -> int:
        """目前載入的廣告總數"""
        return len(self._ads_data)

    @property
    def current_index(self) -> int:
        """目前廣告索引"""
        return self._ad_index

    def initialize(self, application: Application) -> None:
        """初始化廣告服務"""
        self._application = application
        self.reload_ads()
        logger.info(f"廣告服務初始化完成，共 {self.ads_count} 則廣告，初始索引: {self._ad_index}")
        if self._ads_data:
            logger.debug(f"廣告列表: {[ad.get('id') for ad in self._ads_data]}")

    def reload_ads(self) -> None:
        """重新載入廣告資料"""
        self._ads_data = load_ads_from_json()
        logger.info(f"廣告資料已重新載入，共 {self.ads_count} 則")

    async def load_state(self) -> None:
        """從資料庫載入廣告索引狀態"""
        self._ad_index = await db.get_ad_index()
        logger.info(f"廣告索引已載入: {self._ad_index}")

    async def save_state(self) -> None:
        """儲存廣告索引狀態"""
        await db.save_ad_index(self._ad_index)
        logger.debug(f"廣告索引已儲存: {self._ad_index}")

    def _get_current_ad(self) -> Optional[dict]:
        """取得目前應發送的廣告"""
        if not self._ads_data:
            return None
        return self._ads_data[self._ad_index]

    def _advance_index(self) -> None:
        """推進到下一則廣告"""
        if self._ads_data:
            self._ad_index = (self._ad_index + 1) % len(self._ads_data)

    async def send_ad(
        self,
        bot: Bot,
        chat_id: Optional[int] = None,
        thread_id: Optional[int] = None,
        force: bool = False,
    ) -> bool:
        """
        發送一則廣告

        Args:
            bot: Bot 實例
            chat_id: 目標聊天室 ID，預設為群組 ID
            thread_id: 目標話題 ID，預設為廣告版（如不存在則發到主聊天）
            force: 是否強制發送（無視夜間時段）

        Returns:
            bool: 是否成功發送
        """
        if self._application is None and bot is None:
            logger.error("廣告服務尚未初始化")
            return False

        # 夜間檢查
        if not force and is_night_time():
            logger.info("目前為夜間時段，跳過廣告發送")
            return False

        current_ad = self._get_current_ad()
        if current_ad is None:
            logger.warning("沒有可發送的廣告")
            return False

        target_chat = chat_id or settings.GROUP_ID
        target_thread = thread_id or settings.TOPIC_AD

        logger.info(f"準備發送廣告 #{self._ad_index}, ID: {current_ad.get('id', 'unknown')}, 目標: chat={target_chat}, thread={target_thread}")

        try:
            keyboard = build_ad_keyboard(current_ad.get("buttons", []))
            text = current_ad.get("content", "") or None
            # 替换 HTML 标签为换行符
            if text:
                text = text.replace('<br>', '\n').replace('<BR>', '\n')
            image_path = current_ad.get("image")
            logger.debug(f"廣告內容: text_len={len(text) if text else 0}, image={image_path}")

            # 解析圖片路徑
            resolved_path = resolve_image_path(image_path)
            logger.debug(f"圖片路徑解析: {image_path} -> {resolved_path}")

            if resolved_path and resolved_path.exists():
                # 檢查是否為影片
                if resolved_path.suffix.lower() in (".mov", ".mp4"):
                    with open(resolved_path, "rb") as f:
                        msg = await bot.send_video(
                            chat_id=target_chat,
                            message_thread_id=target_thread,
                            video=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                        )
                    log_sent_message(
                        target_chat, target_thread, "video",
                        text[:50] if text else "[影片]",
                        f"Message ID: {msg.message_id}",
                    )
                else:
                    with open(resolved_path, "rb") as f:
                        msg = await bot.send_photo(
                            chat_id=target_chat,
                            message_thread_id=target_thread,
                            photo=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                        )
                    log_sent_message(
                        target_chat, target_thread, "photo",
                        text[:50] if text else "[圖片]",
                        f"Message ID: {msg.message_id}",
                    )
            else:
                # 純文字廣告
                logger.info(f"圖片不存在或路徑為空，發送純文字廣告")
                try:
                    msg = await bot.send_message(
                        chat_id=target_chat,
                        message_thread_id=target_thread,
                        text=text or " ",
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )
                except Exception as thread_error:
                    # 如果話題不存在，嘗試發送到主聊天（不指定 thread_id）
                    if "Message thread not found" in str(thread_error):
                        logger.warning(f"話題 {target_thread} 不存在，改為發送到主聊天")
                        msg = await bot.send_message(
                            chat_id=target_chat,
                            text=text or " ",
                            reply_markup=keyboard,
                            parse_mode="HTML",
                            disable_web_page_preview=True,
                        )
                        target_thread = None  # 清除話題標記
                    else:
                        raise thread_error

                log_sent_message(
                    target_chat, target_thread, "text",
                    text[:50] if text else "[純文字]",
                    f"Message ID: {msg.message_id}",
                )

            logger.info(
                f"廣告發送成功 #{self._ad_index} "
                f"(ID: {current_ad.get('id', 'unknown')})"
            )

            # 推進索引並儲存
            self._advance_index()
            await self.save_state()
            return True

        except Exception as e:
            logger.error(f"發送廣告失敗: {e}", exc_info=True)
            return False

        # 夜間檢查
        if not force and is_night_time():
            logger.info("目前為夜間時段，跳過廣告發送")
            return False

        current_ad = self._get_current_ad()
        if current_ad is None:
            logger.warning("沒有可發送的廣告 (ads_data is empty)")
            return False

        target_chat = chat_id or settings.GROUP_ID
        target_thread = thread_id or settings.TOPIC_AD

        logger.info(f"準備發送廣告 #{self._ad_index}, ID: {current_ad.get('id', 'unknown')}, 目標: chat={target_chat}, thread={target_thread}")

        try:
            keyboard = build_ad_keyboard(current_ad.get("buttons", []))
            text = current_ad.get("content", "") or None
            # 替换 HTML 标签为换行符
            if text:
                text = text.replace('<br>', '\n').replace('<BR>', '\n')
            image_path = current_ad.get("image")
            logger.debug(f"廣告內容: text_len={len(text) if text else 0}, image={image_path}")

            # 解析圖片路徑
            resolved_path = resolve_image_path(image_path)
            logger.debug(f"圖片路徑解析: {image_path} -> {resolved_path}")

            if resolved_path and resolved_path.exists():
                # 檢查是否為影片
                if resolved_path.suffix.lower() in (".mov", ".mp4"):
                    with open(resolved_path, "rb") as f:
                        msg = await bot.send_video(
                            chat_id=target_chat,
                            message_thread_id=target_thread,
                            video=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                        )
                    log_sent_message(
                        target_chat, target_thread, "video",
                        text[:50] if text else "[影片]",
                        f"Message ID: {msg.message_id}",
                    )
                else:
                    with open(resolved_path, "rb") as f:
                        msg = await bot.send_photo(
                            chat_id=target_chat,
                            message_thread_id=target_thread,
                            photo=f,
                            caption=text,
                            reply_markup=keyboard,
                            parse_mode="HTML",
                        )
                    log_sent_message(
                        target_chat, target_thread, "photo",
                        text[:50] if text else "[圖片]",
                        f"Message ID: {msg.message_id}",
                    )
            else:
                # 純文字廣告
                logger.info(f"圖片不存在或路徑為空，發送純文字廣告")
                msg = await bot.send_message(
                    chat_id=target_chat,
                    message_thread_id=target_thread,
                    text=text or " ",
                    reply_markup=keyboard,
                    parse_mode="HTML",
                    disable_web_page_preview=True,
                )
                log_sent_message(
                    target_chat, target_thread, "text",
                    text[:50] if text else "[純文字]",
                    f"Message ID: {msg.message_id}",
                )

            logger.info(
                f"廣告發送成功 #{self._ad_index} "
                f"(ID: {current_ad.get('id', 'unknown')})"
            )

            # 推進索引並儲存
            self._advance_index()
            await self.save_state()
            return True

        except Exception as e:
            logger.error(f"發送廣告失敗: {e}", exc_info=True)
            return False

    async def send_all_ads(
        self,
        bot: Bot,
        chat_id: Optional[int] = None,
        thread_id: Optional[int] = None,
    ) -> int:
        """
        發送所有廣告
        返回實際發送成功的數量
        """
        if not self._ads_data:
            return 0

        target_chat = chat_id or settings.GROUP_ID
        target_thread = thread_id or settings.TOPIC_AD
        total = len(self._ads_data)
        start_index = self._ad_index
        sent_count = 0

        logger.info(f"開始批量發送廣告，當前索引: {start_index}，共 {total} 則")

        for i in range(total):
            current_idx = (start_index + i) % total
            ad = self._ads_data[current_idx]

            try:
                keyboard = build_ad_keyboard(ad.get("buttons", []))
                text = ad.get("content", "") or None
                image_path = ad.get("image")
                resolved_path = resolve_image_path(image_path)

                if resolved_path and resolved_path.exists():
                    if resolved_path.suffix.lower() in (".mov", ".mp4"):
                        with open(resolved_path, "rb") as f:
                            msg = await bot.send_video(
                                chat_id=target_chat,
                                message_thread_id=target_thread,
                                video=f,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                    else:
                        with open(resolved_path, "rb") as f:
                            msg = await bot.send_photo(
                                chat_id=target_chat,
                                message_thread_id=target_thread,
                                photo=f,
                                caption=text,
                                reply_markup=keyboard,
                                parse_mode="HTML",
                            )
                else:
                    msg = await bot.send_message(
                        chat_id=target_chat,
                        message_thread_id=target_thread,
                        text=text or " ",
                        reply_markup=keyboard,
                        parse_mode="HTML",
                        disable_web_page_preview=True,
                    )

                sent_count += 1
                logger.debug(f"批量發送廣告 #{current_idx} 成功")

            except Exception as e:
                logger.error(f"批量發送廣告 #{current_idx} 失敗: {e}")

        # 更新索引
        self._ad_index = (start_index + sent_count) % total
        await self.save_state()

        logger.info(f"批量發送完成，成功 {sent_count}/{total} 則，新索引: {self._ad_index}")
        return sent_count


# 全域廣告服務實例
ad_service = AdService()