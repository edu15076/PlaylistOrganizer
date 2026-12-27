import json
import re
import unicodedata
from abc import ABC, abstractmethod
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import chain

from playlist_organizer.metadata.items import *
from playlist_organizer.models import Container, ContainersManager, Track
from playlist_organizer.parser.description import parse_description
from playlist_organizer.settings import VERSIONS_PATH
from playlist_organizer.views import AlbumView, View


__all__ = (
    "Writer",
    "WriteResult",
    "ServiceWriter",
    "read_versions",
)

Action = MetadataControlItemAction.Action
ROMAN_NUMERALS = {
    numeral: str(number) for number, numeral in enumerate(
        "i ii iii iv v vi vii viii ix x xi xii".split(), start=1)
}


def read_versions() -> dict[str, dict[str, str]]:
    """Chosen by hand, for the tracks that only exist in a service in another version"""
    if not VERSIONS_PATH.exists():
        return {}
    return json.loads(VERSIONS_PATH.read_text(encoding="utf-8"))


# What tells an edition of an album from the others
EDITION = (r"(?:re-?master|re-?issue|re-?mix|deluxe|edition|expanded|anniversary|version|"
           r"bonus|box set)")


@dataclass
class WriteResult:
    name: str
    action: str
    added: int = 0
    missing: list[Track] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class Writer(ABC):
    matches: dict[Track, str] = {}  # The id in the target of what was written

    @abstractmethod
    def write(self, views: list[View], dry_run: bool = True) -> Iterator[WriteResult]:
        """With `dry_run` nothing changes, but the results are the same"""
        pass


class ServiceWriter(Writer, ABC):
    """
    Writes each view in the playlist with the same name, as its `action` allows.
    A playlist that wasn't made by this app has no action, so it is kept as it is.
    The ones that were made by it are renamed when only case or punctuation changed.
    """
    _description_limit: int
    _has_folders: bool = True  # Otherwise they are put in the name

    def __init__(self, target: str):
        self._target = target

    @abstractmethod
    def _containers(self) -> ContainersManager:
        pass

    @abstractmethod
    def _find_by_isrc(self, isrcs: list[str]) -> dict[str, dict[str, str]]:
        """{track id: album name} of each ISRC that was found"""
        pass

    @abstractmethod
    def _search(self, track: Track) -> Iterable[tuple[str, str, str]]:
        """The id, name and artist of the tracks that may be the given one"""
        pass

    @abstractmethod
    def _track_ids(self, container: Container) -> list[str]:
        pass

    @abstractmethod
    def _create(self, name: str, description: str) -> str:
        """Creates an empty playlist and returns its id"""
        pass

    @abstractmethod
    def _change_details(self, container_id: str, name: str, description: str) -> None:
        pass

    @abstractmethod
    def _add(self, container_id: str, track_ids: list[str]) -> None:
        pass

    @abstractmethod
    def _replace(self, container_id: str, track_ids: list[str]) -> None:
        pass

    def write(self, views: list[View], dry_run: bool = True) -> Iterator[WriteResult]:
        containers = self._containers()
        ids = self._find_tracks({track for view in views for track in view.tracks})
        self.matches = ids

        for view in views:
            yield self._write_view(
                view, containers, ids, dry_run)

    def _name(self, view: View) -> str:
        if self._has_folders or not view.location:
            return view.name
        return f"{view.location}/{view.name}"

    def container_of(
            self, view: View, containers: ContainersManager) -> Container | None:
        """What this app made comes first, as there may be others with the same name"""
        generated = [
            container for container in containers
            if container.metadata.item__action.data != Action.KEEP
        ]
        view_name = self._name(view)
        name = self._normalized(view_name)
        without_year = self._normalized(self._without_year(view_name))
        return next(chain(
            (container for container in generated if container.name == view_name),
            (container for container in generated
             if self._normalized(container.name) == name),
            # A part of the library may come without the year of the album
            (container for container in generated if view.is_partial
             and without_year == name
             and self._normalized(self._without_year(container.name)) == name),
            (container for container in containers if container.name == view_name),
        ), None)

    def _other_edition(
            self, view: View, containers: ContainersManager) -> Container | None:
        """The same album with another year or edition isn't created again"""
        if not isinstance(view, AlbumView):
            return None
        name = self._without_edition(self._name(view))
        return next(
            (container for container in containers
             if container.metadata.item__action.data != Action.KEEP
             and self._without_edition(container.name) == name), None)

    def _write_view(
            self,
            view: View,
            containers: ContainersManager,
            ids: dict[Track, str],
            dry_run: bool
    ) -> WriteResult:
        name = self._name(view)
        container = self.container_of(view, containers)
        track_ids = list(dict.fromkeys(
            ids[track] for track in view.tracks if track in ids))
        result = WriteResult(
            name=name,
            action="create",
            missing=[track for track in view.tracks if track not in ids],
        )

        if not track_ids:
            result.action = "keep"
            result.notes.append("no track was found")
            return result

        if container is None:
            if other := self._other_edition(view, containers):
                result.action = str(Action.KEEP)
                result.notes.append(f"already exists as {other.name}")
                return result
            result.added = len(track_ids)
            description = self._description(view, result)
            if not dry_run:
                self._add(self._create(name, description), track_ids)
            return result

        action = container.metadata.item__action.data
        result.action = str(action)
        if action == Action.KEEP:
            return result

        current_ids = self._track_ids(container)
        new_ids = [id for id in track_ids if id not in set(current_ids)]
        result.added = len(new_ids)

        if action == Action.UPDATE or view.is_partial:
            result.action = str(Action.UPDATE)
            if new_ids and not dry_run:
                self._add(container.id, new_ids)
            # An album that was waiting to be classified receives its genres
            if (action == Action.OVERRIDE and not dry_run
                    and not container.metadata.item__tags):
                self._change_details(
                    container.id, container.name, self._description(view, result))
            return result

        description = self._description(view, result)
        if not dry_run:
            if current_ids != track_ids:
                self._replace(container.id, track_ids)
            if container.name != name or parse_description(
                    str(container.metadata)) != parse_description(description):
                self._change_details(container.id, name, description)
        return result

    def _description(self, view: View, result: WriteResult) -> str:
        description = str(view.metadata)
        if len(description) <= self._description_limit:
            return description
        # Without `process` it isn't read with part of its data missing
        result.notes.append("metadata doesn't fit in the description")
        return str(view.metadata.item__action)

    def _find_tracks(self, tracks: set[Track]) -> dict[Track, str]:
        ids = {track: track.id for track in tracks if track.source == self._target}
        ids |= {
            track: track.ids[self._target] for track in tracks - ids.keys()
            if self._target in track.ids
        }
        versions = read_versions().get(self._target, {})
        ids |= {
            track: versions[key] for track in tracks - ids.keys()
            if (key := self.version_key(track)) in versions
        }

        isrcs = {
            track: track.metadata.item__isrc.data.upper()
            for track in tracks - ids.keys() if track.metadata.item__isrc
        }
        ids_by_isrc = self._find_by_isrc(sorted(set(isrcs.values())))
        ids |= {
            track: self._best_id(track, ids_by_isrc[isrc])
            for track, isrc in isrcs.items() if isrc in ids_by_isrc
        }

        for track in sorted(tracks - ids.keys()):
            for id, name, artist in self._search(track):
                if self._is_same(track, name, artist):
                    ids[track] = id
                    break

        return ids

    @staticmethod
    def version_key(track: Track) -> str:
        return f"{track.artist} - {track.album} - {track.name}"

    @classmethod
    def _best_id(cls, track: Track, albums: dict[str, str]) -> str:
        """The same recording may be in many albums"""
        album = cls._normalized(track.album)
        return next(
            (id for id, name in albums.items() if cls._normalized(name) == album),
            next(iter(albums)),
        )

    @classmethod
    def _is_same(cls, track: Track, name: str, artist: str) -> bool:
        return (
            cls._is_same_name(track.name, name)
            and cls._normalized(artist) in {
                cls._normalized(track.artist),
                cls._normalized(track.metadata.item__performer.data),
            }
        )

    @classmethod
    def _is_same_name(cls, name: str, found: str) -> bool:
        if cls._normalized(name) == cls._normalized(found):
            return True
        # Classical ones may come as "Composer: Name", with more details in the name
        composer, separator, found = found.partition(": ")
        return bool(separator) and not cls._normalized(name).startswith(
            cls._normalized(composer)) and cls._words(name) <= cls._words(found)

    @classmethod
    def _words(cls, text: str) -> Counter[str]:
        words = (cls._normalized(word) for word in re.findall(r"\w+", text))
        return Counter(ROMAN_NUMERALS.get(word, word) for word in words)

    @classmethod
    def _without_edition(cls, name: str) -> str:
        name = cls._without_year(name)
        name = re.sub(rf"[(\[][^)\]]*{EDITION}[^)\]]*[)\]]", "", name, flags=re.I)
        name = re.sub(rf"\s-\s[^/]*{EDITION}[^/]*$", "", name, flags=re.I)
        return cls._normalized(name)

    @staticmethod
    def _without_year(name: str) -> str:
        return re.sub(r"/\(\d{4}\) ", "/", name, count=1)

    @staticmethod
    def _normalized(text: str) -> str:
        text = unicodedata.normalize("NFKD", text.replace("ı", "i"))
        text = "".join(char for char in text if not unicodedata.combining(char))
        return re.sub(r"[\W_]+", "", text).casefold()
