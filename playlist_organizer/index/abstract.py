from abc import ABC, abstractmethod
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable

from playlist_organizer.models import Track
from playlist_organizer.views import View


type Path = tuple[str, ...]


class Index(ABC):
    """A way to classify the tracks, that is independent of where they come from"""
    name: str

    @abstractmethod
    def views(self, tracks: Iterable[Track]) -> list[View]:
        """Every group, for targets where each one of them stands on its own"""
        pass

    @abstractmethod
    def nested_views(self, tracks: Iterable[Track]) -> list[View]:
        """Only the deepest groups, for targets where a folder has the inner ones"""
        pass

    @staticmethod
    def _create_views(
            view_class: type[View],
            tracks: Iterable[Track],
            get_paths: Callable[[Track], Iterable[Path]]
    ) -> list[View]:
        groups: dict[Path, list[Track]] = defaultdict(list)
        spellings: dict[Path, Counter[Path]] = defaultdict(Counter)
        for track in tracks:
            for path in get_paths(track):
                # The tags of an artist may differ only in case
                key = tuple(part.casefold() for part in path)
                groups[key].append(track)
                spellings[key][path] += 1
        return sorted(
            (view_class(spellings[key].most_common(1)[0][0], group)
             for key, group in groups.items()),
            key=lambda view: view.path,
        )
