from collections.abc import Iterator

import spotipy

from playlist_organizer.reader import ServiceReader
from spotify.parser import SpotifyPlaylistParser, SpotifyTrackParser


class SpotifyReader(ServiceReader):
    _container_parser = SpotifyPlaylistParser()
    _track_parser = SpotifyTrackParser()

    def __init__(self, source: str, client: spotipy.Spotify):
        super().__init__(source)
        self._client = client

    def _raw_containers(self) -> Iterator[dict]:
        return self._all_pages(self._client.current_user_playlists(limit=50))

    def _raw_tracks(self, container_id: str) -> Iterator[dict]:
        page = self._client.playlist_items(
            container_id, limit=50, additional_types=("track",))
        for item in self._all_pages(page):
            # The key changed from "track" to "item" in February 2026
            track = item.get("item") or item.get("track")
            # Local files have no id and can't be written in other playlists
            if track and track.get("id") and track.get("type", "track") == "track":
                yield track

    @staticmethod
    def _items_count(raw_container: dict) -> int:
        # The key also changed from "tracks" to "items"
        items = raw_container.get("items") or raw_container.get("tracks") or {}
        return items.get("total", 0)

    def _all_pages(self, page: dict | None) -> Iterator[dict]:
        while page:
            yield from filter(None, page["items"])
            page = self._client.next(page) if page.get("next") else None
