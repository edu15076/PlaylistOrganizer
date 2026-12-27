from pathlib import Path

from local.hierarchy import GenreHierarchy
from local.reader import LocalReader
from local.writer import LocalWriter, WriteMode
from playlist_organizer.adapter import Adapter


class LocalAdapter(Adapter):
    name = "local"
    _is_nested = True

    def __init__(
            self,
            library: Path,
            genres: Path,
            output: Path = None,
            mode: WriteMode = WriteMode.LINK,
    ):
        self._library = library
        self._genres = genres
        self._output = output
        self._mode = mode

    def _create_reader(self) -> LocalReader:
        return LocalReader(self.name, self._library, GenreHierarchy(self._genres))

    def _create_writer(self) -> LocalWriter:
        if self._output is None:
            raise ValueError("The output folder is needed to organize the files")
        return LocalWriter(
            self.name, self._library, self._output, self.reader, self._mode)
