from collections import defaultdict
from collections.abc import Iterator

from playlist_organizer.models import Container, ContainersManager, Track
from playlist_organizer.writer import ServiceWriter
from tidal.client import TidalClient
from tidal.document import Document
from tidal.reader import TidalReader


class TidalWriter(ServiceWriter):
    _description_limit = 500

    def __init__(self, target: str, client: TidalClient, reader: TidalReader):
        super().__init__(target)
        self._client = client
        self._reader = reader

    def _containers(self) -> ContainersManager:
        return self._reader.containers()

    def _track_ids(self, container: Container) -> list[str]:
        return [item["id"] for item in self._client.playlist_items(container.id)]

    def _find_by_isrc(self, isrcs: list[str]) -> dict[str, dict[str, str]]:
        found = defaultdict(dict)
        for document in map(Document, self._client.tracks_by_isrc(isrcs)):
            for track in document.data:
                album = next(iter(document.related(track, "albums")), None)
                found[track["attributes"]["isrc"].upper()][track["id"]] = (
                    album["attributes"]["title"] if album else "")
        return found

    def _search(self, track: Track) -> Iterator[tuple[str, str, str]]:
        document = Document(self._client.search_tracks(f"{track.artist} {track.name}"))
        # The search result is a single resource, but it comes inside a list
        results = document.data if isinstance(document.data, list) else [document.data]
        for result in results:
            for found in document.related(result, "tracks"):
                for artist in document.related(found, "artists")[:1]:
                    yield (
                        found["id"],
                        found["attributes"]["title"],
                        artist["attributes"]["name"],
                    )

    def _create(self, name: str, description: str) -> str:
        return self._client.create_playlist(name, description)

    def _change_details(self, container_id: str, name: str, description: str) -> None:
        self._client.change_details(container_id, name, description)

    def _add(self, container_id: str, track_ids: list[str]) -> None:
        self._client.add_tracks(container_id, track_ids)

    def _replace(self, container_id: str, track_ids: list[str]) -> None:
        # Removes at the end, so a failure in the middle never loses tracks
        old_items = list(self._client.playlist_items(container_id))
        self._add(container_id, track_ids)
        self._client.remove_items(container_id, old_items)
