from enum import Enum

from .abstract.item_types import *


__all__ = (
    "MetadataControlItemProcess",
    "MetadataControlItemAction",
    "MetadataControlItemOverrideMetadata",
    "MetadataAttributeItemContainerID",
    "MetadataAttributeItemContainerName",
    "MetadataAttributeItemType",
    "MetadataAttributeItemReleaseDate",
    "MetadataAttributeItemArtist",
    "MetadataAttributeItemAlbum",
    "MetadataAttributeItemComplete",
    "MetadataClassificationItemTags",
    "MetadataAttributeItemDiscNumber",
    "MetadataAttributeItemTrackNumber",
    "MetadataAttributeItemTrackReleaseDate",
    "MetadataAttributeItemTrackArtist",
    "MetadataAttributeItemTrackAlbum",
    "MetadataAttributeItemArtistID",
    "MetadataAttributeItemAlbumID",
    "MetadataAttributeItemTrackName",
    "MetadataAttributeItemTrackID",
    "MetadataAttributeItemTrackISRC",
    "MetadataAttributeItemPerformer",
)


class MetadataControlItemProcess(MetadataControlItem):
    name = "process"


class MetadataControlItemAction(MetadataControlItem):
    class Action(Enum):
        KEEP = 0
        OVERRIDE = 1
        UPDATE = 2

        def __str__(self):
            return self.name.lower()

    name = "action"


class MetadataControlItemOverrideMetadata(MetadataControlItem):
    name = "override_metadata"


class MetadataAttributeItemContainerID(MetadataAttributeItem):
    name = "container_id"


class MetadataAttributeItemContainerName(MetadataAttributeItem):
    name = "container_name"


class MetadataAttributeItemType(MetadataAttributeItem):
    name = "type"


class MetadataAttributeItemTrackReleaseDate(MetadataAttributeItem):
    name = "release_date"


class MetadataAttributeItemTrackArtist(MetadataAttributeItem):
    name = "artist"


class MetadataAttributeItemTrackAlbum(MetadataAttributeItem):
    name = "album"


class MetadataAttributeItemReleaseDate(MetadataAttributeItemTrackReleaseDate):
    pass


class MetadataAttributeItemArtist(MetadataAttributeItemTrackArtist):
    pass


class MetadataAttributeItemAlbum(MetadataAttributeItemTrackAlbum):
    pass


class MetadataAttributeItemComplete(MetadataAttributeItem):
    name = "complete"


class MetadataClassificationItemTags(MetadataClassificationItem):
    name = "tags"


class MetadataAttributeItemDiscNumber(MetadataAttributeItem):
    name = "disc_number"


class MetadataAttributeItemTrackNumber(MetadataAttributeItem):
    name = "track_number"


class MetadataAttributeItemArtistID(MetadataAttributeItem):
    name = "artist_id"


class MetadataAttributeItemAlbumID(MetadataAttributeItem):
    name = "album_id"


class MetadataAttributeItemTrackName(MetadataAttributeItem):
    name = "track_name"


class MetadataAttributeItemTrackID(MetadataAttributeItem):
    name = "track_id"


class MetadataAttributeItemTrackISRC(MetadataAttributeItem):
    """The recording code, which identifies the same track in every service"""
    name = "isrc"


class MetadataAttributeItemPerformer(MetadataAttributeItem):
    """The track main artist, `artist` being the album one"""
    name = "performer"
