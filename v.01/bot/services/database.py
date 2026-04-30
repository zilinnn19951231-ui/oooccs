# -*- coding: utf-8 -*-
"""
SQLite 非同步資料庫層
使用 aiosqlite + WAL 模式優化並發效能
"""
import asyncio
import logging
from typing import Optional
from contextlib import asynccontextmanager

import aiosqlite

from bot.config.settings import settings
from bot.models.user import User

logger = logging.getLogger(__name__)


class DatabaseManager:
    """非同步 SQLite 資料庫管理器（單例模式）"""

    _instance: Optional["DatabaseManager"] = None
    _lock = asyncio.Lock()

    def __new__(cls) -> "DatabaseManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if self._initialized:
            return
        self._db: Optional[aiosqlite.Connection] = None
        self._initialized = True

    async def initialize(self) -> None:
        """初始化資料庫連線與表格結構"""
        if self._db is not None:
            return

        settings.ensure_directories()

        self._db = await aiosqlite.connect(str(settings.DATABASE_PATH))
        self._db.row_factory = aiosqlite.Row

        # 啟用 WAL 模式以提升並發效能
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA synchronous=NORMAL")
        await self._db.execute("PRAGMA cache_size=-64000")  # 64MB 快取
        await self._db.execute("PRAGMA temp_store=MEMORY")
        await self._db.execute("PRAGMA mmap_size=30000000000")
        await self._db.execute("PRAGMA page_size=4096")

        await self._create_tables()
        await self._db.commit()
        logger.info("資料庫初始化完成，WAL 模式已啟用")

    async def _create_tables(self) -> None:
        """建立資料表"""
        # 使用者資料表
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                points INTEGER DEFAULT 0,
                last_signin TEXT,
                streak INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                osc_username TEXT,
                osc_password TEXT,
                osc_balance REAL DEFAULT 0.0
            )
            """
        )

        # 廣告索引持久化表
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS ad_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                current_index INTEGER NOT NULL DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        # 話題圖文輪播索引表
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS topic_state (
                topic_id INTEGER PRIMARY KEY,
                current_index INTEGER NOT NULL DEFAULT 0,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        # 靜音狀態記錄表
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS bot_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        # 黑名單條目表（動態新增）
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS blacklist_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_message_id INTEGER,
                text_content TEXT,
                image_paths TEXT,
                added_by INTEGER,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        # 廣告輪播條目表（動態新增）
        await self._db.execute(
            """
            CREATE TABLE IF NOT EXISTS ad_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_message_id INTEGER,
                text_content TEXT,
                image_paths TEXT,
                buttons TEXT,
                added_by INTEGER,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        # 確保廣告索引初始值存在
        await self._db.execute(
            "INSERT OR IGNORE INTO ad_state (id, current_index) VALUES (1, 0)"
        )

        # 建立索引加速查詢
        await self._db.execute(
            "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)"
        )
        await self._db.execute(
            "CREATE INDEX IF NOT EXISTS idx_blacklist_added_by ON blacklist_entries(added_by)"
        )
        await self._db.execute(
            "CREATE INDEX IF NOT EXISTS idx_ad_entries_added_by ON ad_entries(added_by)"
        )

    @property
    def db(self) -> aiosqlite.Connection:
        """取得資料庫連線"""
        if self._db is None:
            raise RuntimeError("資料庫尚未初始化，請先呼叫 initialize()")
        return self._db

    @asynccontextmanager
    async def transaction(self):
        """非同步上下文管理器，提供自動提交/回滾的交易"""
        try:
            yield self._db
            await self._db.commit()
        except Exception:
            await self._db.rollback()
            raise

    async def execute(self, sql: str, parameters: tuple = ()) -> aiosqlite.Cursor:
        """執行 SQL 語句"""
        return await self._db.execute(sql, parameters)

    async def executemany(self, sql: str, parameters: list[tuple]) -> aiosqlite.Cursor:
        """批次執行 SQL 語句"""
        return await self._db.executemany(sql, parameters)

    async def fetchone(self, sql: str, parameters: tuple = ()) -> Optional[aiosqlite.Row]:
        """查詢單筆資料"""
        async with self._db.execute(sql, parameters) as cursor:
            return await cursor.fetchone()

    async def fetchall(self, sql: str, parameters: tuple = ()) -> list[aiosqlite.Row]:
        """查詢多筆資料"""
        async with self._db.execute(sql, parameters) as cursor:
            return await cursor.fetchall()

    # ==================== 使用者相關操作 ====================

    async def get_user(self, user_id: int) -> Optional[User]:
        """根據使用者 ID 取得使用者資料"""
        row = await self.fetchone(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        )
        return User.from_row(row) if row else None

    async def create_user(self, user_id: int, username: Optional[str] = None) -> User:
        """建立新使用者"""
        await self.execute(
            """
            INSERT INTO users (user_id, username, points, last_signin, streak, osc_balance)
            VALUES (?, ?, 0, NULL, 0, 0.0)
            """,
            (user_id, username),
        )
        await self._db.commit()
        user = await self.get_user(user_id)
        if user is None:
            raise RuntimeError(f"建立使用者失敗: {user_id}")
        return user

    async def get_or_create_user(self, user_id: int, username: Optional[str] = None) -> User:
        """取得或建立使用者"""
        user = await self.get_user(user_id)
        if user is None:
            user = await self.create_user(user_id, username)
        return user

    async def update_user_signin(self, user_id: int, streak: int, points: int) -> None:
        """更新使用者簽到資料"""
        from datetime import datetime
        today = datetime.now().strftime("%Y-%m-%d")
        await self.execute(
            """
            UPDATE users
            SET last_signin = ?, streak = ?, points = ?
            WHERE user_id = ?
            """,
            (today, streak, points, user_id),
        )
        await self._db.commit()

    async def update_user_points(self, user_id: int, points: int) -> None:
        """更新使用者積分"""
        await self.execute(
            "UPDATE users SET points = ? WHERE user_id = ?",
            (points, user_id),
        )
        await self._db.commit()

    async def deduct_points(self, user_id: int, amount: int) -> bool:
        """扣除積分，返回是否成功"""
        user = await self.get_user(user_id)
        if user is None or user.points < amount:
            return False
        await self.update_user_points(user_id, user.points - amount)
        return True

    # ==================== 廣告索引操作 ====================

    async def get_ad_index(self) -> int:
        """取得目前廣告索引"""
        row = await self.fetchone(
            "SELECT current_index FROM ad_state WHERE id = 1"
        )
        return row[0] if row else 0

    async def save_ad_index(self, index: int) -> None:
        """儲存廣告索引"""
        await self.execute(
            """
            INSERT OR REPLACE INTO ad_state (id, current_index, updated_at)
            VALUES (1, ?, CURRENT_TIMESTAMP)
            """,
            (index,),
        )
        await self._db.commit()

    # ==================== 話題狀態操作 ====================

    async def get_topic_index(self, topic_id: int) -> int:
        """取得話題輪播索引"""
        row = await self.fetchone(
            "SELECT current_index FROM topic_state WHERE topic_id = ?",
            (topic_id,),
        )
        return row[0] if row else 0

    async def save_topic_index(self, topic_id: int, index: int) -> None:
        """儲存話題輪播索引"""
        await self.execute(
            """
            INSERT OR REPLACE INTO topic_state (topic_id, current_index, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            """,
            (topic_id, index),
        )
        await self._db.commit()

    async def load_all_topic_indices(self) -> dict[int, int]:
        """載入所有話題索引"""
        rows = await self.fetchall("SELECT topic_id, current_index FROM topic_state")
        return {row[0]: row[1] for row in rows}

    # ==================== 靜音狀態操作 ====================

    async def get_mute_state(self) -> bool:
        """從資料庫取得靜音狀態"""
        row = await self.fetchone(
            "SELECT value FROM bot_state WHERE key = 'muted'"
        )
        if row:
            return row[0].lower() == "true"
        return False

    async def set_mute_state(self, muted: bool) -> None:
        """儲存靜音狀態到資料庫"""
        await self.execute(
            """
            INSERT OR REPLACE INTO bot_state (key, value, updated_at)
            VALUES ('muted', ?, CURRENT_TIMESTAMP)
            """,
            ("true" if muted else "false",),
        )
        await self._db.commit()

    # ==================== 黑名單動態管理 ====================

    async def add_blacklist_entry(
        self,
        source_message_id: int,
        text_content: str,
        image_paths: str,
        added_by: int,
    ) -> int:
        """新增黑名單條目，返回新條目 ID"""
        cursor = await self.execute(
            """
            INSERT INTO blacklist_entries (source_message_id, text_content, image_paths, added_by)
            VALUES (?, ?, ?, ?)
            """,
            (source_message_id, text_content, image_paths, added_by),
        )
        await self._db.commit()
        return cursor.lastrowid or 0

    async def get_blacklist_entries(self, limit: int = 100) -> list[dict]:
        """取得所有黑名單條目"""
        rows = await self.fetchall(
            "SELECT * FROM blacklist_entries ORDER BY added_at DESC LIMIT ?",
            (limit,),
        )
        return [
            {
                "id": row["id"],
                "source_message_id": row["source_message_id"],
                "text_content": row["text_content"],
                "image_paths": row["image_paths"],
                "added_by": row["added_by"],
                "added_at": row["added_at"],
            }
            for row in rows
        ]

    # ==================== 廣告動態管理 ====================

    async def add_ad_entry(
        self,
        source_message_id: int,
        text_content: str,
        image_paths: str,
        buttons: str,
        added_by: int,
    ) -> int:
        """新增廣告輪播條目，返回新條目 ID"""
        cursor = await self.execute(
            """
            INSERT INTO ad_entries (source_message_id, text_content, image_paths, buttons, added_by)
            VALUES (?, ?, ?, ?, ?)
            """,
            (source_message_id, text_content, image_paths, buttons, added_by),
        )
        await self._db.commit()
        return cursor.lastrowid or 0

    async def get_ad_entries(self, limit: int = 100) -> list[dict]:
        """取得所有動態廣告條目"""
        rows = await self.fetchall(
            "SELECT * FROM ad_entries ORDER BY added_at DESC LIMIT ?",
            (limit,),
        )
        return [
            {
                "id": row["id"],
                "source_message_id": row["source_message_id"],
                "text_content": row["text_content"],
                "image_paths": row["image_paths"],
                "buttons": row["buttons"],
                "added_by": row["added_by"],
                "added_at": row["added_at"],
            }
            for row in rows
        ]

    # ==================== 生命週期管理 ====================

    async def close(self) -> None:
        """關閉資料庫連線"""
        if self._db:
            await self._db.close()
            self._db = None
            logger.info("資料庫連線已關閉")


# 全域資料庫管理器實例
db = DatabaseManager()