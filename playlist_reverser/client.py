"""
client.py - authenticated HTTP client for the SoundCloud API.

Responsibilities:
  - Inject the OAuth token on every request
  - Detect token expiry and auto-refresh (using auth.py + token_store.py)
  - Wrap HTTP errors in SoundCloudAPIError
  - Provide a paginate() generator for endpoints that use next_href

Does NOT own: auth flow, token persistence, PKCE.
"""

import logging
from collections.abc import Generator
from typing import Any

import requests

from playlist_reverser import config
from playlist_reverser.auth import authorize, refresh_token
from playlist_reverser.models import TokenSet
from playlist_reverser.token_store import TokenStore

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class SoundCloudAPIError(Exception):
    """Raised when the API returns an unexpected HTTP error."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(f"[{status_code}] {message}")


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class SoundCloudClient:
    """Authenticated SoundCloud API client.

    On construction it ensures a valid TokenSet exists (running the full
    Authorization Code flow if needed) and keeps tokens fresh automatically.

    Usage:
        client = SoundCloudClient()
        me = client.get("/me").json()
    """

    def __init__(self, store: TokenStore | None = None):
        self._store = store or TokenStore(config.TOKEN_FILE)
        self._tokens = self._ensure_tokens()
        self._session = requests.Session()
        self._session.headers.update({"Accept": "application/json; charset=utf-8"})
        self._apply_token()

    # ------------------------------------------------------------------
    # Token management
    # ------------------------------------------------------------------

    def _ensure_tokens(self) -> TokenSet:
        """Load tokens from disk, refresh if expired, or run the full auth flow."""
        tokens = self._store.load()
        if tokens is None:
            logger.info("No stored tokens - starting authorization flow.")
            tokens = authorize()
            self._store.save(tokens)
        elif tokens.is_expired(config.TOKEN_REFRESH_BUFFER_SECONDS):
            tokens = self._do_refresh(tokens)
        else:
            logger.debug("Using cached access token.")
        return tokens

    def _do_refresh(self, tokens: TokenSet) -> TokenSet:
        """Refresh and persist the token set."""
        new_tokens = refresh_token(tokens)
        self._store.save(new_tokens)
        return new_tokens

    def _apply_token(self) -> None:
        """Set the Authorization header on the shared session."""
        self._session.headers["Authorization"] = f"OAuth {self._tokens.access_token}"

    def _check_and_refresh(self) -> None:
        """Proactively refresh the token before it expires."""
        if self._tokens.is_expired(config.TOKEN_REFRESH_BUFFER_SECONDS):
            self._tokens = self._do_refresh(self._tokens)
            self._apply_token()

    # ------------------------------------------------------------------
    # HTTP verbs
    # ------------------------------------------------------------------

    def get(self, path: str, **kwargs) -> requests.Response:
        """GET request with auto-refresh on 401."""
        return self._request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        """POST request."""
        return self._request("POST", path, **kwargs)

    def put(self, path: str, **kwargs) -> requests.Response:
        """PUT request."""
        return self._request("PUT", path, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        """DELETE request."""
        return self._request("DELETE", path, **kwargs)

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        self._check_and_refresh()
        url = path if path.startswith("http") else config.API_BASE + path

        resp = self._session.request(method, url, timeout=20, **kwargs)

        if resp.status_code == 401:
            # Token may have been revoked externally - try one refresh
            logger.warning("401 received; attempting token refresh.")
            self._tokens = self._do_refresh(self._tokens)
            self._apply_token()
            resp = self._session.request(method, url, timeout=20, **kwargs)

        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "unknown")
            raise SoundCloudAPIError(429, f"Rate limited. Retry-After: {retry_after}s")

        if not resp.ok:
            self._raise_api_error(resp)

        return resp

    # ------------------------------------------------------------------
    # Pagination
    # ------------------------------------------------------------------

    def paginate(self, path: str, params: dict[str, Any] | None = None) -> Generator[dict, None, None]:
        """Yield every item across all pages of a paginated endpoint.

        Automatically follows `next_href` links until the collection is exhausted.

        Example:
            for track in client.paginate("/me/tracks", {"limit": 50}):
                print(track["title"])
        """
        request_params = dict(params or {})
        request_params.setdefault("linked_partitioning", "true")

        url: str | None = path
        while url:
            resp = self.get(url, params=request_params if url == path else None)
            data = resp.json()

            # Collections may be a list or an object with a "collection" key
            items = data if isinstance(data, list) else data.get("collection", [])
            yield from items

            url = data.get("next_href") if isinstance(data, dict) else None
            request_params = {}  # params are baked into next_href already

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _raise_api_error(resp: requests.Response) -> None:
        try:
            detail = resp.json().get("message") or resp.text
        except Exception:
            detail = resp.text
        raise SoundCloudAPIError(resp.status_code, detail)
