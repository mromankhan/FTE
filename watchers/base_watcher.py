import time
import logging
from pathlib import Path
from abc import ABC, abstractmethod


class BaseWatcher(ABC):
    """Base class for all watcher scripts.

    Watchers monitor external sources and create .md action files
    in the vault's Needs_Action folder for Claude to process.
    """

    def __init__(self, vault_path: str, check_interval: int = 60):
        self.vault_path = Path(vault_path)
        self.needs_action = self.vault_path / "Needs_Action"
        self.needs_action.mkdir(parents=True, exist_ok=True)
        self.check_interval = check_interval
        self.logger = logging.getLogger(self.__class__.__name__)

    @abstractmethod
    def check_for_updates(self) -> list:
        """Return list of new items to process."""
        pass

    @abstractmethod
    def create_action_file(self, item) -> Path:
        """Create .md file in Needs_Action folder. Return the file path."""
        pass

    def run(self):
        """Main loop: poll for updates and create action files."""
        self.logger.info(f"Starting {self.__class__.__name__} (interval={self.check_interval}s)")
        while True:
            try:
                items = self.check_for_updates()
                for item in items:
                    filepath = self.create_action_file(item)
                    self.logger.info(f"Created action file: {filepath}")
            except KeyboardInterrupt:
                self.logger.info("Watcher stopped by user.")
                break
            except Exception as e:
                self.logger.error(f"Error in watch cycle: {e}")
            time.sleep(self.check_interval)

    def run_once(self):
        """Run a single check cycle (useful for testing)."""
        self.logger.info(f"Running single check cycle for {self.__class__.__name__}")
        items = self.check_for_updates()
        for item in items:
            filepath = self.create_action_file(item)
            self.logger.info(f"Created action file: {filepath}")
        return items
