@echo off
REM PM2 Setup for AI Employee (alternative to Task Scheduler)
REM Prerequisite: npm install -g pm2

cd /d "C:\Users\HP ProBook\Desktop\hackathon\FTE"

echo Starting AI Employee processes with PM2...

REM Start orchestrator (runs continuously)
pm2 start orchestrator.py --interpreter "uv run python" --name ai-orchestrator

REM Start filesystem watcher
pm2 start "watchers\filesystem_watcher.py" --interpreter "uv run python" --name ai-file-watcher

REM Start Gmail watcher (only if credentials exist)
if exist "credentials\token.json" (
    pm2 start "watchers\gmail_watcher.py" --interpreter "uv run python" --name ai-gmail-watcher
    echo Gmail watcher started.
) else (
    echo Skipping Gmail watcher - no token.json found. Run: uv run python -m watchers.gmail_watcher --setup
)

REM Save PM2 process list
pm2 save

REM Show status
pm2 status

echo.
echo PM2 processes started. Commands:
echo   pm2 status     - view process status
echo   pm2 logs       - view live output
echo   pm2 stop all   - stop everything
echo   pm2 restart all - restart everything
