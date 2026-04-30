# -*- coding: utf-8 -*-
"""
黑名單條目模型
"""
from dataclasses import dataclass
from typing import Optional

@dataclass
class BlacklistEntry:
    id: int
    user_id: int
    username: Optional[str] = None
    reason: Optional[str] = None
    created_at: Optional[str] = None
