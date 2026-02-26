# Auth Flow Notes

## Overview

SoundCloud uses OAuth 2.1 with PKCE required for all authorization code flows.

## Step-by-step

```
App                         Browser                    SoundCloud
 |                             |                            |
 |-- generate PKCE pair ------>|                            |
 |-- open auth URL ----------->|                            |
 |                             |-- GET /authorize? -------->|
 |                             |<-- login page -------------|
 |                             |-- user approves ---------->|
 |                             |<-- redirect to callback ---|
 |<-- GET /callback?code=X ----|                            |
 |-- validate state ---------->|                            |
 |-- POST /oauth/token ------->|--------------------------->|
 |                             |                 (verify code_verifier)
 |<-- access_token + refresh_token -------------------------|
 |-- save to disk ------------>|                            |
```

## PKCE Details

- `code_verifier`: 32 random bytes, base64url-encoded (no padding) → ~43 chars
- `code_challenge`: SHA-256(verifier), base64url-encoded (no padding)
- `code_challenge_method`: always `S256`
- The verifier is never sent to the browser or SoundCloud until token exchange

## Token Lifecycle

- Access tokens expire in ~3600 seconds (1 hour) from `saved_at`
- Refresh tokens are **single-use** - always save the new pair immediately
- Rate limit on token endpoint: 50 tokens / 12h per app, 30 / 1h per IP
- Recommendation: reuse tokens aggressively, refresh proactively (60s buffer)

## State Parameter

A random nonce sent in the authorization URL and echoed back in the redirect.
Must be validated before exchanging the code to prevent CSRF attacks.
See `StateMismatchError` in `auth.py`.
