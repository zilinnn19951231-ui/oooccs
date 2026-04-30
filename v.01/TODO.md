# 台水群管機器人重構 TODO 列表
基於批准的重構計畫，按邏輯順序逐步執行。完成每步後更新此檔案。

## ✅ 已完成 (0/19)

## 🔄 進行中 (0/19)

## ✅ 已完成 (1/19)
1. ✅ **建立 pyproject.toml**：定義依賴、工具 (ruff, mypy, pytest)。

## ⏳ 待執行
1. [ ] **重構 config/settings.py**：使用 pydantic.BaseSettings + type hints。
2. [ ] **新增 utils/decorators.py**：@admin_only, @feature_enabled 等裝飾器。
3. [ ] **定義 models/**：dataclasses for User, Ad, BlacklistEntry 等。
4. [ ] **優化 utils/keyboards.py**：型別提示 + 通用工廠函數。
5. [ ] **重構 handlers/commands.py**：全 async + type hints + 使用 decorators。
6. [ ] **重構 handlers/callbacks.py**：提取重複邏輯到 utils，型別化。
7. [ ] **重構 bot/main.py → core/app.py**：異步初始化，依賴注入。
8. [ ] **新增 core/scheduler.py**：動態排程，依賴 features。
9. [ ] **新增 core/middleware.py**：全域 log/error/rate-limit。
10. [ ] **優化 services/**：全 async，dataclass 輸入/輸出。
11. [ ] **重構 utils/**：合併重複 (config_loader, helpers)，新增 async_cache。
12. [ ] **簡化 run.py**：單一入口，呼叫 app.main()。
13. [ ] **重構 web/app.py**：FastAPI 異步，共享 services。
14. [ ] **新增 tests/**：單元測試 (pytest + pytest-asyncio)。
15. [ ] **更新 Docker**：支援 pyproject.toml，uv/pip-tools。
16. [ ] **執行 linter**：ruff fix + mypy。
17. [ ] **完整測試**：手動運行，驗證所有功能。
18. [ ] **attempt_completion**：提交最終結果。
2. [ ] **重構 config/settings.py**：使用 pydantic.BaseSettings + type hints。
3. [ ] **新增 utils/decorators.py**：@admin_only, @feature_enabled 等裝飾器。
4. [ ] **定義 models/**：dataclasses for User, Ad, BlacklistEntry 等。
5. [ ] **優化 utils/keyboards.py**：型別提示 + 通用工廠函數。
6. [ ] **重構 handlers/commands.py**：全 async + type hints + 使用 decorators。
7. [ ] **重構 handlers/callbacks.py**：提取重複邏輯到 utils，型別化。
8. [ ] **重構 bot/main.py → core/app.py**：異步初始化，依賴注入。
9. [ ] **新增 core/scheduler.py**：動態排程，依賴 features。
10. [ ] **新增 core/middleware.py**：全域 log/error/rate-limit。
11. [ ] **優化 services/**：全 async，dataclass 輸入/輸出。
12. [ ] **重構 utils/**：合併重複 (config_loader, helpers)，新增 async_cache。
13. [ ] **簡化 run.py**：單一入口，呼叫 app.main()。
14. [ ] **重構 web/app.py**：FastAPI 異步，共享 services。
15. [ ] **新增 tests/**：單元測試 (pytest + pytest-asyncio)。
16. [ ] **更新 Docker**：支援 pyproject.toml，uv/pip-tools。
17. [ ] **執行 linter**：ruff fix + mypy。
18. [ ] **完整測試**：手動運行，驗證所有功能。
19. [ ] **attempt_completion**：提交最終結果。

**進度追蹤**：每完成一步，使用 edit_file 更新此檔案，將項目移至「已完成」。預計 2-3 小時完成。

