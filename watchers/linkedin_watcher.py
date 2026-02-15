"""LinkedIn Watcher & Auto-Poster - monitors LinkedIn and posts business content.

Uses Playwright to automate LinkedIn Web for:
  1. Watching notifications for messages/connection requests
  2. Auto-posting business content for sales generation

Prerequisites:
    1. Run: playwright install chromium
    2. Run with --setup to log in to LinkedIn (session persisted).

Usage:
    uv run python -m watchers.linkedin_watcher                # continuous watch
    uv run python -m watchers.linkedin_watcher --once          # single check
    uv run python -m watchers.linkedin_watcher --setup         # first-time login
    uv run python -m watchers.linkedin_watcher --post "text"   # post content
    uv run python -m watchers.linkedin_watcher --post-file path/to/post.md
"""

import os
import re
import time
import logging
import argparse
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

VAULT_PATH = Path(os.getenv("VAULT_PATH", "./AI_Employee_Vault"))
SESSION_PATH = Path(os.getenv("LINKEDIN_SESSION_PATH", "./credentials/linkedin_session"))
CHECK_INTERVAL = int(os.getenv("LINKEDIN_CHECK_INTERVAL", "300"))
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("LinkedInWatcher")


class LinkedInWatcher:
    """Watches LinkedIn for notifications and can post business content."""

    def __init__(self, vault_path: Path, session_path: Path):
        self.vault_path = vault_path
        self.needs_action = vault_path / "Needs_Action"
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.session_path = session_path
        self.processed_ids: set[str] = set()

    def _already_processed(self, notif_id: str) -> bool:
        if notif_id in self.processed_ids:
            return True
        folders = [self.needs_action, self.vault_path / "Done",
                   self.vault_path / "In_Progress"]
        for folder in folders:
            if folder.exists() and list(folder.glob(f"LINKEDIN_{notif_id}*.md")):
                return True
        return False

    def _make_notif_id(self, text: str) -> str:
        safe = re.sub(r"[^a-zA-Z0-9]", "_", text[:50]).strip("_")
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{safe}_{ts}"

    def setup_session(self):
        """Launch browser for LinkedIn login. Session is persisted."""
        from playwright.sync_api import sync_playwright

        self.session_path.mkdir(parents=True, exist_ok=True)
        logger.info("Opening LinkedIn for login...")
        logger.info("Log in to your account, then close the browser.")

        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                str(self.session_path),
                headless=False,
                args=["--disable-blink-features=AutomationControlled"],
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.goto("https://www.linkedin.com/login")

            # Wait for user to log in and reach the feed
            logger.info("Please log in to LinkedIn...")
            try:
                page.wait_for_url("**/feed/**", timeout=120_000)
                logger.info("LinkedIn login successful! Session saved.")
                page.wait_for_timeout(3_000)
            except Exception:
                logger.warning("Timed out waiting for login. Try again.")
            finally:
                context.close()

    def check_for_updates(self) -> list[dict]:
        """Check LinkedIn notifications for actionable items."""
        from playwright.sync_api import sync_playwright

        if not self.session_path.exists():
            logger.error(
                f"No LinkedIn session found at {self.session_path}. "
                f"Run with --setup first."
            )
            return []

        notifications = []

        try:
            with sync_playwright() as p:
                context = p.chromium.launch_persistent_context(
                    str(self.session_path),
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled"],
                )
                page = context.pages[0] if context.pages else context.new_page()
                page.goto("https://www.linkedin.com/notifications/")
                page.wait_for_timeout(5_000)

                # Find notification cards
                notif_cards = page.query_selector_all(
                    'div.nt-card, '
                    'article[data-test-notification-card], '
                    'div[data-finite-scroll-hotkey-item]'
                )

                for card in notif_cards[:10]:  # Check latest 10
                    try:
                        text = card.inner_text().strip()
                        if not text:
                            continue

                        # Check for unread indicator
                        is_unread = card.query_selector(
                            '.nt-card--unread, '
                            '[class*="unread"], '
                            'div[class*="artdeco-entity-lockup--unread"]'
                        )

                        if not is_unread:
                            continue

                        notif_id = self._make_notif_id(text)
                        if not self._already_processed(notif_id):
                            # Categorize notification
                            text_lower = text.lower()
                            notif_type = "general"
                            if any(w in text_lower for w in ["messaged", "message", "sent you"]):
                                notif_type = "message"
                            elif any(w in text_lower for w in ["connection", "connect", "invitation"]):
                                notif_type = "connection"
                            elif any(w in text_lower for w in ["commented", "liked", "reacted"]):
                                notif_type = "engagement"
                            elif any(w in text_lower for w in ["mentioned", "tagged"]):
                                notif_type = "mention"

                            notifications.append({
                                "text": text[:500],
                                "type": notif_type,
                                "notif_id": notif_id,
                            })
                    except Exception as e:
                        logger.debug(f"Error processing notification: {e}")
                        continue

                context.close()

        except Exception as e:
            logger.error(f"Error checking LinkedIn: {e}")

        if notifications:
            logger.info(f"Found {len(notifications)} new notification(s).")
        else:
            logger.debug("No new notifications.")

        return notifications

    def create_action_file(self, notification: dict) -> Path:
        """Create action file for a LinkedIn notification."""
        timestamp = datetime.now()
        notif_id = notification["notif_id"]
        notif_type = notification["type"]
        text = notification["text"]

        content = f"""---
type: linkedin
from: "LinkedIn"
subject: "LinkedIn {notif_type} notification"
received: {timestamp.isoformat()}
priority: {"high" if notif_type in ("message", "mention") else "medium"}
status: pending
notification_type: {notif_type}
---

# LinkedIn Notification: {notif_type.title()}

## Notification Content
{text}

## Type
**{notif_type.title()}**

## Detected at
{timestamp.strftime('%Y-%m-%d %H:%M:%S')}

## Suggested Actions
- [ ] Review notification content
- [ ] Respond if needed (create approval request)
- [ ] Mark as done when resolved
"""

        action_filename = f"LINKEDIN_{notif_id}.md"
        action_path = self.needs_action / action_filename
        action_path.write_text(content, encoding="utf-8")

        self.processed_ids.add(notif_id)
        logger.info(f"Created action file: {action_path.name}")
        return action_path

    def post_content(self, text: str) -> bool:
        """Post content to LinkedIn. Requires HITL approval in production."""
        from playwright.sync_api import sync_playwright

        if DRY_RUN:
            logger.info(f"[DRY RUN] Would post to LinkedIn:\n{text[:200]}...")
            # Create approval request file
            self._create_post_approval(text)
            return True

        if not self.session_path.exists():
            logger.error("No LinkedIn session. Run with --setup first.")
            return False

        try:
            with sync_playwright() as p:
                context = p.chromium.launch_persistent_context(
                    str(self.session_path),
                    headless=True,
                    args=["--disable-blink-features=AutomationControlled"],
                )
                page = context.pages[0] if context.pages else context.new_page()
                page.goto("https://www.linkedin.com/feed/")
                page.wait_for_timeout(3_000)

                # Click "Start a post" button
                start_post = page.query_selector(
                    'button[class*="share-box-feed-entry__trigger"], '
                    'button[aria-label*="Start a post"], '
                    'div[class*="share-box-feed-entry"]'
                )
                if start_post:
                    start_post.click()
                    page.wait_for_timeout(2_000)

                    # Type in the post editor
                    editor = page.query_selector(
                        'div[data-placeholder="What do you want to talk about?"], '
                        'div[role="textbox"][contenteditable="true"], '
                        'div.ql-editor'
                    )
                    if editor:
                        editor.fill(text)
                        page.wait_for_timeout(1_000)

                        # Click Post button
                        post_btn = page.query_selector(
                            'button[class*="share-actions__primary-action"], '
                            'button:has-text("Post")'
                        )
                        if post_btn:
                            post_btn.click()
                            page.wait_for_timeout(3_000)
                            logger.info("Successfully posted to LinkedIn!")
                            self._log_post(text, success=True)
                            context.close()
                            return True

                logger.error("Could not find post elements on LinkedIn.")
                context.close()
                return False

        except Exception as e:
            logger.error(f"Error posting to LinkedIn: {e}")
            self._log_post(text, success=False, error=str(e))
            return False

    def _create_post_approval(self, text: str):
        """Create an approval request for a LinkedIn post."""
        timestamp = datetime.now()
        pending = self.vault_path / "Pending_Approval"
        pending.mkdir(parents=True, exist_ok=True)

        filename = f"APPROVAL_LINKEDIN_POST_{timestamp.strftime('%Y%m%d_%H%M%S')}.md"
        content = f"""---
type: approval_request
action: linkedin_post
created: {timestamp.isoformat()}
expires: {timestamp.strftime('%Y-%m-%dT23:59:59')}
status: pending
---

## LinkedIn Post - Approval Required

### Post Content
{text}

### To Approve
Move this file to the /Approved/ folder.

### To Reject
Move this file to the /Rejected/ folder.
"""
        (pending / filename).write_text(content, encoding="utf-8")
        logger.info(f"Created approval request: {filename}")

    def _log_post(self, text: str, success: bool, error: str = ""):
        """Log the LinkedIn post action."""
        import json
        logs_dir = self.vault_path / "Logs"
        logs_dir.mkdir(parents=True, exist_ok=True)

        log_file = logs_dir / f"{datetime.now().strftime('%Y-%m-%d')}.json"
        entries = []
        if log_file.exists():
            try:
                entries = json.loads(log_file.read_text(encoding="utf-8"))
            except Exception:
                entries = []

        entries.append({
            "timestamp": datetime.now().isoformat(),
            "action_type": "linkedin_post",
            "actor": "linkedin_watcher",
            "result": "success" if success else "failed",
            "error": error,
            "content_preview": text[:200],
        })
        log_file.write_text(json.dumps(entries, indent=2), encoding="utf-8")

    def post_from_file(self, filepath: Path) -> bool:
        """Read post content from a markdown file and post it."""
        if not filepath.exists():
            logger.error(f"Post file not found: {filepath}")
            return False

        content = filepath.read_text(encoding="utf-8")

        # Strip YAML frontmatter if present
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                content = parts[2].strip()

        return self.post_content(content)

    def run(self):
        """Continuous monitoring loop."""
        logger.info(f"Starting LinkedInWatcher (interval={CHECK_INTERVAL}s)")
        while True:
            try:
                notifications = self.check_for_updates()
                for notif in notifications:
                    self.create_action_file(notif)
            except KeyboardInterrupt:
                logger.info("Watcher stopped by user.")
                break
            except Exception as e:
                logger.error(f"Error in watch cycle: {e}")
            time.sleep(CHECK_INTERVAL)

    def run_once(self):
        """Single check cycle."""
        logger.info("Running single LinkedIn check cycle")
        notifications = self.check_for_updates()
        for notif in notifications:
            self.create_action_file(notif)
        logger.info(f"Processed {len(notifications)} notification(s)")
        return notifications


def main():
    parser = argparse.ArgumentParser(description="LinkedIn Watcher & Auto-Poster")
    parser.add_argument("--once", action="store_true", help="Run a single check and exit")
    parser.add_argument("--setup", action="store_true", help="First-time login setup")
    parser.add_argument("--post", type=str, help="Post text content to LinkedIn")
    parser.add_argument("--post-file", type=str, help="Post content from a markdown file")
    args = parser.parse_args()

    watcher = LinkedInWatcher(VAULT_PATH, SESSION_PATH)

    if args.setup:
        watcher.setup_session()
    elif args.post:
        watcher.post_content(args.post)
    elif args.post_file:
        watcher.post_from_file(Path(args.post_file))
    elif args.once:
        watcher.run_once()
    else:
        watcher.run()


if __name__ == "__main__":
    main()
