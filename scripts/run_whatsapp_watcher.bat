@echo off
cd /d "%~dp0\.."
uv run python -m watchers.whatsapp_watcher %*
