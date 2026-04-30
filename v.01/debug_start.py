#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
调试启动脚本 - 捕获完整异常
"""
import sys
import traceback

sys.path.insert(0, r"C:\Users\Administrator\Documents\Telegram_PY\telegram-bot")

try:
    from run import main
    import asyncio
    asyncio.run(main())
except Exception as e:
    print("\n" + "="*60)
    print("❌ 啟動失敗")
    print("="*60)
    traceback.print_exc()
    print("="*60)
    input("\n按 Enter 鍵結束...")
