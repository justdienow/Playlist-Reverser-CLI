"""
token_store.py - reads and writes TokenSet to disk.

This module owns exactly one thing: token persistence.
Auth logic and HTTP live elsewhere.
"""

import json
import logging
from pathlib import Path

from playlist_reverser.models import TokenSet

logger = logging.getLogger(__name__)


class TokenStore:
    def __init__(self, path: Path):
        self.path = path

    def load(self) -> TokenSet | None:
        """Return the stored TokenSet, or None if the file doesn't exist."""
        if not self.path.exists():
            return None
        try:
            data = json.loads(self.path.read_text())
            logger.debug("Loaded tokens from %s", self.path)
            return TokenSet.from_dict(data)
        except (json.JSONDecodeError, KeyError) as exc:
            logger.warning("Token file corrupt or unreadable (%s) - ignoring.", exc)
            return None

    def save(self, tokens: TokenSet) -> None:
        """Persist a TokenSet to disk, overwriting any previous file."""
        self.path.write_text(json.dumps(tokens.to_dict(), indent=2))
        logger.debug("Tokens saved to %s", self.path)

    def delete(self) -> None:
        """Remove the token file (used on sign-out)."""
        if self.path.exists():
            self.path.unlink()
            logger.debug("Token file deleted: %s", self.path)
