# -*- coding: utf-8 -*-
"""
台水群管機器人 - 主要模組
UTF-8 編碼修正 + nest_asyncio patch
"""
import sys
import io

# 強制 UTF-8 編碼，避免亂碼問題
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", line_buffering=True)

# nest_asyncio patch - 解決 Jupyter / 嵌套事件循環問題
try:
    import nest_asyncio
    nest_asyncio.apply()
except ImportError:
    pass

# sniffio patch - 確保能正確檢測異步庫
try:
    import sniffio
    _original_current_async_library = sniffio.current_async_library

    def _patched_current_async_library():
        try:
            return _original_current_async_library()
        except sniffio.AsyncLibraryNotFoundError:
            return "asyncio"

    sniffio.current_async_library = _patched_current_async_library
except ImportError:
    pass

__version__ = "3.0.0"
__author__ = "台水群管團隊"