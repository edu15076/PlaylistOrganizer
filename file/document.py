import os
from collections.abc import Iterator, Mapping
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.error import MarkedYAMLError

from file.validation import ISRC, VERSION, Validator


class FileError(ValueError):
    """The file has something wrong, the message has the lines"""


class Document:
    """
    The YAML file. What the user wrote, even the comments, is kept when it is saved.
    """
    _max_errors = 20
    _header = (
        "Made by PlaylistOrganizer. You can edit it: see 'Organization file' in the "
        "README.")

    def __init__(self, path: Path):
        self._path = path
        self._yaml = YAML()  # Keeps comments and the order
        self._yaml.width = 4096
        self._yaml.indent(mapping=2, sequence=4, offset=2)
        self.data = self._load() if path.exists() else self._empty()

    def _empty(self) -> CommentedMap:
        data = CommentedMap(
            version=VERSION, partial=True, organization=CommentedMap(),
            playlists=CommentedSeq(), tracks=CommentedMap())
        data.yaml_set_start_comment(self._header)
        data.yaml_add_eol_comment(
            "true: only adds to the playlists. false: this is the whole library",
            "partial")
        return data

    def _load(self) -> CommentedMap:
        try:
            data = self._yaml.load(self._path.read_text(encoding="utf-8-sig"))
        except MarkedYAMLError as error:
            line = error.problem_mark.line + 1 if error.problem_mark else 1
            problem = (error.problem or "it isn't valid YAML").splitlines()[0]
            raise FileError(f"{self._path}:{line}: {problem}") from error

        errors = sorted(set(Validator(data).errors()))
        if errors:
            lines = [f"{self._path}:{line}: {message}"
                     for line, message in errors[:self._max_errors]]
            if len(errors) > self._max_errors:
                lines.append(f"and {len(errors) - self._max_errors} more")
            raise FileError("\n".join(lines))
        return data

    def save(self) -> None:
        """A failure in the middle doesn't damage the file"""
        temporary = self._path.with_name(self._path.name + ".tmp")
        with temporary.open("w", encoding="utf-8", newline="\n") as file:
            self._yaml.dump(self.data, file)
        os.replace(temporary, self._path)

    def section(self, name: str, parent: CommentedMap = None) -> CommentedMap:
        """Created when it doesn't exist"""
        parent = self.data if parent is None else parent
        if parent.get(name) is None:
            parent[name] = CommentedMap()
        return parent[name]

    @property
    def is_partial(self) -> bool:
        return self.data.get("partial", True) is not False

    @property
    def organization(self) -> Mapping:
        return self.data.get("organization") or {}

    @property
    def tracks(self) -> Mapping[str, Mapping]:
        return self.data.get("tracks") or {}

    @property
    def playlists(self) -> list[Mapping]:
        return [playlist for parent in (self.data, self.organization)
                for playlist in parent.get("playlists") or ()]

    def raw_tracks(self) -> Iterator[tuple[str, Mapping, str | None]]:
        """With the ISRC, that is usually the key"""
        for key, track in self.tracks.items():
            isrc = track.get("isrc") or (key if ISRC.fullmatch(str(key)) else None)
            yield key, track, isrc
