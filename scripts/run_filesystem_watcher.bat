@echo off
REM Filesystem Watcher Launcher (runs continuously)
REM Watches the Inbox folder for new file drops

cd /d "C:\Users\HP ProBook\Desktop\hackathon\FTE"
uv run python -m watchers.filesystem_watcher
