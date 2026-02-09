# Scheduling the AI Employee

Three options for keeping the AI Employee running.

## Option A: Windows Task Scheduler (Recommended)

Run the setup script as Administrator:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_scheduler.ps1
```

This creates three scheduled tasks:
| Task | Schedule | Description |
|------|----------|-------------|
| `AI_Employee_Orchestrator` | Every 5 minutes | Checks Needs_Action, triggers Claude |
| `AI_Employee_File_Watcher` | At logon (continuous) | Watches Inbox for file drops |
| `AI_Employee_Gmail_Watcher` | At logon (continuous) | Watches Gmail for new emails |

To remove tasks:
```powershell
Unregister-ScheduledTask -TaskName "AI_Employee_Orchestrator"
Unregister-ScheduledTask -TaskName "AI_Employee_File_Watcher"
Unregister-ScheduledTask -TaskName "AI_Employee_Gmail_Watcher"
```

## Option B: PM2

Install PM2 globally:
```bash
npm install -g pm2
```

Run the setup:
```bash
scripts\pm2_setup.bat
```

Useful commands:
- `pm2 status` — view all processes
- `pm2 logs` — view live output
- `pm2 stop all` — stop everything
- `pm2 restart all` — restart everything

## Option C: Manual

Run each component in its own terminal:

```bash
# Terminal 1: Orchestrator
uv run python orchestrator.py

# Terminal 2: Filesystem watcher
uv run python -m watchers.filesystem_watcher

# Terminal 3: Gmail watcher (after setup)
uv run python -m watchers.gmail_watcher
```
