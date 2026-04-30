#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
台水群管機器人 - 生產啟動腳本
"""
import asyncio
import sys
from bot.main import main

if __name__ == "__main__":

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 機器人正常停止")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ 錯誤: {e}")
        sys.exit(1)

