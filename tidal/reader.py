from collections.abc import Iterator
from functools import cache

from playlist_organizer.reader import ServiceReader
from tidal.client import TidalClient
from tidal.document import Document
from tidal.parser import TidalPlaylistParser, TidalTrackParser


class TidalReader(ServiceReader):
    _container_parser = TidalPlaylistParser()
    _track_parser = TidalTrackParser()

    def __init__(self, source: str, client: TidalClient):
        super().__init__(source)
        self._client = client
        self._album_positions = cache(self._get_album_positions)

    def _raw_containers(self) -> Iterator[dict]:
        for playlist in self._client.playlists():
            yield {"id": playlist["id"]} | playlist["attributes"]

    def _raw_tracks(self, container_id: str) -> Iterator[dict]:
        ids = [item["id"] for item in self._client.playlist_items(container_id)]
        tracks = {
            track["id"]: self._join(document, track)
            for document in map(Document, self._client.tracks(list(dict.fromkeys(ids))))
            for track in document.data
        }
        # They don't come in the order of the playlist
        yield from (tracks[id] for id in ids if id in tracks)

    @staticmethod
    def _items_count(raw_container: dict) -> int:
        return raw_container.get("numberOfItems", 0)

    def _join(self, document: Document, track: dict) -> dict:
        album = next(iter(document.related(track, "albums")), None)
        return {
            "id": track["id"],
            "attributes": track["attributes"],
            "artists": document.related(track, "artists"),
            "album": album or {},
            "album_artists": document.related(album, "artists") if album else [],
            "position":
                self._album_positions(album["id"]).get(track["id"], {})
                if album else {},
        }

    def _get_album_positions(self, album_id: str) -> dict[str, dict]:
        """The disc and track numbers aren't in the track, only in the album items"""
        return {
            item["id"]: item.get("meta", {})
            for item in self._client.album_items(album_id)
        }
