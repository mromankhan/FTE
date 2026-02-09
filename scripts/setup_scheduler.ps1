# setup_scheduler.ps1 - Create Windows Task Scheduler tasks for AI Employee
# Run as Administrator: powershell -ExecutionPolicy Bypass -File scripts\setup_scheduler.ps1

$ProjectRoot = "C:\Users\HP ProBook\Desktop\hackathon\FTE"

Write-Host "Setting up AI Employee scheduled tasks..." -ForegroundColor Cyan

# Task 1: Run orchestrator every 5 minutes
$OrchestratorAction = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"$ProjectRoot\scripts\run_orchestrator.bat`"" `
    -WorkingDirectory $ProjectRoot

$OrchestratorTrigger = New-ScheduledTaskTrigger `
    -Once -At (Get-Date) `
    -RepetitionInterval (New-TimeSpan -Minutes 5) `
    -RepetitionDuration (New-TimeSpan -Days 365)

$OrchestratorSettings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

Register-ScheduledTask `
    -TaskName "AI_Employee_Orchestrator" `
    -Action $OrchestratorAction `
    -Trigger $OrchestratorTrigger `
    -Settings $OrchestratorSettings `
    -Description "Runs AI Employee orchestrator every 5 minutes"

Write-Host "[OK] Orchestrator task created (runs every 5 minutes)" -ForegroundColor Green

# Task 2: Run filesystem watcher at logon (continuous)
$FileWatcherAction = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"$ProjectRoot\scripts\run_filesystem_watcher.bat`"" `
    -WorkingDirectory $ProjectRoot

$FileWatcherTrigger = New-ScheduledTaskTrigger -AtLogon

$FileWatcherSettings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Days 365)

Register-ScheduledTask `
    -TaskName "AI_Employee_File_Watcher" `
    -Action $FileWatcherAction `
    -Trigger $FileWatcherTrigger `
    -Settings $FileWatcherSettings `
    -Description "Runs filesystem watcher continuously at logon"

Write-Host "[OK] Filesystem watcher task created (starts at logon)" -ForegroundColor Green

# Task 3: Run Gmail watcher at logon (continuous) - optional
$GmailAction = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"$ProjectRoot\scripts\run_gmail_watcher.bat`"" `
    -WorkingDirectory $ProjectRoot

$GmailTrigger = New-ScheduledTaskTrigger -AtLogon

$GmailSettings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Days 365)

Register-ScheduledTask `
    -TaskName "AI_Employee_Gmail_Watcher" `
    -Action $GmailAction `
    -Trigger $GmailTrigger `
    -Settings $GmailSettings `
    -Description "Runs Gmail watcher continuously at logon"

Write-Host "[OK] Gmail watcher task created (starts at logon)" -ForegroundColor Green

Write-Host ""
Write-Host "All tasks created successfully!" -ForegroundColor Cyan
Write-Host ""
Write-Host "To verify:  Open Task Scheduler and check for 'AI_Employee_*' tasks"
Write-Host "To remove:  Unregister-ScheduledTask -TaskName 'AI_Employee_Orchestrator'"
Write-Host "            Unregister-ScheduledTask -TaskName 'AI_Employee_File_Watcher'"
Write-Host "            Unregister-ScheduledTask -TaskName 'AI_Employee_Gmail_Watcher'"
