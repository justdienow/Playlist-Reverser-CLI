# Playlist Reverser (CLI)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Built with Claude Code](https://img.shields.io/badge/Built%20with-Claude%20Code-blueviolet)](https://claude.ai/claude-code)

> This project was developed entirely with [Claude Code](https://claude.ai/claude-code).

Take any public SoundCloud playlist, flip the track order, and save it as a private playlist on your own account - all from a simple menu in your terminal.

This was developed as there's no way to play a playlist in reverse order using the mobile or web app.

---

## What it does

1. You log in with your SoundCloud account (just once - it remembers you after that)
2. You type in any SoundCloud username
3. You browse their playlists using the arrow keys and pick one
4. The app creates a reversed copy of that playlist on your account, named `REV-{original name}`

---

## Before you start

You need two things installed on your computer:

- **Python 3.11 or later** - download from [python.org](https://www.python.org/downloads/)
- **A SoundCloud developer app** - free to create at [soundcloud.com/you/apps](https://soundcloud.com/you/apps)

When creating your SoundCloud app, add this exact URL as a redirect URI in the app settings:
```
http://localhost:8888/callback
```

---

## Setup (one time only)

**1. Install the required packages**

Open a terminal in the project folder and run:

```
py -m pip install -r requirements.txt
```

**2. Create your credentials file**

Copy the example file:

```
copy .env.example .env
```

Then open `.env` in any text editor and fill in your SoundCloud app details:

```
SC_CLIENT_ID=paste_your_client_id_here
SC_CLIENT_SECRET=paste_your_client_secret_here
SC_REDIRECT_URI=http://localhost:8888/callback
```

You can find your Client ID and Client Secret on your app's page at [soundcloud.com/you/apps](https://soundcloud.com/you/apps).

> **Keep `.env` private.** It contains your credentials and should never be shared or uploaded anywhere.

---

## Running the app

```
py main.py
```

**First run:** your browser will open and ask you to log in to SoundCloud and approve access. This only happens once - your login is saved for future runs.

**After that:** the app starts immediately showing your login status.

---

## Full walkthrough

### Step 1 - Startup

```
=== Playlist Reverser ===

✓ Already logged in.
✓ Logged in as: your_username
```

If this is your first run you will see `Not logged in` instead, and a browser window will open automatically for you to approve access.

### Step 2 - Enter a username

```
Enter SoundCloud username: visionrecordings
  Found: VISION
```

Type the part of a SoundCloud URL that comes after `soundcloud.com/`. For example, for `soundcloud.com/visionrecordings` you would type `visionrecordings`. If the username does not exist you will be asked to try again.

### Step 3 - Main menu

```
User : VISION  (https://soundcloud.com/visionrecordings)
  [L] List playlists
  [C] Change user
  [Q] Quit
```

| Key | Action |
|-----|--------|
| `L` | Load and browse the user's public playlists |
| `C` | Go back and enter a different username |
| `Q` | Exit the app |

### Step 4 - Browse playlists

After pressing `L`, a scrollable list appears:

```
  Playlist One  (12 tracks)
  Playlist Two  (34 tracks)
  Playlist Three  (8 tracks)
  ...
  [3/15]  ↑↓ navigate   Enter select   Q back
```

| Key | Action |
|-----|--------|
| `↑` / `↓` | Move the highlight up or down |
| `Enter` | Select the highlighted playlist and reverse it |
| `Q` | Go back to the main menu |

Up to 10 playlists are shown at a time. The counter at the bottom (e.g. `3/15`) shows your position in the full list.

### Step 5 - Reversal

```
  Fetching full track list for 'Playlist Two'...
  Creating 'REV-Playlist Two' (34 tracks)...
  Done! https://soundcloud.com/you/sets/rev-playlist-two
```

The new playlist is saved as **private** to your SoundCloud account. You can find it in your library at the URL shown.

---

## Troubleshooting

**"Not logged in - your browser will open to authenticate"**
This is normal on the first run. Complete the login in the browser window that opens.

**The browser opened but showed a blank page or error**
Make sure `http://localhost:8888/callback` is listed as a redirect URI in your SoundCloud app settings at [soundcloud.com/you/apps](https://soundcloud.com/you/apps).

**"User not found. Check the spelling and try again."**
Use the part of their SoundCloud URL after `soundcloud.com/` - for example, for `soundcloud.com/visionrecordings` the username is `visionrecordings`. No slashes, no `https://`.

**"No playlists found"**
The user may not have any public playlists, or all of their playlists are set to private.

**"Failed to create playlist"**
This usually means your session token has expired. Restart the app and log in again.

**Need to see more detail about what is happening?**
Run the app with the `SC_DEBUG` flag to enable verbose logging:
```
SC_DEBUG=1 py main.py
```

---

## Development

These sections are for contributors or anyone who wants to explore the code.

### Run tests

```
py -m pytest
py -m pytest --cov=playlist_reverser --cov-report=term-missing
```

### Format and lint

```
py -m black playlist_reverser/ tests/
py -m ruff check playlist_reverser/ tests/
```

### Example scripts

`examples/smoke_test.py` demonstrates the underlying API client (search, resolve, paginate) without the interactive menu:

```
py examples/smoke_test.py
```

---

## Links that helped
- https://developers.soundcloud.com/docs/api/guide
- https://github.com/soundcloud/api/issues/288
- https://github.com/soundcloud/api/issues/295
- https://github.com/soundcloud/api/issues/513