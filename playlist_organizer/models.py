import datetime
from abc import ABC
from collections.abc import Iterable, Sequence
from functools import cached_property, reduce, total_ordering
from operator import and_

from playlist_organizer.metadata.abstract import Metadata
from playlist_organizer.metadata.items import *
from playlist_organizer.metadata.items.abstract.metadata_item import ItemData
from playlist_organizer.metadata.metadata import (
    ExtractedContainerMetadata, TrackMetadata
)


class Model(ABC):
    metadata: Metadata
    _item_id_class: type[ItemData]
    _item_name_class: type[ItemData]

    def __init__(self, metadata: Metadata):
        self.metadata = metadata

    @property
    def id(self) -> str:
        return self.metadata.items[self._item_id_class.name].data

    @property
    def name(self) -> str:
        return self.metadata.items[self._item_name_class.name].data

    def __eq__(self, other: 'Model') -> bool:
        if type(self) is not type(other):
            return NotImplemented
        return self.id == other.id

    def __hash__(self):
        return hash(self.id)

    def __str__(self):
        return self.metadata.__str__(filter=False)

    def __repr__(self):
        return f"{self.__class__.__name__}({self.metadata.__str__(', ', False)})"


class Container(Model):
    """Something of a service that holds tracks, as a playlist"""
    metadata: ExtractedContainerMetadata
    _item_id_class = MetadataAttributeItemContainerID
    _item_name_class = MetadataAttributeItemContainerName


@total_ordering
class Track(Model):
    metadata: TrackMetadata
    _item_id_class = MetadataAttributeItemTrackID
    _item_name_class = MetadataAttributeItemTrackName

    def __init__(
            self, metadata: TrackMetadata, source: str, ids: dict[str, str] = None):
        """
        `source` is the name of the adapter where the id is valid, and `ids` has the
        ones that are already known in other adapters
        """
        super().__init__(metadata)
        self.source = source
        self.ids = ids or {}

    @property
    def artist(self) -> str:
        return (self.metadata.item__artist.data
                or self.metadata.item__performer.data
                or "Unknown Artist")

    @property
    def album(self) -> str:
        return self.metadata.item__album.data or "Unknown Album"

    @property
    def album_path(self) -> tuple[str, str]:
        release_date = self.metadata.item__release_date.data
        year = f"({release_date.year:04}) " if release_date else ""
        return self.artist, f"{year}{self.album}"

    @property
    def _comparison_key(self) -> tuple:
        return (
            self.artist.lower(),
            self.metadata.item__release_date.data or datetime.date.min,
            self.album.lower(),
            self.metadata.item__disc_number.data,
            self.metadata.item__track_number.data,
            self.name.lower(),
            self.id,
        )

    def __lt__(self, other: 'Track') -> bool:
        return self._comparison_key < other._comparison_key

    def __or__(self, other: 'Track') -> 'Track':
        return self.__class__(
            self.metadata | other.metadata, self.source, other.ids | self.ids)


class Manager[T: Model](Sequence[T], ABC):
    def __init__(self, objects: Iterable[T] = ()):
        self._objects = list(objects)

    def filter(self, *items: ItemData) -> 'Manager[T]':
        # TODO: implement filter with django-like __in, __starts_with, __ends_with, etc
        return self.__class__(
            obj for obj in self._objects
            if all(obj.metadata.items.get(item.name) == item for item in items)
        )

    def __getitem__(self, idx):
        return self._objects[idx]

    def __len__(self):
        return len(self._objects)

    def __repr__(self):
        return f"{self.__class__.__name__}({self._objects})"


class ContainersManager(Manager[Container]):
    def to_process(self) -> 'ContainersManager':
        return self.filter(MetadataControlItemProcess(True))


class TracksManager(Manager[Track]):
    @classmethod
    def merged(cls, tracks: Iterable[Track]) -> 'TracksManager':
        """Unites what each container knows about the same track"""
        merged_tracks: dict[str, Track] = {}
        for track in tracks:
            known_track = merged_tracks.get(track.id)
            merged_tracks[track.id] = known_track | track if known_track else track
        return cls(merged_tracks.values())

    @cached_property
    def common_metadata(self) -> TrackMetadata:
        return reduce(and_, (track.metadata for track in self))
