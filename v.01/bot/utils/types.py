#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用型別定義 - Python 3.11 typing
"""
from pathlib import Path
from typing import NewType, TypedDict, NotRequired
from typing_extensions import TypeAlias

PositiveInt: TypeAlias = NewType('PositiveInt', int)
PathLike: TypeAlias = str | Path

class TopicConfig(TypedDict):
    id: int
    name: str
    messages: list[dict]
    current_message_index: int

class AdEntry(TypedDict):
    id: str
    text: str
    image: NotRequired[str]
    buttons: NotRequired[list[dict]]

__all__ = ["PositiveInt", "PathLike", "TopicConfig", "AdEntry"]

