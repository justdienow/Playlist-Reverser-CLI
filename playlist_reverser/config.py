"""
config.py - all configuration loaded from environment variables.

Copy .env.example to .env and fill in your credentials.
Never import secrets directly in other modules; always go through this module.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# OAuth credentials (required)
# ---------------------------------------------------------------------------
CLIENT_ID: str = os.environ["SC_CLIENT_ID"]
CLIENT_SECRET: str = os.environ["SC_CLIENT_SECRET"]
REDIRECT_URI: str = os.getenv("SC_REDIRECT_URI", "http://127.0.0.1:8888/callback")

# ---------------------------------------------------------------------------
# Token storage
# ---------------------------------------------------------------------------
TOKEN_FILE: Path = Path(os.getenv("SC_TOKEN_FILE", "playlist_reverser_tokens.json"))

# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------
AUTH_URL = "https://secure.soundcloud.com/authorize"
TOKEN_URL = "https://secure.soundcloud.com/oauth/token"
SIGN_OUT_URL = "https://secure.soundcloud.com/sign-out"
API_BASE = "https://api.soundcloud.com"

# ---------------------------------------------------------------------------
# Token behaviour
# ---------------------------------------------------------------------------
# Refresh the token this many seconds before it actually expires
TOKEN_REFRESH_BUFFER_SECONDS: int = int(os.getenv("SC_TOKEN_REFRESH_BUFFER", "60"))

# ---------------------------------------------------------------------------
# Local callback server
# ---------------------------------------------------------------------------
CALLBACK_HOST = "127.0.0.1"
CALLBACK_PORT: int = int(os.getenv("SC_CALLBACK_PORT", "8888"))
CALLBACK_TIMEOUT_SECONDS: int = int(os.getenv("SC_CALLBACK_TIMEOUT", "120"))
