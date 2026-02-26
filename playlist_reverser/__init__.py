"""
playlist_reverser - Python client for the SoundCloud Public API.

Public surface:
    SoundCloudClient   - authenticated HTTP client with auto-refresh
    TokenStore         - token persistence
    TokenSet           - OAuth token model
    Track, User, Playlist - API resource models
"""

from playlist_reverser.client import SoundCloudClient, SoundCloudAPIError
from playlist_reverser.token_store import TokenStore
from playlist_reverser.models import TokenSet, Track, User, Playlist

__all__ = [
    "SoundCloudClient",
    "SoundCloudAPIError",
    "TokenStore",
    "TokenSet",
    "Track",
    "User",
    "Playlist",
]
