"""
Tests for client.py

All HTTP calls are mocked - no real network requests.
"""

import time
from unittest.mock import MagicMock, patch

import pytest
import requests
import responses as rsps_lib

from playlist_reverser.client import SoundCloudClient, SoundCloudAPIError
from playlist_reverser.models import TokenSet
from playlist_reverser.token_store import TokenStore


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_store(tokens: TokenSet, tmp_path) -> TokenStore:
    store = TokenStore(tmp_path / "tokens.json")
    store.save(tokens)
    return store


def _fresh_tokens() -> TokenSet:
    return TokenSet(
        access_token="fresh_token",
        refresh_token="fresh_refresh",
        expires_in=3600,
        saved_at=time.time(),
    )


def _expired_tokens() -> TokenSet:
    return TokenSet(
        access_token="old_token",
        refresh_token="old_refresh",
        expires_in=3600,
        saved_at=time.time() - 4000,
    )


# ---------------------------------------------------------------------------
# Construction
# ---------------------------------------------------------------------------

def test_client_loads_fresh_tokens_without_refresh(tmp_path):
    store = _make_store(_fresh_tokens(), tmp_path)
    client = SoundCloudClient(store=store)
    assert client._tokens.access_token == "fresh_token"


@patch("playlist_reverser.client.refresh_token")
def test_client_refreshes_expired_tokens_on_init(mock_refresh, tmp_path):
    expired = _expired_tokens()
    new_tokens = TokenSet(
        access_token="refreshed", refresh_token="new_ref", expires_in=3600, saved_at=time.time()
    )
    mock_refresh.return_value = new_tokens
    store = _make_store(expired, tmp_path)
    client = SoundCloudClient(store=store)
    assert client._tokens.access_token == "refreshed"
    mock_refresh.assert_called_once_with(expired)


# ---------------------------------------------------------------------------
# Request handling
# ---------------------------------------------------------------------------

@rsps_lib.activate
def test_get_returns_response(tmp_path):
    rsps_lib.add(rsps_lib.GET, "https://api.soundcloud.com/me", json={"id": 1, "username": "t"}, status=200)
    store = _make_store(_fresh_tokens(), tmp_path)
    client = SoundCloudClient(store=store)
    resp = client.get("/me")
    assert resp.json()["username"] == "t"


@rsps_lib.activate
@patch("playlist_reverser.client.refresh_token")
def test_get_retries_on_401(mock_refresh, tmp_path):
    new_tokens = TokenSet(
        access_token="retried_token", refresh_token="r", expires_in=3600, saved_at=time.time()
    )
    mock_refresh.return_value = new_tokens

    rsps_lib.add(rsps_lib.GET, "https://api.soundcloud.com/me", status=401)
    rsps_lib.add(rsps_lib.GET, "https://api.soundcloud.com/me", json={"id": 1}, status=200)

    store = _make_store(_fresh_tokens(), tmp_path)
    client = SoundCloudClient(store=store)
    resp = client.get("/me")
    assert resp.status_code == 200
    mock_refresh.assert_called_once()


@rsps_lib.activate
def test_raises_api_error_on_404(tmp_path):
    rsps_lib.add(rsps_lib.GET, "https://api.soundcloud.com/tracks/999", json={"message": "Not found"}, status=404)
    store = _make_store(_fresh_tokens(), tmp_path)
    client = SoundCloudClient(store=store)
    with pytest.raises(SoundCloudAPIError) as exc_info:
        client.get("/tracks/999")
    assert exc_info.value.status_code == 404


@rsps_lib.activate
def test_raises_api_error_on_429(tmp_path):
    rsps_lib.add(
        rsps_lib.GET,
        "https://api.soundcloud.com/tracks",
        status=429,
        headers={"Retry-After": "30"},
    )
    store = _make_store(_fresh_tokens(), tmp_path)
    client = SoundCloudClient(store=store)
    with pytest.raises(SoundCloudAPIError) as exc_info:
        client.get("/tracks")
    assert exc_info.value.status_code == 429
    assert "30" in str(exc_info.value)


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

@rsps_lib.activate
def test_paginate_follows_next_href(tmp_path):
    rsps_lib.add(
        rsps_lib.GET,
        "https://api.soundcloud.com/me/tracks",
        json={
            "collection": [{"id": 1}, {"id": 2}],
            "next_href": "https://api.soundcloud.com/me/tracks?cursor=abc",
        },
        status=200,
    )
    rsps_lib.add(
        rsps_lib.GET,
        "https://api.soundcloud.com/me/tracks",
        json={"collection": [{"id": 3}]},
        status=200,
    )

    store = _make_store(_fresh_tokens(), tmp_path)
    client = SoundCloudClient(store=store)
    items = list(client.paginate("/me/tracks"))
    assert [i["id"] for i in items] == [1, 2, 3]
