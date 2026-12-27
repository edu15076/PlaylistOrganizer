from abc import ABC

from playlist_organizer.metadata.items.abstract.metadata_item import ItemData


class MetadataOperationsMixin(ABC):
    items: dict[str, ItemData]

    @property
    def _override_metadata(self) -> bool:
        return self.items["override_metadata"].data

    def __or__(self, other: 'MetadataOperationsMixin') -> 'MetadataOperationsMixin':
        """Everything known about the same track, unless one of them overrides it"""
        if self._override_metadata:
            return self
        if other._override_metadata:
            return other
        return self.__class__(
            *(item | other.items[name] for name, item in self.items.items())
        )

    def __and__(self, other: 'MetadataOperationsMixin') -> 'MetadataOperationsMixin':
        """What different tracks have in common"""
        return self.__class__(
            *(item & other.items[name] for name, item in self.items.items())
        )
