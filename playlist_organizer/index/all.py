from collections.abc import Iterable

from playlist_organizer.index.abstract import Index
from playlist_organizer.models import Track
from playlist_organizer.views import AllView, View


__all__ = (
    "AllIndex",
)


class AllIndex(Index):
    """A single group with all the tracks"""
    name = "all"

    def views(self, tracks: Iterable[Track]) -> list[View]:
        return self._create_views(AllView, tracks, lambda track: [(AllView.title,)])

    def nested_views(self, tracks: Iterable[Track]) -> list[View]:
        return self.views(tracks)
