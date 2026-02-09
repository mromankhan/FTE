@echo off
REM Gmail Watcher Launcher (runs continuously)
REM Run this via Task Scheduler at logon or manually

cd /d "C:\Users\HP ProBook\Desktop\hackathon\FTE"
uv run python -m watchers.gmail_watcher
