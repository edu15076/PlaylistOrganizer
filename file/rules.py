from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from playlist_organizer.index import AllIndex, FolderIndex, GenreIndex
from playlist_organizer.naming import Naming
from playlist_organizer.views import AllView, GenreView, PureGenreView, View


@dataclass(frozen=True)
class FolderRule:
    folder: str
    index: str
    only: frozenset[str]

    def accepts(self, view: View) -> bool:
        if self.index != index_of(view):
            return False
        if not self.only:
            return True
        if isinstance(view, GenreView):
            return view.path[0].casefold() in self.only
        return any(
            path[0].casefold() in self.only
            for track in view.tracks
            for path in track.metadata.item__tags.data.paths()
        )


def index_of(view: View) -> str:
    if isinstance(view, AllView):
        return AllIndex.name
    return GenreIndex.name if isinstance(view, GenreView) else FolderIndex.name


class Rules:
    """How the tracks of the file are organized, from its `organization`"""

    def __init__(self, organization: Mapping, is_partial: bool):
        self._is_partial = is_partial
        self._naming = Naming(**(organization.get("names") or {}))
        # The groups of these are created even when they are in no folder
        self._indexes = set(organization.get("indexes") or ())
        self._folders = [
            FolderRule(folder, rule["index"], frozenset(
                genre.casefold() for genre in rule.get("only") or ()))
            for folder, rule in (organization.get("folders") or {}).items()
        ]

    def apply(self, views: Iterable[View]) -> list[View]:
        """The first folder that accepts the group is used"""
        selected = []
        for view in views:
            # Only the whole library tells if a genre has pure tracks
            if self._is_partial and isinstance(view, PureGenreView):
                continue
            view.naming = self._naming
            view.location = next(
                (rule.folder for rule in self._folders if rule.accepts(view)), None)
            if view.location or index_of(view) in self._indexes:
                selected.append(view)
        return selected
