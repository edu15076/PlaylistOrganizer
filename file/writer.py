from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping

from ruamel.yaml.comments import CommentedMap, CommentedSeq

from file.document import Document
from file.rules import index_of
from file.validation import ISRC
from local.hierarchy import GenreHierarchy
from playlist_organizer.models import Track, TracksManager
from playlist_organizer.views import ListView, View
from playlist_organizer.writer import (
    ServiceWriter, WriteResult, Writer, read_versions
)


class KnownTracks:
    """Finds the key of a track that is already in the file"""

    def __init__(self):
        self._by_isrc: dict[tuple[str, str], str] = {}
        self._by_name = defaultdict(list)

    def add(self, key: str, isrc: str | None, artist: str, album: str, title: str,
            disc: int, number: int | None) -> None:
        if isrc:
            self._by_isrc.setdefault((isrc.upper(), self._clean(album)), key)
        self._by_name[self._name(artist, album, title)].append(
            (key, bool(isrc), disc, number))

    def find(self, isrc: str | None, artist: str, album: str, title: str,
             disc: int, number: int | None) -> str | None:
        """The same recording is another track when it is in another album"""
        if key := isrc and self._by_isrc.get((isrc.upper(), self._clean(album))):
            return key
        for key, has_isrc, *position in self._by_name[self._name(artist, album, title)]:
            if isrc and has_isrc:
                continue  # They are different recordings
            if None in (number, position[1]) or position == [disc, number]:
                return key
        return None

    @classmethod
    def _name(cls, *texts: str) -> tuple[str, ...]:
        return tuple(map(cls._clean, texts))

    @staticmethod
    def _clean(text: str) -> str:
        # Nothing is left of a name that only has symbols
        return ServiceWriter._normalized(str(text)) or str(text)


class FileWriter(Writer):
    """
    Groups are written as the genres of the tracks and the rule that makes them again.
    Playlists are written with their tracks. What the user changed in the data of a
    track that was already in the file is kept.
    """
    local_sources = {"local"}  # The id is a path, that only is valid in one computer

    def __init__(self, document: Document):
        self._document = document
        self._versions = read_versions()
        self._known = KnownTracks()
        for key, track, isrc in document.raw_tracks():
            self._known.add(
                key, isrc, track.get("album_artist", track["artist"]), track["album"],
                track["title"], track.get("disc", 1), track.get("number"))

    def write(self, views: list[View], dry_run: bool = True) -> Iterator[WriteResult]:
        tracks = TracksManager.merged(
            track for view in views for track in view.tracks)
        self._add_genres(tracks)
        self._hierarchy = GenreHierarchy(
            tree=self._document.organization.get("genres"))
        new_keys = set()
        keys = {}
        for track in tracks:
            keys[track], is_new = self._add_track(track)
            if is_new:
                new_keys.add(keys[track])
        self.matches = keys

        occurrences = Counter()
        for view in views:
            view_keys = [keys[track] for track in view.tracks]
            if isinstance(view, ListView):
                occurrences[view.name] += 1
                yield self._write_playlist(view, view_keys, occurrences[view.name])
            else:
                self._add_index(index_of(view))
                yield WriteResult(
                    view.name, "export", added=len(new_keys.intersection(view_keys)))

        if not dry_run:
            self._document.save()

    # Playlists

    def _write_playlist(
            self, view: ListView, keys: list[str], occurrence: int) -> WriteResult:
        same_name = [playlist for playlist in self._document.playlists
                     if str(playlist["name"]) == view.name]
        if len(same_name) >= occurrence:
            playlist = same_name[occurrence - 1]
            action = "override"
        else:
            playlist = CommentedMap(name=view.name)
            action = "create"
            if self._document.data.get("playlists") is None:
                self._document.data["playlists"] = CommentedSeq()
            self._document.data["playlists"].append(playlist)

        added = len(set(keys) - set(playlist.get("tracks") or ()))
        if view.location:
            playlist.setdefault("folder", view.location)
        if list(playlist.get("tracks") or ()) != keys:
            playlist["tracks"] = self._commented(keys)
        return WriteResult(view.name, action, added=added)

    def _commented(self, keys: list[str]) -> CommentedSeq:
        """The ISRC alone tells nothing to who is editing the file"""
        items = CommentedSeq(keys)
        for position, key in enumerate(keys):
            track = self._document.tracks[key]
            comment = " ".join(f"{track['artist']} - {track['title']}".split())
            items.yaml_add_eol_comment(comment, position)
        return items

    # Organization

    def _add_index(self, index: str) -> None:
        organization = self._document.section("organization")
        folders = organization.get("folders") or {}
        indexes = organization.get("indexes") or []
        if index in indexes or any(
                rule["index"] == index for rule in folders.values()):
            return
        organization["indexes"] = self._in_one_line([*indexes, index])

    def _add_genres(self, tracks: Iterable[Track]) -> None:
        paths = sorted({
            path for track in tracks
            for path in track.metadata.item__tags.data.paths()})
        if not paths:
            return
        tree = self._document.section(
            "genres", self._document.section("organization"))
        for path in paths:
            node = tree
            for position, genre in enumerate(path):
                if genre not in node:
                    node[genre] = None
                if position < len(path) - 1:
                    node = self._document.section(genre, node)

    # Tracks

    def _add_track(self, track: Track) -> tuple[str, bool]:
        metadata = track.metadata
        isrc = (metadata.item__isrc.data or "").upper()
        data = (isrc, track.artist, track.album, track.name,
                metadata.item__disc_number.data or 1,
                metadata.item__track_number.data or None)
        tracks = self._document.section("tracks")
        key = self._known.find(*data)
        is_new = key is None
        if is_new:
            key = self._new_key(track, isrc)
            self._known.add(key, *data)
            tracks[key] = self._data(track, isrc if key != isrc else None)
        self.add_ids(tracks[key], self._ids(track))
        return key, is_new

    def _new_key(self, track: Track, isrc: str) -> str:
        name = (f"{isrc} ({track.album})" if isrc
                else f"{track.artist} - {track.album} - {track.name}")
        candidates = [isrc] if ISRC.fullmatch(isrc) else []
        candidates.append(name)
        used = self._document.tracks
        number = 1
        while candidates[0] in used:
            candidates.pop(0)
            if not candidates:
                number += 1
                candidates.append(f"{name} ({number})")
        return candidates[0]

    def _data(self, track: Track, isrc: str | None) -> CommentedMap:
        metadata = track.metadata
        artist = metadata.item__performer.data or track.artist
        data = CommentedMap(
            title=track.name or "Unknown Title", artist=artist, album=track.album)
        if track.artist != artist:
            data["album_artist"] = track.artist
        if isrc:
            data["isrc"] = isrc
        if metadata.item__release_date:
            data["date"] = metadata.item__release_date.data
        if (disc := metadata.item__disc_number.data or 1) != 1:
            data["disc"] = disc
        if number := metadata.item__track_number.data:
            data["number"] = number
        if not metadata.item__complete:
            data["complete"] = False
        if genres := self._genres(track):
            data["genres"] = self._in_one_line(genres)
        return data

    def _genres(self, track: Track) -> list[str]:
        """Only the names, unless that isn't enough to know where they are"""
        tree = track.metadata.item__tags.data
        names = list(dict.fromkeys(path[-1] for path in tree.paths()))
        names.reverse()  # The most specific ones come first
        if set(self._hierarchy.tag_tree(names).paths()) == set(tree.paths()):
            return names
        return ["/".join(path) if len(path) > 1 else path[0]
                for path in tree.paths()]

    def _ids(self, track: Track) -> dict[str, str]:
        ids = {
            service: versions[key] for service, versions in self._versions.items()
            if (key := ServiceWriter.version_key(track)) in versions
        } | track.ids
        if track.source not in self.local_sources:
            ids[track.source] = track.id
        return ids

    @staticmethod
    def add_ids(track: Mapping, ids: Mapping[str, str]) -> None:
        """The ones that are in the file may have been corrected by the user"""
        if not ids:
            return
        if track.get("ids") is None:
            track["ids"] = CommentedMap()
            track["ids"].fa.set_flow_style()
        for service, id in ids.items():
            track["ids"].setdefault(service, id)

    @staticmethod
    def _in_one_line(items: Iterable[str]) -> CommentedSeq:
        items = CommentedSeq(items)
        items.fa.set_flow_style()
        return items
