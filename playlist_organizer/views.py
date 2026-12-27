from abc import ABC, abstractmethod
from collections.abc import Iterable
from functools import cached_property

from playlist_organizer.metadata.metadata import (
    ParsedAlbumMetadata, ParsedListMetadata, ParsedMetadata, ParsedPlaylistMetadata
)
from playlist_organizer.models import Track, TracksManager
from playlist_organizer.naming import Naming


class View(ABC):
    """
    A group of tracks made by an index. It doesn't know where it will be written,
    services use its `name` and the computer uses the `folder` of each track.
    """
    category: str
    _metadata_class: type[ParsedMetadata] = ParsedPlaylistMetadata

    def __init__(self, path: tuple[str, ...], tracks: Iterable[Track]):
        self.path = path
        self.tracks = TracksManager(self._ordered(tracks))
        self.metadata = self._create_metadata()

        # Chosen by the source of the tracks
        self.naming = Naming()
        self.location: str | None = None  # The folder where it is, as in "Rock/Genres"
        self.is_partial = False  # There may be other tracks besides these
        self.notes: list[str] = []

    @staticmethod
    def _ordered(tracks: Iterable[Track]) -> Iterable[Track]:
        return sorted(tracks)

    def _create_metadata(self) -> ParsedMetadata:
        return self._metadata_class.from_tracks(self.tracks.common_metadata)

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def folder(self, track: Track) -> tuple[str, ...]:
        pass

    @cached_property
    def _albums_with_many_discs(self) -> set[tuple[str, ...]]:
        return {
            track.album_path for track in self.tracks
            if track.metadata.item__disc_number.data > 1
        }

    def _disc_folder(self, track: Track) -> tuple[str, ...]:
        if track.album_path not in self._albums_with_many_discs:
            return ()
        return f"CD {track.metadata.item__disc_number.data}",

    def _album_folder(self, track: Track) -> tuple[str, ...]:
        return self.naming.album_parts(track.album_path) + self._disc_folder(track)

    def __repr__(self):
        return f"{self.__class__.__name__}({self.name}, tracks={len(self.tracks)})"


class ArtistView(View):
    category = "Artists"

    @property
    def name(self) -> str:
        return "/".join(self.naming.artist_parts(self.path))

    def folder(self, track: Track) -> tuple[str, ...]:
        return self._album_folder(track)


class AlbumView(View):
    category = "Artists"
    _metadata_class = ParsedAlbumMetadata

    @property
    def name(self) -> str:
        return "/".join(self.naming.album_parts(self.path)) + (
            "" if self.metadata.item__complete else self.naming.incomplete)

    def folder(self, track: Track) -> tuple[str, ...]:
        return self.naming.album_parts(self.path) + self._disc_folder(track)


class GenreView(View):
    category = "Genres"

    @property
    def name(self) -> str:
        return "/".join(self._name_parts)

    @property
    def _name_parts(self) -> tuple[str, ...]:
        # The computer uses all the levels, that never come to the services
        return (self.path if len(self.path) > 2
                else self.naming.genre_parts(self.path))

    def folder(self, track: Track) -> tuple[str, ...]:
        return self._name_parts + self._album_folder(track)


class PureGenreView(GenreView):
    """Only the tracks that have no other genre"""

    @property
    def name(self) -> str:
        return super().name + self.naming.pure


class AllView(View):
    """All the tracks together"""
    category = "Playlists"
    title = "All in One Place"

    @property
    def name(self) -> str:
        return self.title

    def folder(self, track: Track) -> tuple[str, ...]:
        return (self.title,) + self._album_folder(track)


class ListView(View):
    """A playlist copied as it is, with its own order"""
    category = "Playlists"
    _metadata_class = ParsedListMetadata

    def __init__(self, name: str, tracks: Iterable[Track], location: str = None):
        super().__init__((name,), tracks)
        self.location = location

    @staticmethod
    def _ordered(tracks: Iterable[Track]) -> Iterable[Track]:
        return tracks

    def _create_metadata(self) -> ParsedMetadata:
        return self._metadata_class.default()

    @property
    def name(self) -> str:
        return self.path[0]

    def folder(self, track: Track) -> tuple[str, ...]:
        return tuple(filter(None, self.name.split("/"))) + self._album_folder(track)
