"""WhatsApp Watcher - monitors WhatsApp Web for unread messages using Playwright.

Detects messages containing keywords like 'urgent', 'invoice', 'payment', 'help'
and creates WHATSAPP_*.md files in Needs_Action for Claude to process.

Note: This uses WhatsApp Web automation. Be aware of WhatsApp's terms of service.

Prerequisites:
    1. Run: playwright install chromium
    2. Scan QR code on first launch (non-headless) to link WhatsApp Web.
       The session is persisted in WHATSAPP_SESSION_PATH so you only scan once.

Usage:
    uv run python -m watchers.whatsapp_watcher           # continuous mode
    uv run python -m watchers.whatsapp_watcher --once     # single check
    uv run python -m watchers.whatsapp_watcher --setup    # first-time QR scan setup
"""

import os
import re
import sys
import time
import logging
import argparse
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

VAULT_PATH = Path(os.getenv("VAULT_PATH", "./AI_Employee_Vault"))
SESSION_PATH = Path(os.getenv("WHATSAPP_SESSION_PATH", "./credentials/whatsapp_session"))
CHECK_INTERVAL = int(os.getenv("WHATSAPP_CHECK_INTERVAL", "30"))
KEYWORDS = os.getenv(
    "WHATSAPP_KEYWORDS", "urgent,asap,invoice,payment,help,pricing,quote,order"
).lower().split(",")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("WhatsAppWatcher")


class WhatsAppWatcher:
    """Watches WhatsApp Web for unread messages containing keywords."""

    def __init__(self, vault_path: Path, session_path: Path):
        self.vault_path = vault_path
        self.needs_action = vault_path / "Needs_Action"
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.session_path = session_path
        self.processed_ids: set[str] = set()

    def _already_processed(self, chat_id: str) -> bool:
        """Check if we already created an action file for this message."""
        if chat_id in self.processed_ids:
            return True
        folders = [self.needs_action, self.vault_path / "Done",
                   self.vault_path / "In_Progress"]
        for folder in folders:
            if folder.exists() and list(folder.glob(f"WHATSAPP_{chat_id}*.md")):
                return True
        return False

    def _make_chat_id(self, sender: str, snippet: str) -> str:
        """Create a deterministic short ID from sender + message snippet."""
        raw = f"{sender}_{snippet[:40]}"
        safe = re.sub(r"[^a-zA-Z0-9]", "_", raw).strip("_")[:60]
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{safe}_{ts}"

    def setup_session(self):
        """Launch browser visibly so the user can scan the WhatsApp QR code."""
        from playwright.sync_api import sync_playwright

        self.session_path.mkdir(parents=True, exist_ok=True)
        logger.info("Opening WhatsApp Web for QR code scan...")
        logger.info("Scan the QR code with your phone, then close the browser.")

        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                str(self.session_path),
                headless=False,
                args=["--disable-blink-features=AutomationControlled"],
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.goto("https://web.whatsapp.com")

            # Wait for the user to scan QR and chats to load
            logger.info("Waiting for WhatsApp to load (scan QR code now)...")
            try:
                page.wait_for_selector(
                    'div[aria-label="Chat list"], div[data-testid="chat-list"]',
                    timeout=120_000,
                )
                logger.info("WhatsApp linked successfully! Session saved.")
                logger.info("You can close the browser window now.")
                # Keep open so user can verify
                page.wait_for_timeout(5_000)
            except Exception:
                logger.warning("Timed out waiting for WhatsApp. Try again.")
            finally:
                context.close()

    def check_for_updates(self) -> list[dict]:
        """Open WhatsApp Web, find unread chats with keyword messages."""
        from playwright.sync_api import sync_playwright

        if not self.session_path.exists():
            logger.error(
                f"No WhatsApp session found at {self.session_path}. "
                f"Run with --setup first to scan the QR code."
            )
            return []

        messages = []

        try:
            with sync_playwright() as p:
                context = p.chromium.launch_persistent_context(
                    str(self.session_path),
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled"],
                )
                page = context.pages[0] if context.pages else context.new_page()
                page.goto("https://web.whatsapp.com")

                # Wait for chat list to load
                page.wait_for_selector(
                    'div[aria-label="Chat list"], div[data-testid="chat-list"]',
                    timeout=30_000,
                )
                page.wait_for_timeout(3_000)  # let messages render

                # Find all unread chat items
                unread_chats = page.query_selector_all(
                    '[aria-label*="unread message"], [data-testid="cell-frame-container"]'
                )

                for chat in unread_chats:
                    try:
                        # Check for unread badge
                        badge = chat.query_selector(
                            '[data-testid="icon-unread-count"], '
                            'span[aria-label*="unread"]'
                        )
                        if not badge:
                            continue

                        # Extract sender name
                        title_el = chat.query_selector(
                            'span[title], span[data-testid="cell-frame-title"]'
                        )
                        sender = title_el.get_attribute("title") if title_el else "Unknown"

                        # Extract last message preview
                        msg_el = chat.query_selector(
                            'span[title].matched-text, '
                            'span[data-testid="last-msg-status"] ~ span, '
                            'div[data-testid="cell-frame-secondary"] span[title]'
                        )
                        snippet = msg_el.inner_text() if msg_el else ""

                        if not snippet:
                            # Fallback: get any text from the chat preview area
                            secondary = chat.query_selector(
                                'div[data-testid="cell-frame-secondary"]'
                            )
                            snippet = secondary.inner_text() if secondary else ""

                        # Check if message contains any keywords
                        snippet_lower = snippet.lower()
                        matched_keywords = [
                            kw.strip() for kw in KEYWORDS if kw.strip() in snippet_lower
                        ]

                        if matched_keywords:
                            chat_id = self._make_chat_id(sender, snippet)
                            if not self._already_processed(chat_id):
                                messages.append({
                                    "sender": sender,
                                    "snippet": snippet,
                                    "keywords": matched_keywords,
                                    "chat_id": chat_id,
                                })
                                logger.info(
                                    f"Keyword match from {sender}: "
                                    f"{matched_keywords}"
                                )
                    except Exception as e:
                        logger.debug(f"Error processing chat element: {e}")
                        continue

                context.close()

        except Exception as e:
            logger.error(f"Error checking WhatsApp: {e}")

        if messages:
            logger.info(f"Found {len(messages)} new keyword message(s).")
        else:
            logger.debug("No new keyword messages found.")

        return messages

    def create_action_file(self, message: dict) -> Path:
        """Create a .md action file in Needs_Action for this message."""
        timestamp = datetime.now()
        chat_id = message["chat_id"]
        sender = message["sender"]
        snippet = message["snippet"]
        keywords = message["keywords"]

        content = f"""---
type: whatsapp
from: "{sender}"
subject: "WhatsApp message with keywords: {', '.join(keywords)}"
received: {timestamp.isoformat()}
priority: high
status: pending
keywords: [{', '.join(keywords)}]
---

# WhatsApp Message from {sender}

## Message Preview
{snippet}

## Detected Keywords
{', '.join(f'**{kw}**' for kw in keywords)}

## Metadata
- **From**: {sender}
- **Detected at**: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}
- **Keywords matched**: {', '.join(keywords)}

## Suggested Actions
- [ ] Read and understand the request
- [ ] Draft a reply if needed (create approval request)
- [ ] Follow up on any action items
- [ ] Mark as done when resolved
"""

        action_filename = f"WHATSAPP_{chat_id}.md"
        action_path = self.needs_action / action_filename
        action_path.write_text(content, encoding="utf-8")

        self.processed_ids.add(chat_id)
        logger.info(f"Created action file: {action_path.name}")
        return action_path

    def run(self):
        """Continuous monitoring loop."""
        logger.info(f"Starting WhatsAppWatcher (interval={CHECK_INTERVAL}s)")
        logger.info(f"Monitoring keywords: {KEYWORDS}")
        while True:
            try:
                messages = self.check_for_updates()
                for msg in messages:
                    self.create_action_file(msg)
            except KeyboardInterrupt:
                logger.info("Watcher stopped by user.")
                break
            except Exception as e:
                logger.error(f"Error in watch cycle: {e}")
            time.sleep(CHECK_INTERVAL)

    def run_once(self):
        """Single check cycle for testing."""
        logger.info("Running single WhatsApp check cycle")
        messages = self.check_for_updates()
        for msg in messages:
            self.create_action_file(msg)
        logger.info(f"Processed {len(messages)} message(s)")
        return messages


def main():
    parser = argparse.ArgumentParser(description="Watch WhatsApp for keyword messages")
    parser.add_argument("--once", action="store_true", help="Run a single check and exit")
    parser.add_argument("--setup", action="store_true", help="First-time QR code scan setup")
    args = parser.parse_args()

    watcher = WhatsAppWatcher(VAULT_PATH, SESSION_PATH)

    if args.setup:
        watcher.setup_session()
        return

    if args.once:
        watcher.run_once()
    else:
        watcher.run()


if __name__ == "__main__":
    main()
