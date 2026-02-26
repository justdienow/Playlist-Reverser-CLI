# Playlist Reverser - Claude Code Context

## Project Purpose
A Python CLI application and supporting library for the SoundCloud Public API (OAuth 2.1).
Lets a user browse any public SoundCloud profile's playlists, pick one, and save a
reversed copy as a private playlist on their own account.

---

## Workflow: Explore → Plan → Implement → Commit

Claude Code must follow this four-phase workflow for **every task**, no matter
how small. Do not skip phases or collapse them.

### 1. EXPLORE
Before writing any code, read the relevant files.
- Use `cat`, `grep`, or the file-viewer to understand existing code
- Check `docs/` for API notes and constraints
- Identify what already exists so you don't duplicate it
- Note any patterns already established (naming, error handling, typing style)

### 2. PLAN
Think out loud before implementing.
- Write a short bullet list of what you intend to change and why
- Call out any edge cases, API quirks, or risks
- If the task touches auth or token storage, flag it explicitly - these are sensitive
- **Wait for user approval before proceeding if the plan is non-trivial**

### 3. IMPLEMENT
Write the code following the conventions below.
- Make small, focused commits - one logical change per commit
- Do not refactor unrelated code in the same pass
- Run `pytest` after every change; do not leave failing tests

### 4. COMMIT
After implementation is verified:
```bash
git add -p          # stage interactively - review every hunk
git commit -m "type(scope): short description"
```
Commit message types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`

---

## Architecture

```
playlist-reverser/
├── CLAUDE.md               ← you are here (Claude Code reads this first)
├── README.md
├── LICENSE                 ← MIT
├── .env.example            ← copy to .env, never commit .env
├── requirements.txt
├── requirements-dev.txt
├── main.py                 ← entry point: calls cli.run()
│
├── playlist_reverser/      ← library + CLI package
│   ├── __init__.py         ← exports: SoundCloudClient, TokenStore
│   ├── config.py           ← loads .env, holds all constants
│   ├── pkce.py             ← PKCE generation (code_verifier, code_challenge)
│   ├── auth.py             ← Authorization Code + PKCE flow, refresh logic
│   ├── token_store.py      ← read/write tokens to disk (JSON)
│   ├── client.py           ← SoundCloudClient: authenticated requests, auto-refresh
│   ├── models.py           ← dataclasses: Track, User, Playlist, TokenSet
│   └── cli.py              ← interactive terminal CLI (arrow-key menu, reverse & save)
│
├── tests/
│   ├── conftest.py         ← shared fixtures (mock tokens, mock responses)
│   ├── test_pkce.py
│   ├── test_auth.py
│   ├── test_token_store.py
│   ├── test_client.py
│   └── test_models.py
│
├── examples/
│   └── smoke_test.py       ← non-interactive API explorer (search, resolve, paginate)
│
├── .github/
│   └── workflows/
│       └── ci.yml          ← GitHub Actions: lint, format-check, pytest + coverage
│
└── docs/
    ├── auth-flow.md        ← step-by-step OAuth 2.1 + PKCE notes
    └── api-notes.md        ← SoundCloud API quirks and gotchas
```

---

## Module Responsibilities (single responsibility - do not blur these)

| Module | Owns | Does NOT own |
|--------|------|--------------|
| `config.py` | env vars, constants | business logic |
| `pkce.py` | PKCE math only | network, storage |
| `auth.py` | OAuth flow, refresh | HTTP client, storage |
| `token_store.py` | disk read/write | auth logic, HTTP |
| `client.py` | authenticated HTTP | auth flow, storage |
| `models.py` | data shapes only | anything else |
| `cli.py` | interactive terminal UI, orchestration | HTTP logic, token management, PKCE |

---

## Code Conventions

### Python version
3.11+. Use modern typing (`X | None` not `Optional[X]`).

### Style
- `black` for formatting (line length 100)
- `ruff` for linting
- Type-annotate every function signature
- Docstrings on all public functions

### Error handling
- Raise specific exceptions, never swallow silently
- Wrap `requests` errors in a local `SoundCloudAPIError`
- On 401: attempt **one** token refresh, then re-raise if it fails again
- On 429: log the `Retry-After` header value before raising

### Secrets
- All secrets via environment variables loaded through `config.py`
- Never hardcode credentials anywhere
- `.env` is in `.gitignore` - never commit it

### Token storage
- Tokens stored in `playlist_reverser_tokens.json` (path configurable via `TOKEN_FILE` env var)
- Always include `saved_at` (unix timestamp) when persisting
- Refresh tokens are **single-use** on SoundCloud - always save the new set immediately

### Testing
- Use `pytest` + `pytest-mock`
- Mock all HTTP calls with `responses` library or `unittest.mock`
- Never make real network calls in tests
- Current CI threshold is 50% (raised from floor while `cli.py` tests are pending)
- Target is 80%+ once CLI helper functions are covered

---

## Key API Facts (read before touching auth or requests)

- **Base URL**: `https://api.soundcloud.com`
- **Auth URL**: `https://secure.soundcloud.com/authorize`
- **Token URL**: `https://secure.soundcloud.com/oauth/token`
- **Auth header**: `Authorization: OAuth <access_token>` (not `Bearer` on some endpoints - use `OAuth`)
- **PKCE**: Required. Method = S256. Generate `code_verifier` (32 random bytes, base64url), derive challenge via SHA-256.
- **Token TTL**: ~1 hour (`expires_in` seconds from `saved_at`)
- **Refresh tokens**: Single-use. Save the new pair immediately after refresh.
- **Rate limits (token endpoint)**: 50 tokens / 12 h per app, 30 tokens / 1 h per IP
- **Pagination**: Use `linked_partitioning=true`; follow `next_href` in responses
- **State param**: Required for CSRF protection. Validate it matches before exchanging the code.
- **Token endpoint auth**: Both `authorization_code` and `refresh_token` grant types require `client_id` + `client_secret` in the POST **body** - Basic auth does not work despite what some docs imply.
- **Playlist track format**: `POST /playlists` requires tracks as `{"urn": "soundcloud:tracks:<id>"}` - `{"id": <id>}` returns 422.
- **Resolve URL trailing slash**: `/resolve?url=https://soundcloud.com/username/` returns 404 - omit the trailing slash.

---

## Common Commands

```bash
# Install dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Run the CLI
py main.py

# Run the non-interactive API explorer (no menu)
py examples/smoke_test.py

# Run tests
pytest

# Run tests with coverage
pytest --cov=playlist_reverser --cov-report=term-missing

# Format + lint
black playlist_reverser/ tests/
ruff check playlist_reverser/ tests/

# Check for secrets accidentally staged
git diff --cached | grep -iE "(client_secret|access_token|refresh_token)"
```

---

## Current Status

| Area | Status |
|------|--------|
| PKCE generation | ✅ implemented |
| Auth Code flow (local callback server) | ✅ implemented |
| Token storage | ✅ implemented |
| Token refresh | ✅ implemented |
| SoundCloudClient (GET/POST + auto-refresh) | ✅ implemented |
| Models (dataclasses) | ✅ implemented |
| Tests | ✅ implemented |
| CLI (arrow-key menu, reverse & save) | ✅ implemented |
| Pagination helper | ✅ implemented |
| GitHub Actions CI | ✅ implemented |
| MIT License | ✅ added |
| CLI tests (`cli.py` helper functions) | 🔲 not started |

---

## What To Build Next (suggested order)

1. Tests for `cli.py` helper functions (`resolve_user`, `fetch_playlists`, `fetch_full_playlist`, `reverse_and_save`) to bring coverage back toward 80%
