from collections.abc import Iterable

from playlist_organizer.index.abstract import Index, Path
from playlist_organizer.models import Track
from playlist_organizer.views import GenreView, PureGenreView, View


__all__ = (
    "GenreIndex",
)


class GenreIndex(Index):
    """
    Genre/Subgenre/..., as deep as the tags of the track are.
    When each group stands on its own the name is only Genre/Subgenre, so a subgenre
    that is inside many others is a single group.
    """
    name = "genre"

    def __init__(self, has_pure: bool = True):
        """`has_pure` also groups the tracks that have no other genre"""
        self._has_pure = has_pure

    def views(self, tracks: Iterable[Track]) -> list[View]:
        genre_views = self._create_views(GenreView, tracks, self._genres)
        if not self._has_pure:
            return genre_views
        genre_sizes = {view.path: len(view.tracks) for view in genre_views}
        return genre_views + [
            view for view in self._create_views(
                PureGenreView, tracks, self._pure_genres)
            # Otherwise it would be the same as the genre itself
            if len(view.tracks) < genre_sizes[view.path]
        ]

    def nested_views(self, tracks: Iterable[Track]) -> list[View]:
        return self._create_views(GenreView, tracks, self._deepest_genres)

    @staticmethod
    def _short(paths: list[Path]) -> list[Path]:
        return list(dict.fromkeys(
            path if len(path) == 1 else (path[0], path[-1]) for path in paths))

    @classmethod
    def _genres(cls, track: Track) -> list[Path]:
        return cls._short(track.metadata.item__tags.data.paths())

    @staticmethod
    def _deepest_genres(track: Track) -> list[Path]:
        return track.metadata.item__tags.data.paths(leaves_only=True)

    @classmethod
    def _pure_genres(cls, track: Track) -> list[Path]:
        genres = cls._short(cls._deepest_genres(track))
        return genres if len(genres) == 1 else []
