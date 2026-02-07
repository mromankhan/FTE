"""Filesystem Watcher - monitors a drop folder for new files.

When files are dropped into the /Inbox folder, this watcher creates
action files in /Needs_Action for Claude to process.

Usage:
    python -m watchers.filesystem_watcher          # continuous mode
    python -m watchers.filesystem_watcher --once    # single check
"""

import sys
import time
import logging
import argparse
from pathlib import Path
from datetime import datetime

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from dotenv import load_dotenv
import os

load_dotenv()

VAULT_PATH = Path(os.getenv("VAULT_PATH", "./AI_Employee_Vault"))


class DropFolderHandler(FileSystemEventHandler):
    """Handles new files dropped into the Inbox folder."""

    def __init__(self, vault_path: Path):
        self.vault_path = vault_path
        self.needs_action = vault_path / "Needs_Action"
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger("FileSystemWatcher")

    def on_created(self, event):
        if event.is_directory:
            return

        source = Path(event.src_path)
        # Skip hidden files and .md metadata files we create
        if source.name.startswith("."):
            return

        self.logger.info(f"New file detected: {source.name}")
        self._create_action_file(source)

    def _create_action_file(self, source: Path):
        timestamp = datetime.now()
        safe_name = source.stem.replace(" ", "_")
        action_filename = f"FILE_{safe_name}_{timestamp.strftime('%Y%m%d_%H%M%S')}.md"

        try:
            file_size = source.stat().st_size
        except OSError:
            file_size = 0

        content = f"""---
type: file_drop
original_name: "{source.name}"
original_path: "{source}"
size: {file_size}
received: {timestamp.isoformat()}
priority: medium
status: pending
---

# New File Dropped: {source.name}

## File Details
- **Name**: {source.name}
- **Size**: {file_size} bytes
- **Location**: {source}
- **Detected at**: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}

## Suggested Actions
- [ ] Review file contents
- [ ] Categorize and file appropriately
- [ ] Process if actionable (invoice, document, etc.)
- [ ] Move to /Done when complete
"""
        action_path = self.needs_action / action_filename
        action_path.write_text(content, encoding="utf-8")
        self.logger.info(f"Action file created: {action_path}")


def run_watcher(vault_path: Path):
    """Start the filesystem watcher on the Inbox folder."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    logger = logging.getLogger("FileSystemWatcher")

    inbox = vault_path / "Inbox"
    inbox.mkdir(parents=True, exist_ok=True)

    handler = DropFolderHandler(vault_path)
    observer = Observer()
    observer.schedule(handler, str(inbox), recursive=False)
    observer.start()

    logger.info(f"Watching for new files in: {inbox}")
    logger.info("Drop files into the Inbox folder to trigger processing.")
    logger.info("Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        logger.info("Watcher stopped.")
    observer.join()


def run_once(vault_path: Path):
    """Check Inbox once for unprocessed files."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    logger = logging.getLogger("FileSystemWatcher")

    inbox = vault_path / "Inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    needs_action = vault_path / "Needs_Action"

    handler = DropFolderHandler(vault_path)

    # Check for any existing files in Inbox that haven't been processed
    existing_files = [f for f in inbox.iterdir() if f.is_file() and not f.name.startswith(".")]

    if not existing_files:
        logger.info("No files found in Inbox.")
        return

    for filepath in existing_files:
        # Check if action file already exists for this file
        safe_name = filepath.stem.replace(" ", "_")
        already_processed = any(
            f.name.startswith(f"FILE_{safe_name}") for f in needs_action.iterdir() if f.is_file()
        )
        if not already_processed:
            handler._create_action_file(filepath)
        else:
            logger.info(f"Already processed: {filepath.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Watch Inbox folder for new files")
    parser.add_argument("--once", action="store_true", help="Run a single check and exit")
    args = parser.parse_args()

    if args.once:
        run_once(VAULT_PATH)
    else:
        run_watcher(VAULT_PATH)
