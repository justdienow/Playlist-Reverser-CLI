"""
models.py - typed data containers for SoundCloud API responses.

These are plain dataclasses; no business logic lives here.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

@dataclass
class TokenSet:
    """Represents a full OAuth token response, plus a local saved_at timestamp."""

    access_token: str
    refresh_token: str
    expires_in: int          # seconds, as returned by the API
    scope: str = ""
    token_type: str = "bearer"
    saved_at: float = field(default_factory=time.time)

    def is_expired(self, buffer_seconds: int = 60) -> bool:
        """Return True if the token will expire within buffer_seconds."""
        return (time.time() - self.saved_at) >= (self.expires_in - buffer_seconds)

    @classmethod
    def from_dict(cls, data: dict) -> "TokenSet":
        return cls(
            access_token=data["access_token"],
            refresh_token=data["refresh_token"],
            expires_in=data.get("expires_in", 3600),
            scope=data.get("scope", ""),
            token_type=data.get("token_type", "bearer"),
            saved_at=data.get("saved_at", time.time()),
        )

    def to_dict(self) -> dict:
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_in": self.expires_in,
            "scope": self.scope,
            "token_type": self.token_type,
            "saved_at": self.saved_at,
        }


# ---------------------------------------------------------------------------
# API resources  (populated from API responses - fields may be None if absent)
# ---------------------------------------------------------------------------

@dataclass
class User:
    id: int
    username: str
    permalink_url: str
    avatar_url: str | None = None
    full_name: str | None = None
    followers_count: int | None = None
    followings_count: int | None = None
    track_count: int | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "User":
        return cls(
            id=data["id"],
            username=data["username"],
            permalink_url=data.get("permalink_url", ""),
            avatar_url=data.get("avatar_url"),
            full_name=data.get("full_name"),
            followers_count=data.get("followers_count"),
            followings_count=data.get("followings_count"),
            track_count=data.get("track_count"),
        )


@dataclass
class Track:
    id: int
    title: str
    permalink_url: str
    user: User | None = None
    duration: int | None = None          # milliseconds
    playback_count: int | None = None
    likes_count: int | None = None
    stream_url: str | None = None
    artwork_url: str | None = None
    access: str | None = None            # "playable" | "preview" | "blocked"
    genre: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "Track":
        user_data = data.get("user")
        return cls(
            id=data["id"],
            title=data.get("title", ""),
            permalink_url=data.get("permalink_url", ""),
            user=User.from_dict(user_data) if user_data else None,
            duration=data.get("duration"),
            playback_count=data.get("playback_count"),
            likes_count=data.get("likes_count"),
            stream_url=data.get("stream_url"),
            artwork_url=data.get("artwork_url"),
            access=data.get("access"),
            genre=data.get("genre"),
        )


@dataclass
class Playlist:
    id: int
    title: str
    permalink_url: str
    user: User | None = None
    track_count: int | None = None
    likes_count: int | None = None
    sharing: str | None = None           # "public" | "private"
    tracks: list[Track] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> "Playlist":
        user_data = data.get("user")
        tracks = [Track.from_dict(t) for t in data.get("tracks", [])]
        return cls(
            id=data["id"],
            title=data.get("title", ""),
            permalink_url=data.get("permalink_url", ""),
            user=User.from_dict(user_data) if user_data else None,
            track_count=data.get("track_count"),
            likes_count=data.get("likes_count"),
            sharing=data.get("sharing"),
            tracks=tracks,
        )
