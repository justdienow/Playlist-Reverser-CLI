"""Tests for auth.py"""

import urllib.parse
from unittest.mock import ANY, MagicMock, patch

import pytest
import requests
import responses as rsps_lib

from playlist_reverser.auth import (
    AuthError,
    StateMismatchError,
    _exchange_code,
    _raise_for_auth_error,
    authorize,
    build_authorization_url,
    refresh_token,
)
from playlist_reverser.models import TokenSet


TOKEN_URL = "https://secure.soundcloud.com/oauth/token"

_TOKEN_PAYLOAD = {
    "access_token": "new_access",
    "refresh_token": "new_refresh",
    "expires_in": 3600,
    "scope": "",
    "token_type": "bearer",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_response(status_code: int, json_body=None, text_body: str = "") -> MagicMock:
    resp = MagicMock(spec=requests.Response)
    resp.ok = 200 <= status_code < 300
    resp.status_code = status_code
    if json_body is not None:
        resp.json.return_value = json_body
    else:
        resp.json.side_effect = ValueError("no JSON")
    resp.text = text_body
    return resp


def _parse_url_params(url: str) -> dict:
    return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))


# ---------------------------------------------------------------------------
# build_authorization_url
# ---------------------------------------------------------------------------

class TestBuildAuthorizationUrl:
    def test_starts_with_auth_url(self):
        url = build_authorization_url("challenge", "state123")
        assert url.startswith("https://secure.soundcloud.com/authorize")

    def test_code_challenge_is_preserved(self):
        url = build_authorization_url("my_challenge", "state123")
        assert _parse_url_params(url)["code_challenge"] == "my_challenge"

    def test_state_is_preserved(self):
        url = build_authorization_url("challenge", "state123")
        assert _parse_url_params(url)["state"] == "state123"

    def test_challenge_method_is_s256(self):
        url = build_authorization_url("challenge", "state123")
        assert _parse_url_params(url)["code_challenge_method"] == "S256"

    def test_response_type_is_code(self):
        url = build_authorization_url("challenge", "state123")
        assert _parse_url_params(url)["response_type"] == "code"

    def test_different_states_produce_different_urls(self):
        url_a = build_authorization_url("challenge", "state_a")
        url_b = build_authorization_url("challenge", "state_b")
        assert url_a != url_b


# ---------------------------------------------------------------------------
# _raise_for_auth_error
# ---------------------------------------------------------------------------

class TestRaiseForAuthError:
    def test_does_not_raise_on_200(self):
        _raise_for_auth_error(_mock_response(200, json_body={}))  # must not raise

    def test_raises_auth_error_on_400_with_json(self):
        with pytest.raises(AuthError) as exc_info:
            _raise_for_auth_error(_mock_response(400, json_body={"error": "invalid_grant"}))
        assert "400" in str(exc_info.value)

    def test_raises_auth_error_on_400_with_text(self):
        with pytest.raises(AuthError) as exc_info:
            _raise_for_auth_error(_mock_response(400, text_body="Bad Request"))
        assert "400" in str(exc_info.value)

    def test_raises_auth_error_on_401(self):
        with pytest.raises(AuthError):
            _raise_for_auth_error(_mock_response(401, json_body={"error": "unauthorized"}))

    def test_error_message_contains_status_code(self):
        with pytest.raises(AuthError) as exc_info:
            _raise_for_auth_error(_mock_response(403, json_body={"error": "forbidden"}))
        assert "403" in str(exc_info.value)


# ---------------------------------------------------------------------------
# _exchange_code
# ---------------------------------------------------------------------------

class TestExchangeCode:
    @rsps_lib.activate
    def test_returns_token_set_on_success(self):
        rsps_lib.add(rsps_lib.POST, TOKEN_URL, json=_TOKEN_PAYLOAD, status=200)
        result = _exchange_code("auth_code_123", "verifier_abc")
        assert isinstance(result, TokenSet)
        assert result.access_token == "new_access"
        assert result.refresh_token == "new_refresh"

    @rsps_lib.activate
    def test_raises_auth_error_on_400(self):
        rsps_lib.add(rsps_lib.POST, TOKEN_URL, json={"error": "invalid_code"}, status=400)
        with pytest.raises(AuthError):
            _exchange_code("bad_code", "verifier_abc")

    @rsps_lib.activate
    def test_raises_auth_error_on_401(self):
        rsps_lib.add(rsps_lib.POST, TOKEN_URL, json={"error": "unauthorized"}, status=401)
        with pytest.raises(AuthError):
            _exchange_code("code", "verifier")


# ---------------------------------------------------------------------------
# refresh_token
# ---------------------------------------------------------------------------

class TestRefreshToken:
    @rsps_lib.activate
    def test_returns_new_token_set(self):
        old = TokenSet(access_token="old", refresh_token="old_refresh", expires_in=3600)
        rsps_lib.add(rsps_lib.POST, TOKEN_URL, json=_TOKEN_PAYLOAD, status=200)
        result = refresh_token(old)
        assert isinstance(result, TokenSet)
        assert result.access_token == "new_access"
        assert result.refresh_token == "new_refresh"

    @rsps_lib.activate
    def test_raises_auth_error_on_failure(self):
        old = TokenSet(access_token="old", refresh_token="expired", expires_in=3600)
        rsps_lib.add(rsps_lib.POST, TOKEN_URL, json={"error": "invalid_grant"}, status=400)
        with pytest.raises(AuthError):
            refresh_token(old)

    @rsps_lib.activate
    def test_new_tokens_have_correct_expiry(self):
        old = TokenSet(access_token="old", refresh_token="old_refresh", expires_in=3600)
        rsps_lib.add(rsps_lib.POST, TOKEN_URL, json=_TOKEN_PAYLOAD, status=200)
        result = refresh_token(old)
        assert result.expires_in == 3600


# ---------------------------------------------------------------------------
# authorize
# ---------------------------------------------------------------------------

class TestAuthorize:
    @patch("playlist_reverser.auth.webbrowser.open")
    @patch("playlist_reverser.auth._wait_for_callback")
    def test_raises_state_mismatch_on_wrong_state(self, mock_callback, mock_browser):
        mock_callback.return_value = ("auth_code", "completely_wrong_state")
        with pytest.raises(StateMismatchError):
            authorize()

    @patch("playlist_reverser.auth.webbrowser.open")
    @patch("playlist_reverser.auth._wait_for_callback")
    def test_state_mismatch_does_not_call_exchange(self, mock_callback, mock_browser):
        mock_callback.return_value = ("auth_code", "wrong_state")
        with patch("playlist_reverser.auth._exchange_code") as mock_exchange:
            with pytest.raises(StateMismatchError):
                authorize()
            mock_exchange.assert_not_called()

    @patch("playlist_reverser.auth.webbrowser.open")
    @patch("playlist_reverser.auth._wait_for_callback")
    @patch("playlist_reverser.auth._exchange_code")
    def test_happy_path_returns_token_set(self, mock_exchange, mock_callback, mock_browser):
        expected = TokenSet(access_token="fresh", refresh_token="fresh_ref", expires_in=3600)
        mock_exchange.return_value = expected

        # Capture the state embedded in the browser URL, then echo it back from the callback
        captured: dict = {}

        def capture_url(url: str) -> None:
            captured["state"] = _parse_url_params(url)["state"]

        mock_browser.side_effect = capture_url
        mock_callback.side_effect = lambda: ("auth_code_xyz", captured["state"])

        result = authorize()
        assert result.access_token == "fresh"
        mock_exchange.assert_called_once_with("auth_code_xyz", ANY)

    @patch("playlist_reverser.auth.webbrowser.open")
    @patch("playlist_reverser.auth._wait_for_callback")
    def test_opens_browser(self, mock_callback, mock_browser):
        mock_callback.return_value = ("code", "wrong_state")
        with pytest.raises(StateMismatchError):
            authorize()
        mock_browser.assert_called_once()

    def test_state_mismatch_error_is_subclass_of_auth_error(self):
        assert issubclass(StateMismatchError, AuthError)
