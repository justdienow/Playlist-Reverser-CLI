"""
cli.py - interactive terminal CLI for the SoundCloud Playlist Reverser.

Responsibilities:
  - Show auth status on startup
  - Prompt for a SoundCloud username and resolve it to a User object
  - Present a main menu (List playlists / Change user / Quit)
  - Show a scrollable, keyboard-navigated playlist browser
  - Fetch a full playlist (with track-count fallback pagination)
  - Reverse the track list and POST a new private playlist prefixed with REV-

Does NOT own: HTTP logic, token management, PKCE, or model construction.
"""

import json as _json
import logging
import msvcrt
import os
import sys

from playlist_reverser import SoundCloudClient, SoundCloudAPIError, Playlist, Track, User
from playlist_reverser import config
from playlist_reverser.token_store import TokenStore

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# ANSI escape helpers
# ---------------------------------------------------------------------------

_HL    = "\033[7m"    # reverse-video highlight on
_RESET = "\033[0m"    # reset all attributes
_HIDE  = "\033[?25l"  # hide cursor during redraw
_SHOW  = "\033[?25h"  # show cursor after redraw
_CLR   = "\033[2K"    # erase entire current line
_UP    = "\033[{}A"   # move cursor up n lines (format placeholder)


# ---------------------------------------------------------------------------
# Key-reading primitive
# ---------------------------------------------------------------------------

def _read_key() -> str:
    """Block until a keypress and return a normalised token.

    Arrow keys on Windows produce a two-character sequence where the first
    byte is 0xe0 (or 0x00 for a second class of extended keys) and the
    second byte identifies the specific key.

    Returns one of: "UP", "DOWN", "ENTER", "Q", "L", "C", or "OTHER".
    """
    ch = msvcrt.getwch()
    if ch in ("\xe0", "\x00"):   # extended key sentinel
        ch2 = msvcrt.getwch()
        if ch2 == "H": return "UP"
        if ch2 == "P": return "DOWN"
        return "OTHER"
    if ch in ("\r", "\n"): return "ENTER"
    ch_upper = ch.upper()
    if ch_upper == "Q": return "Q"
    if ch_upper == "L": return "L"
    if ch_upper == "C": return "C"
    return "OTHER"


# ---------------------------------------------------------------------------
# In-place scrollable menu widget
# ---------------------------------------------------------------------------

def _arrow_menu(items: list[str], page: int = 10) -> int | None:
    """Display a scrollable highlighted list and return the selected index.

    Shows `page` items at a time. Arrow keys navigate; the selected row
    scrolls into view automatically. Enter confirms, Q cancels.

    Returns the integer index of the chosen item, or None if Q was pressed.
    """
    if not items:
        return None

    try:
        cols = os.get_terminal_size().columns
    except OSError:
        cols = 80
    max_width = max(cols - 4, 10)

    selected = 0
    offset = 0
    lines_printed = 0

    while True:
        # --- Erase previous frame ---
        sys.stdout.write(_HIDE)
        for _ in range(lines_printed):
            sys.stdout.write("\033[1A")  # up one line
            sys.stdout.write(_CLR)       # erase it
        lines_printed = 0

        # --- Render current frame ---
        visible_end = min(offset + page, len(items))
        for abs_idx in range(offset, visible_end):
            text = items[abs_idx][:max_width]
            if abs_idx == selected:
                sys.stdout.write(f"{_HL}  {text}{_RESET}\n")
            else:
                sys.stdout.write(f"  {text}\n")
            lines_printed += 1

        # Footer
        sys.stdout.write(
            f"  [{selected + 1}/{len(items)}]  \u2191\u2193 navigate   Enter select   Q back\n"
        )
        lines_printed += 1
        sys.stdout.write(_SHOW)
        sys.stdout.flush()

        # --- Read key and update state ---
        key = _read_key()
        if key == "UP":
            if selected > 0:
                selected -= 1
            if selected < offset:
                offset = selected
        elif key == "DOWN":
            if selected < len(items) - 1:
                selected += 1
            if selected >= offset + page:
                offset = selected - page + 1
        elif key == "ENTER":
            # Erase the menu before returning so the caller's output is clean
            sys.stdout.write(_HIDE)
            for _ in range(lines_printed):
                sys.stdout.write("\033[1A")
                sys.stdout.write(_CLR)
            sys.stdout.write(_SHOW)
            sys.stdout.flush()
            return selected
        elif key == "Q":
            sys.stdout.write(_HIDE)
            for _ in range(lines_printed):
                sys.stdout.write("\033[1A")
                sys.stdout.write(_CLR)
            sys.stdout.write(_SHOW)
            sys.stdout.flush()
            return None


# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------

def resolve_user(client: SoundCloudClient, username: str) -> User | None:
    """Resolve a SoundCloud username to a User object.

    Returns None (with a printed message) on 404 or if the result is not a user.
    Raises SoundCloudAPIError for any other HTTP error.
    """
    try:
        data = client.get("/resolve", params={"url": f"https://soundcloud.com/{username}"}).json()
    except SoundCloudAPIError as exc:
        if exc.status_code == 404:
            print(f"  User '{username}' not found. Check the spelling and try again.\n")
            return None
        raise

    if data.get("kind") != "user":
        print(f"  '{username}' is a {data.get('kind', 'unknown resource')}, not a user profile.\n")
        return None

    return User.from_dict(data)


def fetch_playlists(client: SoundCloudClient, user: User) -> list[Playlist]:
    """Fetch all playlists created by the given user.

    Uses paginate() so it works regardless of how many playlists the user has.
    Returns an empty list if the user has no playlists.
    """
    return [
        Playlist.from_dict(raw)
        for raw in client.paginate(f"/users/{user.id}/playlists", {"limit": 50})
    ]


def fetch_full_playlist(client: SoundCloudClient, playlist: Playlist) -> Playlist:
    """Fetch a playlist with its complete track list.

    GET /playlists/{id} returns up to 200 tracks inline. If track_count
    indicates more tracks exist, the remainder are fetched via pagination
    of /playlists/{id}/tracks.
    """
    full = Playlist.from_dict(client.get(f"/playlists/{playlist.id}").json())

    if full.track_count is not None and len(full.tracks) < full.track_count:
        raw_tracks = list(
            client.paginate(f"/playlists/{playlist.id}/tracks", {"limit": 200})
        )
        full.tracks = [Track.from_dict(t) for t in raw_tracks]

    return full


def reverse_and_save(client: SoundCloudClient, playlist: Playlist) -> str:
    """Reverse a playlist's tracks and save it as a new private playlist.

    Returns the permalink URL of the new playlist, or an empty string if the
    source playlist has no tracks (in which case a warning is printed).
    Raises SoundCloudAPIError on HTTP failure during creation.
    """
    print(f"  Fetching full track list for '{playlist.title}'...")
    full = fetch_full_playlist(client, playlist)

    if not full.tracks:
        print(f"  '{full.title}' has no tracks - nothing to reverse.\n")
        return ""

    reversed_tracks = list(reversed(full.tracks))
    new_title = f"REV-{full.title}"[:255]

    print(f"  Creating '{new_title}' ({len(reversed_tracks)} tracks)...")
    body = _json.dumps({
        "playlist": {
            "title": new_title,
            "sharing": "private",
            "tracks": [{"urn": f"soundcloud:tracks:{t.id}"} for t in reversed_tracks],
        }
    })
    logger.debug("POST /playlists - Content-Type: application/json; charset=utf-8")
    logger.debug("POST /playlists - body (first 500 chars): %s", body[:500])
    logger.debug(
        "First 3 track URNs: %s",
        [f"soundcloud:tracks:{t.id}" for t in reversed_tracks[:3]],
    )
    resp = client.post(
        "/playlists",
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    logger.debug("POST /playlists - response %s: %s", resp.status_code, resp.text[:300])
    new_playlist = Playlist.from_dict(resp.json())
    return new_playlist.permalink_url


# ---------------------------------------------------------------------------
# Interactive flow
# ---------------------------------------------------------------------------

def prompt_username() -> str:
    """Prompt until a non-empty username string is entered."""
    while True:
        username = input("Enter SoundCloud username: ").strip()
        if username:
            return username


def main_menu(client: SoundCloudClient, user: User) -> str:
    """Show the main menu for a resolved user and handle the selection.

    Returns "change" or "quit" as sentinels to user_loop.
    """
    while True:
        print(f"\nUser : {user.username}  ({user.permalink_url})")
        print("  [L] List playlists")
        print("  [C] Change user")
        print("  [Q] Quit")
        print()

        key = _read_key()

        if key == "L":
            print(f"  Fetching playlists for {user.username}...")
            try:
                playlists = fetch_playlists(client, user)
            except SoundCloudAPIError as exc:
                print(f"  Error fetching playlists: {exc}\n")
                continue

            if not playlists:
                print(f"  No playlists found for {user.username}.\n")
                continue

            # Build display strings: "Title  (N tracks)"
            display = [
                f"{pl.title}  ({pl.track_count or '?'} tracks)"
                for pl in playlists
            ]

            print()
            idx = _arrow_menu(display)
            if idx is None:
                continue  # user pressed Q - back to menu

            selected_playlist = playlists[idx]
            try:
                url = reverse_and_save(client, selected_playlist)
            except SoundCloudAPIError as exc:
                print(f"  Failed to create playlist: {exc}\n")
                logger.debug("Full error: %s", exc)
                continue

            if url:
                print(f"  Done! {url}\n")

        elif key == "C":
            return "change"

        elif key == "Q":
            return "quit"


def user_loop(client: SoundCloudClient) -> None:
    """Prompt for a username, resolve it, then run the main menu in a loop."""
    while True:
        username = prompt_username()
        user = resolve_user(client, username)
        if user is None:
            continue  # invalid username - re-prompt

        print(f"  Found: {user.username}\n")
        signal = main_menu(client, user)
        if signal == "quit":
            break
        # signal == "change" → loop back to prompt


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run() -> None:
    """Top-level CLI entry point.

    Shows auth status, creates SoundCloudClient (handles auth transparently),
    then enters the interactive user loop.
    """
    if os.getenv("SC_DEBUG"):
        logging.basicConfig(
            level=logging.DEBUG,
            format="[DEBUG %(name)s] %(message)s",
            stream=sys.stderr,
        )
        logger.debug("Debug logging enabled.")

    print("=== Playlist Reverser ===\n")

    # Auth status (no network calls - reads local token file only)
    store = TokenStore(config.TOKEN_FILE)
    tokens = store.load()
    if tokens is None:
        print("Not logged in - your browser will open to authenticate.\n")
    elif tokens.is_expired(buffer_seconds=config.TOKEN_REFRESH_BUFFER_SECONDS):
        print("Session expired - will refresh automatically.\n")
    else:
        print("✓ Already logged in.\n")

    try:
        client = SoundCloudClient()
        me = User.from_dict(client.get("/me").json())
        print(f"✓ Logged in as: {me.username}\n")
        user_loop(client)
    except KeyboardInterrupt:
        print("\nBye.")
    except SoundCloudAPIError as exc:
        print(f"\nUnexpected API error: {exc}", file=sys.stderr)
        sys.exit(1)

    print("\nBye.")
