from abc import ABC

from playlist_organizer import settings
from playlist_organizer.metadata.abstract import Metadata
from playlist_organizer.metadata.items import *
from playlist_organizer.metadata.items.abstract.metadata_item import ItemData
from playlist_organizer.metadata.mixins import MetadataOperationsMixin


__all__ = (
    "ExtractedContainerMetadata",
    "TrackMetadata",
    "ParsedMetadata",
    "ParsedAlbumMetadata",
    "ParsedListMetadata",
    "ParsedPlaylistMetadata",
)


class ExtractedContainerMetadata(Metadata):
    _required_metadata_items = {
        # Control Items
        MetadataControlItemAction,
        MetadataControlItemProcess,
        MetadataControlItemOverrideMetadata,

        # Attribute Items
        MetadataAttributeItemContainerID,
        MetadataAttributeItemContainerName,
        MetadataAttributeItemType,
        MetadataAttributeItemComplete,
        MetadataAttributeItemAlbum,
        MetadataAttributeItemArtist,
        MetadataAttributeItemReleaseDate,

        # Classification Items
        MetadataClassificationItemTags,
    }
    _str_filter_out = {
        MetadataAttributeItemContainerID,
        MetadataAttributeItemContainerName,
    }


class TrackMetadata(MetadataOperationsMixin, Metadata):
    _required_metadata_items = {
        # Control Items
        MetadataControlItemOverrideMetadata,

        # Attribute Items
        MetadataAttributeItemComplete,
        MetadataAttributeItemTrackAlbum,
        MetadataAttributeItemTrackArtist,
        MetadataAttributeItemTrackReleaseDate,
        MetadataAttributeItemPerformer,
        MetadataAttributeItemDiscNumber,
        MetadataAttributeItemTrackNumber,
        MetadataAttributeItemTrackName,
        MetadataAttributeItemTrackID,
        MetadataAttributeItemTrackISRC,

        # Classification Items
        MetadataClassificationItemTags,
    }


class ParsedMetadata(Metadata, ABC):
    """The metadata of a container that is created from its tracks"""
    _default_items: tuple[ItemData, ...]

    @classmethod
    def default(cls) -> 'ParsedMetadata':
        return cls(*cls._default_items)

    @classmethod
    def from_tracks(cls, merged_tracks: TrackMetadata) -> 'ParsedMetadata':
        default_items = {item.name: item for item in cls._default_items}
        return cls(*(default_items | {
            name: item for name, item in merged_tracks.items.items()
            if name not in default_items and cls._accepts(item)
        }).values())


class ParsedAlbumMetadata(ParsedMetadata):
    _required_metadata_items = {
        MetadataControlItemAction,
        MetadataControlItemProcess,
        MetadataControlItemOverrideMetadata,
        MetadataAttributeItemType,
        MetadataAttributeItemComplete,
        MetadataAttributeItemTrackAlbum,
        MetadataAttributeItemTrackArtist,
        MetadataAttributeItemTrackReleaseDate,
        MetadataClassificationItemTags,
    }
    _default_items = (
        MetadataControlItemAction(
            MetadataControlItemAction.Action[settings.PARSED_ALBUM_ACTION.upper()]),
        MetadataControlItemProcess(settings.PARSED_ALBUM_PROCESS),
        MetadataControlItemOverrideMetadata(settings.PARSED_ALBUM_OVERRIDE_METADATA),
        MetadataAttributeItemType("album"),
    )


class ParsedPlaylistMetadata(ParsedMetadata):
    _required_metadata_items = {
        MetadataControlItemAction,
        MetadataControlItemProcess,
        MetadataControlItemOverrideMetadata,
        MetadataAttributeItemType,
        MetadataClassificationItemTags,
    }
    _default_items = (
        MetadataControlItemAction(
            MetadataControlItemAction.Action[settings.PARSED_PLAYLIST_ACTION.upper()]),
        MetadataControlItemProcess(settings.PARSED_PLAYLIST_PROCESS),
        MetadataControlItemOverrideMetadata(
            settings.PARSED_PLAYLIST_OVERRIDE_METADATA),
        MetadataAttributeItemType("playlist"),
    )


class ParsedListMetadata(ParsedMetadata):
    """A copied playlist, that tells nothing about the genres of its tracks"""
    _required_metadata_items = {
        MetadataControlItemAction,
        MetadataAttributeItemType,
    }
    _default_items = (
        MetadataControlItemAction(
            MetadataControlItemAction.Action[settings.PARSED_PLAYLIST_ACTION.upper()]),
        MetadataAttributeItemType("playlist"),
    )
