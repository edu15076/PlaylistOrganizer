from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

from playlist_organizer.models import (
    Container, ContainersManager, Track, TracksManager
)
from playlist_organizer.parser import BASE_DATA_KEY, ContainerParser, TrackParser


__all__ = (
    "Playlist",
    "Reader",
    "ServiceReader",
)


@dataclass
class Playlist:
    name: str
    tracks: list[Track]
    folder: str | None = None
    unavailable: int = 0  # Items that the service has but doesn't give


class Reader(ABC):
    _track_parser: TrackParser

    def __init__(self, source: str):
        self._source = source

    @abstractmethod
    def tracks(self) -> TracksManager:
        pass

    def playlists(self, accepts: Callable[[str], bool]) -> Iterable[Playlist]:
        """As they are, only the ones whose name is accepted"""
        return ()

    def _parse_track(self, raw_track: dict) -> Track:
        return Track(self._track_parser.parse(raw_track), self._source)


class ServiceReader(Reader, ABC):
    """Tracks come from the playlists that have `process=True` in the description"""
    _container_parser: ContainerParser

    @abstractmethod
    def _raw_containers(self) -> Iterable[dict]:
        pass

    @abstractmethod
    def _raw_tracks(self, container_id: str) -> Iterable[dict]:
        pass

    def containers(self) -> ContainersManager:
        return ContainersManager(
            container for container, _ in self._parsed_containers()
        )

    def tracks(self) -> TracksManager:
        return TracksManager.merged(
            self._parse_track(raw_track | {BASE_DATA_KEY: raw_container})
            for container, raw_container in self._parsed_containers()
            if container.metadata.item__process
            for raw_track in self._raw_tracks(container.id)
        )

    def playlists(self, accepts: Callable[[str], bool]) -> Iterator[Playlist]:
        for container, raw_container in self._parsed_containers():
            if not accepts(container.name):
                continue
            tracks = [
                self._parse_track(raw_track | {BASE_DATA_KEY: raw_container})
                for raw_track in self._raw_tracks(container.id)
            ]
            yield Playlist(container.name, tracks, unavailable=max(
                0, self._items_count(raw_container) - len(tracks)))

    @staticmethod
    def _items_count(raw_container: dict) -> int:
        """How many items the service says that the playlist has, if it does"""
        return 0

    def _parsed_containers(self) -> Iterable[tuple[Container, dict]]:
        for raw_container in self._raw_containers():
            yield (
                Container(self._container_parser.parse(raw_container)),
                raw_container,
            )
