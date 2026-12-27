from collections import Counter, defaultdict
from collections.abc import Iterator
from functools import cached_property
from pathlib import Path

from tinytag import TinyTag

from local.hierarchy import GenreHierarchy
from local.parser import LocalTrackParser
from playlist_organizer.models import TracksManager
from playlist_organizer.reader import Reader


class LocalReader(Reader):
    """Only reads the files, their tags are never changed"""
    _track_parser = LocalTrackParser()
    _extensions = {".flac", ".m4a", ".mp3", ".ogg", ".opus"}
    # The names of tinytag, and the ones of the parser
    _keys = {
        "title": "title",
        "artist": "artist",
        "albumartist": "albumartist",
        "album": "album",
        "year": "date",
        "disc": "discnumber",
        "track": "tracknumber",
        "track_total": "tracktotal",
        "genre": "genre",
        "isrc": "isrc",
    }

    def __init__(self, source: str, library: Path, hierarchy: GenreHierarchy):
        super().__init__(source)
        self._library = library
        self._hierarchy = hierarchy

    def tracks(self) -> TracksManager:
        return self._tracks

    @cached_property
    def _tracks(self) -> TracksManager:
        if not self._library.is_dir():
            raise NotADirectoryError(self._library)

        tags = dict(self._read_tags())
        complete_albums = self._complete_albums(tags.values())
        return TracksManager(
            self._parse_track({
                "path": str(path),
                "tags": file_tags,
                "genres": str(self._hierarchy.tag_tree(file_tags.get("genre", []))),
                "complete": self._album_key(file_tags) in complete_albums,
            })
            for path, file_tags in tags.items()
        )

    def _read_tags(self) -> Iterator[tuple[Path, dict[str, list[str]]]]:
        for path in sorted(self._library.rglob("*")):
            if path.suffix.lower() not in self._extensions:
                continue
            tags = TinyTag.get(path, duration=False).as_dict()
            yield path, {
                key: [str(value) for value in self._as_list(tags[name])]
                for name, key in self._keys.items() if name in tags
            }

    @staticmethod
    def _as_list(value) -> list:
        return value if isinstance(value, list) else [value]

    @staticmethod
    def _album_key(tags: dict) -> tuple:
        return tuple(tags.get("albumartist", ())), tuple(tags.get("album", ()))

    @classmethod
    def _complete_albums(cls, all_tags) -> set[tuple]:
        """
        Compares the number of files with the total that they declare. Without it, the
        album is taken as complete.
        """
        files = Counter()
        totals = defaultdict(int)
        for tags in all_tags:
            album = cls._album_key(tags)
            files[album] += 1
            totals[album] = max(totals[album], cls._declared_total(tags))
        return {album for album in files if files[album] >= totals[album]}

    @staticmethod
    def _declared_total(tags: dict) -> int:
        total = tags.get("tracktotal", [""])[0]
        return int(total) if total.isdecimal() else 0
