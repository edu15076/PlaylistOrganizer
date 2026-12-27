import os
from pathlib import Path

import environ


BASE_DIR = Path(__file__).resolve().parent.parent
VERSIONS_PATH = BASE_DIR / "versions.json"
env = environ.Env()
env.read_env(os.path.join(BASE_DIR, ".env"))

# The genres tree, by default from the MusicBee installed in this user
MUSICBEE_GENRES = Path(env("MUSICBEE_GENRES", default=os.path.join(
    os.environ.get("APPDATA", ""), "MusicBee", "TagHierarchyTemplates", "Genres.txt")))

# Playlists such as "Metal/Doom Metal (Pure)", with the tracks that have no other genre
PURE_GENRES = env.bool("PURE_GENRES", default=True)

# Control data written in the created containers
PARSED_ALBUM_ACTION = env("PARSED_ALBUM_ACTION", default="override")
PARSED_ALBUM_PROCESS = env.bool("PARSED_ALBUM_PROCESS", default=True)
PARSED_ALBUM_OVERRIDE_METADATA = env.bool(
    "PARSED_ALBUM_OVERRIDE_METADATA", default=False)

PARSED_PLAYLIST_ACTION = env("PARSED_PLAYLIST_ACTION", default="override")
PARSED_PLAYLIST_PROCESS = env.bool("PARSED_PLAYLIST_PROCESS", default=True)
PARSED_PLAYLIST_OVERRIDE_METADATA = env.bool(
    "PARSED_PLAYLIST_OVERRIDE_METADATA", default=False)
