from collections.abc import Iterable
from functools import cached_property
from pathlib import Path

from file.document import Document
from file.reader import FileReader
from file.rules import Rules
from file.writer import FileWriter
from local.hierarchy import GenreHierarchy
from playlist_organizer.adapter import Adapter
from playlist_organizer.models import Track
from playlist_organizer.views import View


class FileAdapter(Adapter):
    """
    A text file with the tracks, the playlists and how they are organized, that the user
    can edit and take from a service to another
    """
    name = "file"
    default_indexes = ("folder", "genre", "playlist")

    def __init__(self, path: Path, genres: Path = None):
        """`genres` is the tree of MusicBee, for the genres that aren't in the file"""
        self._path = path
        self._genres = genres if genres and genres.exists() else None

    @cached_property
    def document(self) -> Document:
        return Document(self._path)

    @property
    def is_partial(self) -> bool:
        return self.document.is_partial

    def select(self, views: Iterable[View]) -> list[View]:
        return Rules(self.document.organization, self.is_partial).apply(views)

    def remember(
            self, target: str, matches: dict[Track, str], missing: Iterable[Track]
    ) -> None:
        """
        The ids can be corrected in the file. The ones of the computer are paths, so
        only what is missing there is written.
        """
        if target not in FileWriter.local_sources:
            for track, id in matches.items():
                FileWriter.add_ids(self.document.tracks[track.id], {target: id})

        missing = [track.id for track in missing]
        section = self.document.section("missing")
        known = [key for key in section.get(target) or ()
                 if key not in {track.id for track in matches} and key not in missing]
        section[target] = known + missing
        if not section[target]:
            del section[target]
        if not section:
            del self.document.data["missing"]
        self.document.save()

    def _create_reader(self) -> FileReader:
        if not self._path.exists():
            raise FileNotFoundError(f"{self._path} doesn't exist")
        hierarchy = GenreHierarchy(
            self._genres, self.document.organization.get("genres"))
        return FileReader(self.name, self.document, hierarchy)

    def _create_writer(self) -> FileWriter:
        return FileWriter(self.document)
