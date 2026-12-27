import re
from collections.abc import Iterator, Mapping
from dataclasses import fields

from playlist_organizer.index import AllIndex, FolderIndex, GenreIndex
from playlist_organizer.naming import Naming


VERSION = 1
INDEXES = (AllIndex.name, FolderIndex.name, GenreIndex.name)
ISRC = re.compile(r"[A-Z]{2}[A-Z0-9]{3}\d{7}")

type Error = tuple[int, str]  # Line and message


class Validator:
    """Finds every problem of the file, with the line where each one is"""
    _root_keys = {
        "version", "partial", "organization", "playlists", "tracks", "missing"}
    _organization_keys = {"folders", "indexes", "names", "genres", "playlists"}
    _folder_keys = {"index", "only"}
    _playlist_keys = {"name", "folder", "tracks"}
    _texts = ("title", "artist", "album")
    _track_keys = {*_texts, "album_artist", "isrc", "date", "disc", "number",
                   "complete", "genres", "ids"}
    _date = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?")

    def __init__(self, data: Mapping):
        self._data = data

    def errors(self) -> Iterator[Error]:
        if not isinstance(self._data, Mapping):
            yield 1, "the file must have 'version', 'organization' and 'tracks'"
            return
        yield from self._unknown_keys(self._data, self._root_keys)
        if self._data.get("version") != VERSION:
            yield self._line(self._data, "version"), f"'version' must be {VERSION}"
        yield from self._type(self._data, "partial", bool, "true or false")

        tracks = yield from self._mapping(self._data, "tracks")
        for key, track in tracks.items():
            yield from self._track(tracks, key, track)

        organization = yield from self._mapping(self._data, "organization")
        yield from self._organization(organization)
        for parent in (self._data, organization):
            yield from self._playlists(parent, tracks)

        missing = yield from self._mapping(self._data, "missing")
        for service in missing:
            yield from self._list(missing, service)

    def _organization(self, organization: Mapping) -> Iterator[Error]:
        yield from self._unknown_keys(organization, self._organization_keys)

        folders = yield from self._mapping(organization, "folders")
        for name in folders:
            rule = yield from self._mapping(folders, name)
            yield from self._unknown_keys(rule, self._folder_keys)
            if rule.get("index") not in INDEXES:
                yield (self._line(rule, "index", self._line(folders, name)),
                       f"'index' of {name} must be {' or '.join(INDEXES)}")
            yield from self._list(rule, "only")

        yield from self._list(organization, "indexes")
        for index in self._items(organization, "indexes"):
            if index not in INDEXES:
                yield (self._line(organization, "indexes"),
                       f"unknown index '{index}', use {' or '.join(INDEXES)}")

        names = yield from self._mapping(organization, "names")
        allowed = {field.name for field in fields(Naming)}
        yield from self._unknown_keys(names, allowed)
        for name in names.keys() & allowed:
            error = ("it must be a text" if not isinstance(names[name], str)
                     else Naming.error_in(name, names[name]))
            if error:
                yield self._line(names, name), f"'{name}': {error}"

        yield from self._genres(organization, "genres")

    def _genres(self, parent: Mapping, key: str) -> Iterator[Error]:
        children = yield from self._mapping(parent, key)
        for genre in children:
            if not isinstance(genre, str):
                yield self._line(children, genre), f"put the genre {genre} in quotes"
            else:
                yield from self._genres(children, genre)

    def _playlists(self, parent: Mapping, tracks: Mapping) -> Iterator[Error]:
        yield from self._list(parent, "playlists", items=Mapping)
        playlists = self._items(parent, "playlists")
        for position, playlist in enumerate(playlists):
            if not isinstance(playlist, Mapping):
                continue
            line = self._line(playlists, position)
            yield from self._unknown_keys(playlist, self._playlist_keys)
            yield from self._text(playlist, "name", line, "the playlist")
            if "folder" in playlist:
                yield from self._text(playlist, "folder", line, "the playlist")
            yield from self._list(playlist, "tracks")
            keys = self._items(playlist, "tracks")
            for index, key in enumerate(keys):
                if key not in tracks:
                    yield (self._line(keys, index),
                           f"the track {key} isn't in 'tracks'")

    def _track(self, tracks: Mapping, key: str, track) -> Iterator[Error]:
        line = self._line(tracks, key)
        if not isinstance(track, Mapping):
            yield line, f"the track {key} must have 'title', 'artist' and 'album'"
            return
        yield from self._unknown_keys(track, self._track_keys)
        for name in self._texts:
            yield from self._text(track, name, line, f"the track {key}")
        for name in ("album_artist", "isrc"):
            if name in track:
                yield from self._text(track, name, line, f"the track {key}")
        for name in ("disc", "number"):
            yield from self._type(track, name, int, "a number")
        yield from self._type(track, "complete", bool, "true or false")
        if "date" in track and not self._date.fullmatch(str(track["date"])):
            yield self._line(track, "date"), "'date' must be as in 1991 or 1991-10-22"
        yield from self._list(track, "genres")
        ids = yield from self._mapping(track, "ids")
        for service in ids:
            yield from self._text(ids, service, line, "'ids'")

    def _unknown_keys(self, data: Mapping, known: set[str]) -> Iterator[Error]:
        for key in data:
            if key not in known:
                yield (self._line(data, key),
                       f"unknown key '{key}', use {', '.join(sorted(known))}")

    def _mapping(self, parent: Mapping, key: str):
        """Yields the errors and returns the value, that may be empty"""
        value = parent.get(key)
        if value is not None and not isinstance(value, Mapping):
            yield self._line(parent, key), f"'{key}' must have 'name: value' lines"
            return {}
        return value or {}

    def _list(self, parent: Mapping, key: str, items: type = str) -> Iterator[Error]:
        value = parent.get(key)
        if value is None:
            return
        if not isinstance(value, list):
            yield self._line(parent, key), f"'{key}' must be a list"
            return
        for position, item in enumerate(value):
            if not isinstance(item, items):
                yield (self._line(value, position),
                       f"put {item} in quotes" if items is str
                       else f"each item of '{key}' must have 'name' and 'tracks'")

    @staticmethod
    def _items(parent: Mapping, key: str) -> list:
        value = parent.get(key)
        return value if isinstance(value, list) else []

    def _text(
            self, data: Mapping, key: str, line: int, owner: str) -> Iterator[Error]:
        value = data.get(key)
        if value is None or value == "":
            yield self._line(data, key, line), f"'{key}' is missing in {owner}"
        elif isinstance(value, bool) or not isinstance(value, (str, int)):
            # YAML reads 1.10 as the number 1.1
            yield self._line(data, key, line), f"put '{key}' in quotes"

    def _type(
            self, data: Mapping, key: str, expected: type, name: str
    ) -> Iterator[Error]:
        value = data.get(key)
        if value is not None and (
                not isinstance(value, expected)
                or expected is int and isinstance(value, bool)):
            yield self._line(data, key), f"'{key}' must be {name}"

    @staticmethod
    def _line(data, key, default: int = 1) -> int:
        """The YAML library keeps the positions, that start in 0"""
        positions = getattr(getattr(data, "lc", None), "data", None) or {}
        return positions[key][0] + 1 if key in positions else default
