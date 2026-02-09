"""Gmail Watcher - monitors Gmail for unread important emails.

Creates EMAIL_*.md files in Needs_Action for Claude to process.

Usage:
    uv run python -m watchers.gmail_watcher          # continuous mode
    uv run python -m watchers.gmail_watcher --once    # single check
    uv run python -m watchers.gmail_watcher --setup   # first-time OAuth setup
"""

import os
import sys
import json
import time
import base64
import logging
import argparse
from pathlib import Path
from datetime import datetime
from email.utils import parseaddr

from dotenv import load_dotenv

load_dotenv()

VAULT_PATH = Path(os.getenv("VAULT_PATH", "./AI_Employee_Vault"))
CREDENTIALS_PATH = Path(os.getenv("GMAIL_CREDENTIALS_PATH", "./credentials/credentials.json"))
TOKEN_PATH = Path(os.getenv("GMAIL_TOKEN_PATH", "./credentials/token.json"))
STATE_PATH = Path(os.getenv("GMAIL_STATE_PATH", "./credentials/gmail_state.json"))
CHECK_INTERVAL = int(os.getenv("GMAIL_CHECK_INTERVAL", "120"))

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("GmailWatcher")


class GmailWatcher:
    """Watches Gmail for unread important messages."""

    def __init__(self, vault_path: Path):
        self.vault_path = vault_path
        self.needs_action = vault_path / "Needs_Action"
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.service = None

    def authenticate(self):
        """Authenticate with Gmail API using OAuth2."""
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build

        creds = None

        if TOKEN_PATH.exists():
            creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not CREDENTIALS_PATH.exists():
                    logger.error(
                        f"Credentials file not found at {CREDENTIALS_PATH.resolve()}. "
                        f"See docs/GMAIL_SETUP.md for setup instructions."
                    )
                    sys.exit(1)

                flow = InstalledAppFlow.from_client_secrets_file(
                    str(CREDENTIALS_PATH), SCOPES
                )
                creds = flow.run_local_server(port=0)

            TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
            TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
            logger.info(f"Token saved to {TOKEN_PATH}")

        self.service = build("gmail", "v1", credentials=creds)
        logger.info("Gmail API authenticated successfully.")

    def _already_processed(self, msg_id: str) -> bool:
        """Check if an action file already exists for this message ID."""
        folders = [self.needs_action, self.vault_path / "Done",
                   self.vault_path / "In_Progress"]
        for folder in folders:
            if folder.exists() and list(folder.glob(f"EMAIL_{msg_id}*.md")):
                return True
        return False

    def check_for_updates(self) -> list:
        """Query Gmail for unread important messages."""
        if not self.service:
            self.authenticate()

        try:
            results = self.service.users().messages().list(
                userId="me", q="is:unread is:important", maxResults=10
            ).execute()

            messages = results.get("messages", [])
            if not messages:
                logger.debug("No new unread important messages.")
                return []

            new_messages = [
                m for m in messages if not self._already_processed(m["id"])
            ]

            logger.info(f"Found {len(new_messages)} new message(s) to process.")
            return new_messages

        except Exception as e:
            logger.error(f"Error checking Gmail: {e}")
            return []

    def create_action_file(self, message_stub: dict) -> Path:
        """Fetch full message details and create an action file."""
        msg_id = message_stub["id"]

        msg = self.service.users().messages().get(
            userId="me", id=msg_id, format="full"
        ).execute()

        # Extract headers
        headers = {}
        for header in msg.get("payload", {}).get("headers", []):
            headers[header["name"].lower()] = header["value"]

        sender = headers.get("from", "Unknown")
        subject = headers.get("subject", "No Subject")
        date = headers.get("date", "")
        sender_name, sender_email = parseaddr(sender)

        body = self._extract_body(msg)

        label_ids = msg.get("labelIds", [])
        priority = "high" if "IMPORTANT" in label_ids else "medium"

        timestamp = datetime.now()
        action_filename = f"EMAIL_{msg_id}.md"

        content = f"""---
type: email
from: "{sender}"
subject: "{subject}"
message_id: "{msg_id}"
received: {timestamp.isoformat()}
email_date: "{date}"
priority: {priority}
status: pending
---

# Email from {sender_name or sender_email}

## Subject: {subject}

## Email Content
{body}

## Metadata
- **From**: {sender}
- **Date**: {date}
- **Gmail ID**: {msg_id}
- **Labels**: {', '.join(label_ids)}

## Suggested Actions
- [ ] Read and analyze email content
- [ ] Draft a reply if needed
- [ ] Forward to relevant party if needed
- [ ] Archive after processing
"""

        action_path = self.needs_action / action_filename
        action_path.write_text(content, encoding="utf-8")
        logger.info(f"Created action file: {action_path.name}")
        return action_path

    def _extract_body(self, msg: dict) -> str:
        """Extract plain text body from Gmail message."""
        snippet = msg.get("snippet", "")
        payload = msg.get("payload", {})

        # Simple single-part message
        if payload.get("mimeType") == "text/plain" and "data" in payload.get("body", {}):
            return base64.urlsafe_b64decode(payload["body"]["data"]).decode(
                "utf-8", errors="replace"
            )

        # Multipart: search for text/plain parts
        for part in payload.get("parts", []):
            if part.get("mimeType") == "text/plain" and "data" in part.get("body", {}):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode(
                    "utf-8", errors="replace"
                )
            # Nested multipart
            for subpart in part.get("parts", []):
                if subpart.get("mimeType") == "text/plain" and "data" in subpart.get("body", {}):
                    return base64.urlsafe_b64decode(subpart["body"]["data"]).decode(
                        "utf-8", errors="replace"
                    )

        return snippet if snippet else "(No text content available)"

    def run(self):
        """Continuous monitoring loop."""
        self.authenticate()
        logger.info(f"Starting GmailWatcher (interval={CHECK_INTERVAL}s)")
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
        self.authenticate()
        logger.info("Running single Gmail check cycle")
        messages = self.check_for_updates()
        for msg in messages:
            self.create_action_file(msg)
        logger.info(f"Processed {len(messages)} message(s)")
        return messages


def main():
    parser = argparse.ArgumentParser(description="Watch Gmail for unread important emails")
    parser.add_argument("--once", action="store_true", help="Run a single check and exit")
    parser.add_argument("--setup", action="store_true", help="Run OAuth setup only")
    args = parser.parse_args()

    if args.setup:
        watcher = GmailWatcher(VAULT_PATH)
        watcher.authenticate()
        print(f"Gmail authentication complete! Token saved to {TOKEN_PATH.resolve()}")
        return

    watcher = GmailWatcher(VAULT_PATH)
    if args.once:
        watcher.run_once()
    else:
        watcher.run()


if __name__ == "__main__":
    main()
