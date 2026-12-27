from collections.abc import Iterable

from playlist_organizer.index.abstract import Index
from playlist_organizer.models import Track
from playlist_organizer.views import AlbumView, ArtistView, View


__all__ = (
    "FolderIndex",
)


class FolderIndex(Index):
    """Artist/(Year) Album"""
    name = "folder"

    def views(self, tracks: Iterable[Track]) -> list[View]:
        return (
            self._create_views(ArtistView, tracks, lambda track: [(track.artist,)])
            + self.nested_views(tracks)
        )

    def nested_views(self, tracks: Iterable[Track]) -> list[View]:
        return self._create_views(AlbumView, tracks, lambda track: [track.album_path])
