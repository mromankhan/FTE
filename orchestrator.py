"""Orchestrator - Master process that coordinates the AI Employee.

Watches the vault folders and triggers Claude Code to process tasks.

Usage:
    python orchestrator.py              # run continuously
    python orchestrator.py --once       # process once and exit
"""

import os
import sys
import json
import time
import shutil
import logging
import argparse
import subprocess
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

VAULT_PATH = Path(os.getenv("VAULT_PATH", "./AI_Employee_Vault"))
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "30"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("Orchestrator")


def log_action(action_type: str, details: dict):
    """Write an audit log entry to the vault's Logs folder."""
    logs_dir = VAULT_PATH / "Logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    log_file = logs_dir / f"{datetime.now().strftime('%Y-%m-%d')}.json"

    entry = {
        "timestamp": datetime.now().isoformat(),
        "action_type": action_type,
        "actor": "orchestrator",
        "dry_run": DRY_RUN,
        **details,
    }

    # Append to daily log file
    entries = []
    if log_file.exists():
        try:
            entries = json.loads(log_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, FileNotFoundError):
            entries = []

    entries.append(entry)
    log_file.write_text(json.dumps(entries, indent=2), encoding="utf-8")


def get_pending_tasks() -> list[Path]:
    """Get all .md files in Needs_Action that haven't been processed."""
    needs_action = VAULT_PATH / "Needs_Action"
    if not needs_action.exists():
        return []
    return sorted(needs_action.glob("*.md"))


def get_approved_actions() -> list[Path]:
    """Get all approved action files."""
    approved = VAULT_PATH / "Approved"
    if not approved.exists():
        return []
    return sorted(approved.glob("*.md"))


def trigger_claude(task_file: Path):
    """Trigger Claude Code to process a task file.

    Claude reads the task, the Company Handbook, and creates a plan.
    """
    logger.info(f"Processing task: {task_file.name}")

    # Move to In_Progress
    in_progress = VAULT_PATH / "In_Progress"
    in_progress.mkdir(parents=True, exist_ok=True)
    dest = in_progress / task_file.name

    shutil.move(str(task_file), str(dest))
    logger.info(f"Moved to In_Progress: {dest.name}")

    # Build the prompt for Claude
    handbook = VAULT_PATH / "Company_Handbook.md"
    handbook_text = ""
    if handbook.exists():
        handbook_text = handbook.read_text(encoding="utf-8")

    task_content = dest.read_text(encoding="utf-8")

    prompt = f"""You are an AI Employee. Read the following task and company handbook, then:
1. Analyze what needs to be done
2. Create a plan file in the Plans folder
3. If any external action is needed, create an approval request in Pending_Approval
4. Update Dashboard.md with the current status

## Company Handbook
{handbook_text}

## Task to Process
File: {dest.name}
{task_content}

Work within the vault at: {VAULT_PATH.resolve()}
"""

    if DRY_RUN:
        logger.info(f"[DRY RUN] Would send to Claude Code:")
        logger.info(f"  Task: {dest.name}")
        logger.info(f"  Content preview: {task_content[:200]}...")

        # In dry run, create a sample plan file to show the flow works
        plans_dir = VAULT_PATH / "Plans"
        plans_dir.mkdir(parents=True, exist_ok=True)
        plan_name = f"PLAN_{dest.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        plan_content = f"""---
created: {datetime.now().isoformat()}
status: dry_run
source: {dest.name}
---

# Plan: {dest.stem}

## DRY RUN - This plan was auto-generated in development mode

### Steps
- [ ] Review task contents
- [ ] Determine required actions
- [ ] Execute or request approval

### Original Task
{task_content}
"""
        (plans_dir / plan_name).write_text(plan_content, encoding="utf-8")
        logger.info(f"[DRY RUN] Created plan: {plan_name}")

        # Move to Done in dry run
        done = VAULT_PATH / "Done"
        done.mkdir(parents=True, exist_ok=True)
        shutil.move(str(dest), str(done / dest.name))
        logger.info(f"[DRY RUN] Moved to Done: {dest.name}")

    else:
        # PRODUCTION: Actually call Claude Code
        try:
            result = subprocess.run(
                ["claude", "--print", "--dangerously-skip-permissions", "-p", prompt],
                capture_output=True,
                text=True,
                timeout=120,
                cwd=str(VAULT_PATH.resolve()),
            )

            if result.returncode == 0:
                logger.info(f"Claude processed task successfully: {dest.name}")
                logger.info(f"Claude output: {result.stdout[:500]}")

                # Move to Done
                done = VAULT_PATH / "Done"
                done.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dest), str(done / dest.name))
            else:
                logger.error(f"Claude error: {result.stderr}")
        except subprocess.TimeoutExpired:
            logger.error(f"Claude timed out processing: {dest.name}")
        except FileNotFoundError:
            logger.error(
                "Claude Code CLI not found. Make sure 'claude' is in your PATH."
            )

    log_action(
        "task_processed",
        {"task": dest.name, "result": "dry_run" if DRY_RUN else "processed"},
    )


def process_approved(approved_file: Path):
    """Execute an approved action."""
    logger.info(f"Executing approved action: {approved_file.name}")

    content = approved_file.read_text(encoding="utf-8")

    if DRY_RUN:
        logger.info(f"[DRY RUN] Would execute approved action: {approved_file.name}")
        logger.info(f"  Content preview: {content[:200]}...")
    else:
        # In production, this would trigger the appropriate MCP server
        # For now, log the action
        logger.info(f"Executing action from: {approved_file.name}")

    # Move to Done
    done = VAULT_PATH / "Done"
    done.mkdir(parents=True, exist_ok=True)
    shutil.move(str(approved_file), str(done / approved_file.name))

    log_action(
        "action_executed",
        {"file": approved_file.name, "result": "dry_run" if DRY_RUN else "executed"},
    )


def update_dashboard(tasks_processed: int, actions_executed: int):
    """Update the Dashboard.md with current status."""
    dashboard = VAULT_PATH / "Dashboard.md"
    now = datetime.now()

    pending_count = len(get_pending_tasks())
    approval_count = len(list((VAULT_PATH / "Pending_Approval").glob("*.md"))) if (VAULT_PATH / "Pending_Approval").exists() else 0
    done_today = len([
        f for f in (VAULT_PATH / "Done").glob("*.md")
        if f.stat().st_mtime > datetime(now.year, now.month, now.day).timestamp()
    ]) if (VAULT_PATH / "Done").exists() else 0

    content = f"""---
last_updated: {now.isoformat()}
---

# AI Employee Dashboard

## Status
- **System**: {"DRY RUN MODE" if DRY_RUN else "Active"}
- **Last check**: {now.strftime('%Y-%m-%d %H:%M:%S')}
- **Pending Tasks**: {pending_count}

## Recent Activity
- [{now.strftime('%Y-%m-%d %H:%M')}] Processed {tasks_processed} tasks, executed {actions_executed} actions

## Pending Approvals
{"_None._" if approval_count == 0 else f"{approval_count} action(s) awaiting approval in /Pending_Approval/"}

## Quick Stats
| Metric | Value |
|--------|-------|
| Tasks completed today | {done_today} |
| Tasks pending | {pending_count} |
| Approvals waiting | {approval_count} |
"""
    dashboard.write_text(content, encoding="utf-8")


def run_cycle():
    """Run one orchestration cycle: process tasks and approved actions."""
    tasks = get_pending_tasks()
    approved = get_approved_actions()

    tasks_processed = 0
    actions_executed = 0

    if tasks:
        logger.info(f"Found {len(tasks)} pending task(s)")
        for task in tasks:
            trigger_claude(task)
            tasks_processed += 1
    else:
        logger.debug("No pending tasks.")

    if approved:
        logger.info(f"Found {len(approved)} approved action(s)")
        for action in approved:
            process_approved(action)
            actions_executed += 1
    else:
        logger.debug("No approved actions.")

    if tasks_processed > 0 or actions_executed > 0:
        update_dashboard(tasks_processed, actions_executed)

    return tasks_processed, actions_executed


def main():
    parser = argparse.ArgumentParser(description="AI Employee Orchestrator")
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit")
    args = parser.parse_args()

    logger.info("=" * 50)
    logger.info("AI Employee Orchestrator starting")
    logger.info(f"  Vault: {VAULT_PATH.resolve()}")
    logger.info(f"  Dry Run: {DRY_RUN}")
    logger.info(f"  Check Interval: {CHECK_INTERVAL}s")
    logger.info("=" * 50)

    if args.once:
        tasks, actions = run_cycle()
        logger.info(f"Cycle complete: {tasks} tasks processed, {actions} actions executed")
    else:
        logger.info("Running continuously. Press Ctrl+C to stop.")
        try:
            while True:
                run_cycle()
                time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            logger.info("Orchestrator stopped by user.")


if __name__ == "__main__":
    main()
