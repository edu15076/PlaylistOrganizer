import re
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from playlist_organizer.parser.abstract_parsers.tag_tree import TagTree


class GenreHierarchy:
    """
    The genres tree of MusicBee (TagHierarchyTemplates/Genres.txt), used to know how the
    genres of a file, which are a simple list, are inside each other.
    A tree given in `tree` is more relevant than the one of MusicBee.
    """
    _indentation = 4

    def __init__(self, path: Path = None, tree: Mapping[str, Mapping] = None):
        self._paths: dict[str, list[tuple[str, ...]]] = defaultdict(list)
        for genre_path in self._tree_paths(tree or {}):
            self._paths[genre_path[-1].casefold()].append(genre_path)

        if path is not None:
            known = set(self._paths)
            for genre_path in self._file_paths(path):
                if (genre := genre_path[-1].casefold()) not in known:
                    self._paths[genre].append(genre_path)

    @classmethod
    def _tree_paths(
            cls, tree: Mapping[str, Mapping], parent: tuple[str, ...] = ()
    ) -> Iterator[tuple[str, ...]]:
        for genre, children in tree.items():
            path = parent + (cls._clean(genre),)
            yield path
            yield from cls._tree_paths(children or {}, path)

    @classmethod
    def _file_paths(cls, path: Path) -> Iterator[tuple[str, ...]]:
        genre_path: tuple[str, ...] = ()
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip():
                continue
            depth = (len(line) - len(line.lstrip())) // cls._indentation
            genre = cls._clean(line.split("::")[0])
            genre_path = genre_path[:depth] + (genre,)
            yield genre_path

    @staticmethod
    def _clean(genre: str) -> str:
        """Takes out what has a meaning in the text form of the tree"""
        return " ".join(re.sub(r'[,{}"/]', " ", genre).split()).lstrip("&")

    def tag_tree(self, raw_genres: Iterable[str]) -> TagTree:
        genres = [
            clean_genre
            for raw_genre in raw_genres
            for genre in raw_genre.split(";")
            if (clean_genre := self._clean(genre))
        ]
        known = {genre.casefold() for genre in genres}
        return TagTree.from_paths(
            path for genre in genres for path in self._genre_paths(genre, known))

    def _genre_paths(self, genre: str, known: set[str]) -> list[tuple[str, ...]]:
        """
        A genre may be inside many others (Deathcore is Death Metal and Metalcore),
        only the ones that are also in the file are used
        """
        paths = self._paths.get(genre.casefold(), [(genre,)])

        def missing_parents(path: tuple[str, ...]) -> int:
            return sum(parent.casefold() not in known for parent in path)

        return (
            [path for path in paths if not missing_parents(path)]
            or [min(paths, key=missing_parents)]
        )
