# -*- coding: utf-8 -*-
"""
廣告條目模型
"""
from dataclasses import dataclass
from typing import Optional

@dataclass
class AdEntry:
    id: int
    title: str
    description: str
    image_url: Optional[str] = None
    target_url: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_active: bool = True
