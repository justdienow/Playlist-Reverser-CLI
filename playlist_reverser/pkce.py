"""
pkce.py - PKCE (Proof Key for Code Exchange) helpers.

SoundCloud requires PKCE with the S256 challenge method (OAuth 2.1).
Reference: https://www.rfc-editor.org/rfc/rfc7636.html
"""

import base64
import hashlib
import secrets
from dataclasses import dataclass


@dataclass(frozen=True)
class PKCEPair:
    """Immutable pair of PKCE values.

    code_verifier  - kept secret, sent only during token exchange
    code_challenge - derived from verifier, sent in the authorization URL
    """

    code_verifier: str
    code_challenge: str


def generate_pkce_pair() -> PKCEPair:
    """Generate a fresh PKCE verifier/challenge pair using S256.

    The verifier is 32 cryptographically random bytes encoded as base64url.
    The challenge is SHA-256(verifier) encoded as base64url (no padding).
    """
    raw = secrets.token_bytes(32)
    code_verifier = base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    digest = hashlib.sha256(code_verifier.encode()).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()

    return PKCEPair(code_verifier=code_verifier, code_challenge=code_challenge)
