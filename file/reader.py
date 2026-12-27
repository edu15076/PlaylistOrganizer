from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from functools import cached_property

from file.document import Document
from file.parser import FileTrackParser
from local.hierarchy import GenreHierarchy
from playlist_organizer.models import Track, TracksManager
from playlist_organizer.parser.abstract_parsers.tag_tree import TagTree
from playlist_organizer.reader import Playlist, Reader


class FileReader(Reader):
    _track_parser = FileTrackParser()

    def __init__(self, source: str, document: Document, hierarchy: GenreHierarchy):
        super().__init__(source)
        self._document = document
        self._hierarchy = hierarchy

    def tracks(self) -> TracksManager:
        return self._tracks

    def playlists(self, accepts: Callable[[str], bool]) -> Iterator[Playlist]:
        tracks = {track.id: track for track in self._tracks}
        for playlist in self._document.playlists:
            if accepts(name := str(playlist["name"])):
                yield Playlist(
                    name, [tracks[key] for key in playlist.get("tracks") or ()],
                    playlist.get("folder"))

    @cached_property
    def _tracks(self) -> TracksManager:
        return TracksManager(
            Track(self._track_parser.parse(raw_track), self._source, ids)
            for raw_track, ids in self._raw_tracks())

    def _raw_tracks(self) -> Iterator[tuple[dict, dict[str, str]]]:
        positions = Counter()
        for key, track, isrc in self._document.raw_tracks():
            album = track.get("album_artist", track["artist"]), track["album"]
            positions[album] += 1
            raw_track = {
                "id": key,
                "title": str(track["title"]),
                "artist": str(track["artist"]),
                "album_artist": str(album[0]),
                "album": str(track["album"]),
                "date": str(track.get("date", "")),
                "disc": str(track.get("disc", 1)),
                # Without the number, the order of the file is used
                "number": str(track.get("number", positions[album])),
                "complete": track.get("complete", True),
                "genres": str(self._tag_tree(track)),
            }
            if isrc:
                raw_track["isrc"] = isrc
            ids = {service: str(id) for service, id in (track.get("ids") or {}).items()}
            yield raw_track, ids

    def _tag_tree(self, track: Mapping) -> TagTree:
        """A genre may have its whole path, as in Metal/Death Metal"""
        genres = track.get("genres") or []
        paths = [tuple(filter(None, genre.split("/"))) for genre in genres
                 if "/" in genre]
        names = [genre for genre in genres if "/" not in genre]
        return self._hierarchy.tag_tree(names) | TagTree.from_paths(paths)
