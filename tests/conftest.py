"""
conftest.py - shared pytest fixtures.
"""

import time
import pytest
from playlist_reverser.models import TokenSet


@pytest.fixture
def fresh_tokens() -> TokenSet:
    """A TokenSet that is not expired."""
    return TokenSet(
        access_token="test_access_token",
        refresh_token="test_refresh_token",
        expires_in=3600,
        saved_at=time.time(),
    )


@pytest.fixture
def expired_tokens() -> TokenSet:
    """A TokenSet that is already expired."""
    return TokenSet(
        access_token="old_access_token",
        refresh_token="old_refresh_token",
        expires_in=3600,
        saved_at=time.time() - 4000,  # saved over an hour ago
    )


@pytest.fixture
def token_response_payload() -> dict:
    """Mimics a raw token response from the SoundCloud token endpoint."""
    return {
        "access_token": "new_access_token",
        "refresh_token": "new_refresh_token",
        "expires_in": 3600,
        "scope": "",
        "token_type": "bearer",
    }
