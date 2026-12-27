from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Iterator
from functools import cached_property

from playlist_organizer.index.abstract import Index
from playlist_organizer.models import Track, TracksManager
from playlist_organizer.reader import Reader
from playlist_organizer.views import ListView, View
from playlist_organizer.writer import WriteResult, Writer


__all__ = (
    "Adapter",
)


class Adapter(ABC):
    """
    All that is needed to support a new place: how to read and how to write.
    The reader and the writer are only created when used, so a source doesn't need
    the configuration of a target and vice versa.
    """
    name: str
    is_partial: bool = False  # When its tracks are only a part of the groups
    default_indexes: tuple[str, ...] = ("folder", "genre")
    _is_nested: bool = False

    @abstractmethod
    def _create_reader(self) -> Reader:
        pass

    @abstractmethod
    def _create_writer(self) -> Writer:
        pass

    @cached_property
    def reader(self) -> Reader:
        return self._create_reader()

    @cached_property
    def writer(self) -> Writer:
        return self._create_writer()

    def tracks(self) -> TracksManager:
        return self.reader.tracks()

    def views(self, index: Index, tracks: TracksManager) -> list[View]:
        return index.nested_views(tracks) if self._is_nested else index.views(tracks)

    def playlists(self, accepts: Callable[[str], bool]) -> list[ListView]:
        views = []
        for playlist in self.reader.playlists(accepts):
            view = ListView(playlist.name, playlist.tracks, playlist.folder)
            if playlist.unavailable:
                view.notes.append(
                    f"{playlist.unavailable} items aren't available in {self.name}")
            views.append(view)
        return views

    def select(self, views: Iterable[View]) -> list[View]:
        """A source may choose what is made with its tracks"""
        return list(views)

    def write(self, views: list[View], dry_run: bool = True) -> Iterator[WriteResult]:
        return self.writer.write(views, dry_run)

    def remember(
            self, target: str, matches: dict[Track, str], missing: Iterable[Track]
    ) -> None:
        """Called after its tracks are written, with their ids in the target"""
        pass
