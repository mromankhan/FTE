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
CLAUDE_TIMEOUT = int(os.getenv("CLAUDE_TIMEOUT", "300"))
PROJECT_ROOT = Path(__file__).parent.resolve()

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


def _log_claude_output(task_name: str, stdout: str, stderr: str, returncode: int):
    """Write Claude's full output to the Logs folder for audit trail."""
    logs_dir = VAULT_PATH / "Logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    log_file = logs_dir / f"claude_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{task_name}.txt"
    content = (
        f"Task: {task_name}\n"
        f"Timestamp: {datetime.now().isoformat()}\n"
        f"Return Code: {returncode}\n"
        f"{'=' * 60}\nSTDOUT:\n{stdout}\n"
        f"{'=' * 60}\nSTDERR:\n{stderr}\n"
    )
    log_file.write_text(content, encoding="utf-8")


def trigger_claude(task_file: Path):
    """Trigger Claude Code to process a task file using Agent Skills."""
    logger.info(f"Processing task: {task_file.name}")

    # Move to In_Progress
    in_progress = VAULT_PATH / "In_Progress"
    in_progress.mkdir(parents=True, exist_ok=True)
    dest = in_progress / task_file.name

    shutil.move(str(task_file), str(dest))
    logger.info(f"Moved to In_Progress: {dest.name}")

    task_content = dest.read_text(encoding="utf-8")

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
        # PRODUCTION: Call Claude Code with Agent Skills
        # Prompt references the task-processing skill; Claude discovers skills
        # from .claude/skills/ in the project root (cwd)
        vault_abs = VAULT_PATH.resolve()
        prompt = (
            f"You are an AI Employee. Use your task-processing skill to process this task.\n\n"
            f"Task file: {dest.resolve()}\n"
            f"Vault path: {vault_abs}\n\n"
            f"Read the Company_Handbook.md in the vault for rules of engagement.\n\n"
            f"## Task Content\n{task_content}\n\n"
            f"After completing all steps, output TASK_COMPLETE on its own line."
        )

        cmd = [
            "claude",
            "--print",
            "--dangerously-skip-permissions",
            "-p", prompt,
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=CLAUDE_TIMEOUT,
                cwd=str(PROJECT_ROOT),  # Project root so .claude/skills/ is discovered
            )

            _log_claude_output(dest.name, result.stdout, result.stderr, result.returncode)

            if result.returncode == 0:
                logger.info(f"Claude processed task: {dest.name}")

                if "TASK_COMPLETE" in result.stdout:
                    done = VAULT_PATH / "Done"
                    done.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(dest), str(done / dest.name))
                    logger.info(f"Task completed and moved to Done: {dest.name}")
                else:
                    logger.warning(
                        f"Claude did not signal TASK_COMPLETE for: {dest.name}. "
                        f"Task remains in In_Progress for review."
                    )
            else:
                logger.error(f"Claude exited with code {result.returncode}: {result.stderr[:500]}")
        except subprocess.TimeoutExpired:
            logger.error(f"Claude timed out after {CLAUDE_TIMEOUT}s processing: {dest.name}")
        except FileNotFoundError:
            logger.error("Claude Code CLI not found. Ensure 'claude' is in PATH.")
        except Exception as e:
            logger.error(f"Unexpected error calling Claude: {e}")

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
