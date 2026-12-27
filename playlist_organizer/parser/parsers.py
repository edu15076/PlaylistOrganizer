from abc import ABC

from playlist_organizer.metadata.items import *
from playlist_organizer.metadata.metadata import (
    ExtractedContainerMetadata, TrackMetadata
)
from playlist_organizer.parser.abstract_parsers import *
from playlist_organizer.parser.abstract_parsers.parser_factory import *
from playlist_organizer.parser.description import parse_description
from playlist_organizer.parser.item_parsers import *


__all__ = (
    "ContainerParser",
    "TrackParser",
    "BASE_DATA_KEY",
)

BASE_DATA_KEY = "base_data_from_container"

# What a container description tells about its own tracks
_TRACKS_DESCRIPTION_STRUCTURE = {
    KeyMapping("override_metadata"): BoolParserFactory(
        MetadataControlItemOverrideMetadata),
    KeyMapping("complete"): BoolParserFactory(MetadataAttributeItemComplete),
    KeyMapping("album"): StringParserFactory(MetadataAttributeItemAlbum),
    KeyMapping("artist"): StringParserFactory(MetadataAttributeItemArtist),
    KeyMapping("release_date"): DateParserFactory(MetadataAttributeItemReleaseDate),
    KeyMapping("tags"): TagTreeParserFactory(MetadataClassificationItemTags),
}


class ContainerParser(Parser, ABC):
    """
    Services only need to give the path to the id and to the name, as the description
    is written by this app and is the same for all of them
    """
    _metadata_class = ExtractedContainerMetadata
    _description_structure = _TRACKS_DESCRIPTION_STRUCTURE | {
        KeyMapping("process"): BoolParserFactory(MetadataControlItemProcess),
        KeyMapping("action"): MetadataControlItemActionParser,
        KeyMapping("type"): StringParserFactory(MetadataAttributeItemType),
    }

    def _pre_parse(self, raw_data: dict) -> dict:
        return raw_data | {
            "description": parse_description(raw_data.get("description"))
        }


class TrackParser(Parser, ABC):
    """
    The raw track may have the raw container where it was found in `BASE_DATA_KEY`,
    its description is more relevant than the data from the track itself
    """
    _metadata_class = TrackMetadata
    _base_data_structure = {
        KeyMapping(BASE_DATA_KEY): {
            KeyMapping("description"): _TRACKS_DESCRIPTION_STRUCTURE,
        },
    }

    def _pre_parse(self, raw_data: dict) -> dict:
        container = raw_data.get(BASE_DATA_KEY, {})
        return raw_data | {
            BASE_DATA_KEY: {
                "description": parse_description(container.get("description"))
            }
        }
