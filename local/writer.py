import os
import re
import shutil
from collections.abc import Iterator
from enum import Enum
from pathlib import Path

from local.reader import LocalReader
from playlist_organizer.models import Track
from playlist_organizer.views import View
from playlist_organizer.writer import WriteResult, Writer


class WriteMode(Enum):
    # A second name for the same file: uses no space, but only in the same drive
    LINK = "link"
    COPY = "copy"


class LocalWriter(Writer):
    """
    Creates the folders of the views in another place. The library is never changed and
    a file that already exists is never overwritten.
    """
    _reserved_names = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)$", re.IGNORECASE)

    def __init__(
            self,
            source: str,
            library: Path,
            output: Path,
            reader: LocalReader,
            mode: WriteMode = WriteMode.LINK,
    ):
        self._source = source
        self._library = library.resolve()
        self._output = output.resolve()
        self._reader = reader
        self._mode = mode

        if self._output.is_relative_to(self._library):
            raise ValueError(
                "The output can't be inside the library, its files would be read again")

    def write(self, views: list[View], dry_run: bool = True) -> Iterator[WriteResult]:
        self._assert_links_are_possible()
        files = self._find_files({track for view in views for track in view.tracks})
        self.matches = {track: str(file) for track, file in files.items()}
        written: dict[str, Path] = {}

        for view in views:
            location = view.location or view.category
            result = WriteResult(name=f"{location}/{view.name}", action="keep")
            for track in view.tracks:
                if track not in files:
                    result.missing.append(track)
                    continue
                folder = self._output.joinpath(
                    *map(self._clean, (*location.split("/"), *view.folder(track))))
                file = files[track]
                result.added += self._write_file(
                    file, folder / file.name, written, result, dry_run)
                for extra_file in self._extra_files(file):
                    self._write_file(
                        extra_file, folder / extra_file.name, written, result, dry_run)
            if result.added:
                result.action = self._mode.value
            yield result

    def _assert_links_are_possible(self) -> None:
        if self._mode != WriteMode.LINK:
            return
        parent = next(path for path in (self._output, *self._output.parents)
                      if path.exists())
        if parent.stat().st_dev != self._library.stat().st_dev:
            raise ValueError("Links only work in the same drive, use the copy mode")

    def _find_files(self, tracks: set[Track]) -> dict[Track, Path]:
        """Tracks of other sources are the files that have the same ISRC"""
        files = {
            track: Path(track.id) for track in tracks if track.source == self._source}
        if len(files) < len(tracks):
            files_by_isrc = {
                track.metadata.item__isrc.data: Path(track.id)
                for track in self._reader.tracks() if track.metadata.item__isrc
            }
            files |= {
                track: files_by_isrc[track.metadata.item__isrc.data]
                for track in tracks - files.keys()
                if track.metadata.item__isrc.data in files_by_isrc
            }
        return files

    def _write_file(
            self,
            file: Path,
            target: Path,
            written: dict[str, Path],
            result: WriteResult,
            dry_run: bool
    ) -> bool:
        key = str(target).lower()  # As Windows does
        if key in written or target.exists():
            existing_file = written.get(key, target)
            if not self._is_same_file(file, existing_file):
                result.notes.append(f"already exists and is different: {target}")
            return False

        written[key] = file
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            if self._mode == WriteMode.LINK:
                os.link(file, target)
            else:
                shutil.copy2(file, target)
        return True

    @staticmethod
    def _is_same_file(file: Path, other: Path) -> bool:
        return file.samefile(other) or file.stat().st_size == other.stat().st_size

    def _extra_files(self, file: Path) -> Iterator[Path]:
        """The lyrics and the cover, which may be outside the folder of the disc"""
        lyrics = file.with_suffix(".lrc")
        if lyrics.exists():
            yield lyrics

        for folder in (file.parent, file.parent.parent):
            cover = folder / "cover.jpg"
            if folder != self._library and cover.exists():
                yield cover
                return

    @classmethod
    def _clean(cls, name: str) -> str:
        """Takes out what Windows doesn't accept in the name of a folder"""
        name = re.sub(r"\s*:\s*", " - ", name)
        name = re.sub(r'[<>"/\\|?*\x00-\x1f]', "", name)
        name = " ".join(name.split()).rstrip(". ")
        return f"_{name}" if not name or cls._reserved_names.match(name) else name
