"""Tests for models.py"""

import time
import pytest
from playlist_reverser.models import TokenSet, User, Track, Playlist


class TestTokenSet:
    def test_from_dict(self):
        data = {
            "access_token": "a",
            "refresh_token": "r",
            "expires_in": 3600,
            "scope": "read",
            "token_type": "bearer",
            "saved_at": 1000.0,
        }
        ts = TokenSet.from_dict(data)
        assert ts.access_token == "a"
        assert ts.saved_at == 1000.0

    def test_to_dict_round_trip(self):
        ts = TokenSet(access_token="a", refresh_token="r", expires_in=3600, saved_at=1000.0)
        assert TokenSet.from_dict(ts.to_dict()).access_token == "a"

    def test_is_expired_when_old(self):
        ts = TokenSet(
            access_token="a", refresh_token="r", expires_in=3600, saved_at=time.time() - 4000
        )
        assert ts.is_expired()

    def test_not_expired_when_fresh(self):
        ts = TokenSet(
            access_token="a", refresh_token="r", expires_in=3600, saved_at=time.time()
        )
        assert not ts.is_expired()


class TestUser:
    def test_from_dict_minimal(self):
        u = User.from_dict({"id": 1, "username": "testuser", "permalink_url": "https://sc.com/t"})
        assert u.id == 1
        assert u.username == "testuser"


class TestTrack:
    def test_from_dict_with_user(self):
        data = {
            "id": 42,
            "title": "My Track",
            "permalink_url": "https://sc.com/track",
            "user": {"id": 1, "username": "artist", "permalink_url": "https://sc.com/artist"},
        }
        t = Track.from_dict(data)
        assert t.id == 42
        assert t.user.username == "artist"

    def test_from_dict_without_user(self):
        t = Track.from_dict({"id": 1, "title": "T", "permalink_url": ""})
        assert t.user is None


class TestPlaylist:
    def test_from_dict_with_tracks(self):
        data = {
            "id": 10,
            "title": "My Playlist",
            "permalink_url": "",
            "tracks": [
                {"id": 1, "title": "T1", "permalink_url": ""},
                {"id": 2, "title": "T2", "permalink_url": ""},
            ],
        }
        p = Playlist.from_dict(data)
        assert len(p.tracks) == 2
        assert p.tracks[0].title == "T1"
