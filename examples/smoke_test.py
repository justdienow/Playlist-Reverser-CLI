"""
smoke_test.py - manual API explorer demonstrating auth, search, resolve, and pagination.

Run from the project root with:
    py examples/smoke_test.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from playlist_reverser import SoundCloudClient, Track, User


def main():
    client = SoundCloudClient()

    # --- Who am I? ---
    me = User.from_dict(client.get("/me").json())
    print(f"\n✓ Logged in as: {me.username} (id={me.id})")

    # --- Search tracks ---
    print("\nSearching for 'lofi hip hop' (first 5 playable tracks)...")
    raw_tracks = client.get("/tracks", params={"q": "lofi hip hop", "access": "playable", "limit": 5}).json()
    for t in raw_tracks:
        track = Track.from_dict(t)
        print(f"  [{track.id}] {track.title} - {track.user.username if track.user else '?'}")

    # --- Resolve a URL ---
    url = "https://soundcloud.com/forss/flickermood"
    print(f"\nResolving {url} ...")
    resolved = Track.from_dict(client.get("/resolve", params={"url": url}).json())
    print(f"  Title : {resolved.title}")
    print(f"  Plays : {resolved.playback_count}")

    # --- Paginate your own tracks (first 10) ---
    # print("\nYour first 10 tracks (via paginator):")
    # count = 0
    # for raw in client.paginate("/me/tracks", {"limit": 10}):
    #     track = Track.from_dict(raw)
    #     print(f"  {track.title}")
    #     count += 1
    #     if count >= 10:
    #         break

    # --- Paginate another user's tracks (first 10) ---
    forss = User.from_dict(client.get("/resolve", params={"url": "https://soundcloud.com/forss"}).json())
    print(f"\nFirst 10 tracks by {forss.username} (via paginator):")
    count = 0
    for raw in client.paginate(f"/users/{forss.id}/tracks", {"limit": 10}):
        track = Track.from_dict(raw)
        print(f"  {track.title}")
        count += 1
        if count >= 10:
            break


if __name__ == "__main__":
    main()
