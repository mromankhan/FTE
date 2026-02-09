@echo off
REM AI Employee Orchestrator Launcher
REM Run this via Windows Task Scheduler or manually

cd /d "C:\Users\HP ProBook\Desktop\hackathon\FTE"
uv run python orchestrator.py --once

echo Orchestrator cycle complete at %date% %time%
