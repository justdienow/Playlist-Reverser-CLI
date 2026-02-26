"""
auth.py - SoundCloud OAuth 2.1 Authorization Code flow with PKCE.

Responsibilities:
  - Build the authorization URL
  - Run a local HTTP server to catch the redirect callback
  - Exchange the auth code for tokens
  - Refresh tokens

Does NOT own: token storage, HTTP client, config loading.
"""

import logging
import secrets
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

from playlist_reverser import config
from playlist_reverser.models import TokenSet
from playlist_reverser.pkce import generate_pkce_pair

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class AuthError(Exception):
    """Raised when any part of the OAuth flow fails."""


class StateMismatchError(AuthError):
    """Raised when the state parameter doesn't match - possible CSRF."""


# ---------------------------------------------------------------------------
# Local callback server
# ---------------------------------------------------------------------------

class _CallbackHandler(BaseHTTPRequestHandler):
    """Minimal one-shot HTTP handler that captures the authorization code."""

    auth_code: str | None = None
    state_received: str | None = None
    error: str | None = None

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        _CallbackHandler.auth_code = params.get("code", [None])[0]
        _CallbackHandler.state_received = params.get("state", [None])[0]
        _CallbackHandler.error = params.get("error", [None])[0]

        body = b"<h2>Authorised! You can close this tab and return to the terminal.</h2>"
        if _CallbackHandler.error:
            body = f"<h2>Error: {_CallbackHandler.error}</h2>".encode()

        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # silence default server logs


def _wait_for_callback() -> tuple[str, str]:
    """Block until SoundCloud redirects to the local callback URI.

    Returns (auth_code, state_received).
    Raises AuthError if the user denied access or the timeout was reached.
    """
    server = HTTPServer((config.CALLBACK_HOST, config.CALLBACK_PORT), _CallbackHandler)
    server.timeout = config.CALLBACK_TIMEOUT_SECONDS

    logger.debug(
        "Listening for OAuth callback on %s:%s",
        config.CALLBACK_HOST,
        config.CALLBACK_PORT,
    )
    server.handle_request()

    if _CallbackHandler.error:
        raise AuthError(f"User denied access or an error occurred: {_CallbackHandler.error}")

    if not _CallbackHandler.auth_code:
        raise AuthError("No authorization code received. Did the browser redirect complete?")

    return _CallbackHandler.auth_code, _CallbackHandler.state_received


# ---------------------------------------------------------------------------
# Authorization Code + PKCE flow
# ---------------------------------------------------------------------------

def build_authorization_url(code_challenge: str, state: str) -> str:
    """Construct the URL the user's browser should be sent to."""
    params = {
        "client_id": config.CLIENT_ID,
        "redirect_uri": config.REDIRECT_URI,
        "response_type": "code",
        "scope": "",
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "state": state,
    }
    return config.AUTH_URL + "?" + urllib.parse.urlencode(params)


def authorize() -> TokenSet:
    """Run the full Authorization Code + PKCE flow.

    Opens the user's browser, waits for the callback, validates state,
    and exchanges the code for a TokenSet.

    Returns a TokenSet ready to be persisted by TokenStore.
    """
    pkce = generate_pkce_pair()
    state = secrets.token_urlsafe(16)

    auth_url = build_authorization_url(pkce.code_challenge, state)
    logger.info("Opening browser for SoundCloud login...")
    print(f"\n[auth] Opening browser:\n{auth_url}\n")
    webbrowser.open(auth_url)

    print(f"[auth] Waiting for redirect (timeout: {config.CALLBACK_TIMEOUT_SECONDS}s)...")
    auth_code, state_received = _wait_for_callback()

    if state_received != state:
        raise StateMismatchError(
            f"State mismatch - expected {state!r}, got {state_received!r}. "
            "Aborting to protect against CSRF."
        )

    return _exchange_code(auth_code, pkce.code_verifier)


def _exchange_code(auth_code: str, code_verifier: str) -> TokenSet:
    """POST the authorization code + verifier to get tokens."""
    logger.debug("Exchanging authorization code for tokens...")
    resp = requests.post(
        config.TOKEN_URL,
        headers={"Accept": "application/json; charset=utf-8"},
        data={
            "grant_type": "authorization_code",
            "client_id": config.CLIENT_ID,
            "client_secret": config.CLIENT_SECRET,
            "redirect_uri": config.REDIRECT_URI,
            "code_verifier": code_verifier,
            "code": auth_code,
        },
        timeout=15,
    )
    _raise_for_auth_error(resp)
    logger.info("Authorization complete.")
    return TokenSet.from_dict(resp.json())


# ---------------------------------------------------------------------------
# Token refresh
# ---------------------------------------------------------------------------

def refresh_token(tokens: TokenSet) -> TokenSet:
    """Exchange a refresh_token for a new TokenSet.

    SoundCloud refresh tokens are single-use - the caller must persist
    the returned TokenSet immediately.
    """
    logger.debug("Refreshing access token...")
    resp = requests.post(
        config.TOKEN_URL,
        headers={"Accept": "application/json; charset=utf-8"},
        data={
            "grant_type": "refresh_token",
            "client_id": config.CLIENT_ID,
            "client_secret": config.CLIENT_SECRET,
            "refresh_token": tokens.refresh_token,
        },
        timeout=15,
    )
    _raise_for_auth_error(resp)
    logger.info("Token refreshed successfully.")
    return TokenSet.from_dict(resp.json())


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _raise_for_auth_error(resp: requests.Response) -> None:
    """Raise AuthError with a useful message on non-2xx responses."""
    if resp.ok:
        return
    try:
        detail = resp.json()
    except Exception:
        detail = resp.text
    raise AuthError(f"Token endpoint returned {resp.status_code}: {detail}")
