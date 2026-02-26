"""Tests for token_store.py"""

import json
import time
from pathlib import Path

import pytest

from playlist_reverser.models import TokenSet
from playlist_reverser.token_store import TokenStore


@pytest.fixture
def tmp_store(tmp_path) -> TokenStore:
    return TokenStore(tmp_path / "tokens.json")


@pytest.fixture
def sample_tokens() -> TokenSet:
    return TokenSet(
        access_token="acc",
        refresh_token="ref",
        expires_in=3600,
        saved_at=time.time(),
    )


def test_load_returns_none_when_file_missing(tmp_store):
    assert tmp_store.load() is None


def test_save_and_load_round_trip(tmp_store, sample_tokens):
    tmp_store.save(sample_tokens)
    loaded = tmp_store.load()
    assert loaded is not None
    assert loaded.access_token == sample_tokens.access_token
    assert loaded.refresh_token == sample_tokens.refresh_token


def test_save_overwrites_previous(tmp_store, sample_tokens):
    tmp_store.save(sample_tokens)
    updated = TokenSet(
        access_token="new_acc",
        refresh_token="new_ref",
        expires_in=3600,
    )
    tmp_store.save(updated)
    loaded = tmp_store.load()
    assert loaded.access_token == "new_acc"


def test_delete_removes_file(tmp_store, sample_tokens):
    tmp_store.save(sample_tokens)
    tmp_store.delete()
    assert not tmp_store.path.exists()


def test_delete_is_idempotent(tmp_store):
    # Should not raise even if file doesn't exist
    tmp_store.delete()


def test_load_returns_none_on_corrupt_file(tmp_store):
    tmp_store.path.write_text("not valid json{{{")
    assert tmp_store.load() is None
