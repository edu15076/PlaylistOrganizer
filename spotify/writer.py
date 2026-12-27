from collections.abc import Iterator
from itertools import batched

import spotipy

from playlist_organizer.models import Container, ContainersManager, Track
from playlist_organizer.writer import ServiceWriter
from spotify.reader import SpotifyReader


class SpotifyWriter(ServiceWriter):
    _description_limit = 300
    _has_folders = False
    _batch_size = 100

    def __init__(self, target: str, client: spotipy.Spotify, reader: SpotifyReader):
        super().__init__(target)
        self._client = client
        self._reader = reader

    def _containers(self) -> ContainersManager:
        return self._reader.containers()

    def _track_ids(self, container: Container) -> list[str]:
        return [track["id"] for track in self._reader._raw_tracks(container.id)]

    def _find_by_isrc(self, isrcs: list[str]) -> dict[str, dict[str, str]]:
        found = {}
        for isrc in isrcs:
            if tracks := self._search_tracks(f"isrc:{isrc}", limit=10):
                found[isrc] = {
                    track["id"]: track["album"]["name"] for track in tracks}
        return found

    def _search(self, track: Track) -> Iterator[tuple[str, str, str]]:
        for found in self._search_tracks(f"track:{track.name} artist:{track.artist}"):
            yield found["id"], found["name"], found["artists"][0]["name"]

    def _search_tracks(self, query: str, limit: int = 10) -> list[dict]:
        return self._client.search(query, limit=limit, type="track")["tracks"]["items"]

    def _create(self, name: str, description: str) -> str:
        return self._client.current_user_playlist_create(
            name, public=False, description=description)["id"]

    def _change_details(self, container_id: str, name: str, description: str) -> None:
        self._client.playlist_change_details(
            container_id, name=name, description=description)

    def _add(self, container_id: str, track_ids: list[str]) -> None:
        for batch in batched(track_ids, self._batch_size):
            self._client.playlist_add_items(container_id, list(batch))

    def _replace(self, container_id: str, track_ids: list[str]) -> None:
        self._client.playlist_replace_items(
            container_id, track_ids[:self._batch_size])
        self._add(container_id, track_ids[self._batch_size:])
