from collections.abc import Callable, Iterator
from functools import cached_property

from playlist_organizer.adapter import Adapter
from playlist_organizer.index import PlaylistIndex
from playlist_organizer.index.abstract import Index
from playlist_organizer.models import TracksManager
from playlist_organizer.views import ListView, View
from playlist_organizer.writer import WriteResult


class Organizer:
    """Classifies the tracks of an adapter and writes the result in another one"""

    def __init__(self, source: Adapter, target: Adapter = None):
        self._source = source
        self._target = target or source

    @cached_property
    def tracks(self) -> TracksManager:
        return self._source.tracks()

    def views(
            self,
            *indexes: Index | PlaylistIndex,
            only: Callable[[str], bool] = lambda name: True
    ) -> list[View]:
        groups = self._source.select(
            view for index in indexes if not isinstance(index, PlaylistIndex)
            for view in self._target.views(index, self.tracks)
        )
        for view in groups:
            view.is_partial = self._source.is_partial
        groups = [view for view in groups if only(view.name)]

        playlists = []
        if any(isinstance(index, PlaylistIndex) for index in indexes):
            playlists = self._source.playlists(only)
            self._assure_unique_names(groups, playlists)
        return groups + playlists

    @staticmethod
    def _assure_unique_names(groups: list[View], playlists: list[ListView]) -> None:
        """Otherwise one of them would replace the other in the target"""
        used = {(view.location, view.name) for view in groups}
        for playlist in playlists:
            name, number = playlist.name, 1
            while (playlist.location, playlist.name) in used:
                number += 1
                playlist.path = f"{name} ({number})",
            used.add((playlist.location, playlist.name))

    def organize(
            self,
            *indexes: Index | PlaylistIndex,
            dry_run: bool = True,
            only: Callable[[str], bool] = lambda name: True
    ) -> Iterator[WriteResult]:
        views = self.views(*indexes, only=only)
        missing = {}
        # The writer comes first, so it is resumed after the last view
        for result, view in zip(self._target.write(views, dry_run), views):
            result.notes = view.notes + result.notes
            missing |= dict.fromkeys(result.missing)
            yield result
        if not dry_run:
            self._source.remember(
                self._target.name, self._target.writer.matches, missing)
