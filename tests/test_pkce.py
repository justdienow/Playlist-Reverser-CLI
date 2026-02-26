"""Tests for pkce.py"""

import base64
import hashlib

from playlist_reverser.pkce import generate_pkce_pair


def test_returns_pkce_pair():
    pair = generate_pkce_pair()
    assert pair.code_verifier
    assert pair.code_challenge


def test_challenge_derives_from_verifier():
    """The challenge must equal S256(verifier)."""
    pair = generate_pkce_pair()
    digest = hashlib.sha256(pair.code_verifier.encode()).digest()
    expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    assert pair.code_challenge == expected


def test_no_padding_characters():
    pair = generate_pkce_pair()
    assert "=" not in pair.code_verifier
    assert "=" not in pair.code_challenge


def test_pairs_are_unique():
    a = generate_pkce_pair()
    b = generate_pkce_pair()
    assert a.code_verifier != b.code_verifier
    assert a.code_challenge != b.code_challenge
