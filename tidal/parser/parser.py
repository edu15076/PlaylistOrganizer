from playlist_organizer.metadata.items import *
from playlist_organizer.parser import *
from playlist_organizer.parser.abstract_parsers import *
from playlist_organizer.parser.abstract_parsers.parser_factory import *


__all__ = (
    "TidalPlaylistParser",
    "TidalTrackParser",
)


class TidalPlaylistParser(ContainerParser):
    _data_structure = {
        KeyMapping("description"): ContainerParser._description_structure,
        KeyMapping("name"): StringParserFactory(MetadataAttributeItemContainerName),
        KeyMapping("id"): StringParserFactory(MetadataAttributeItemContainerID),
    }


class TidalTrackParser(TrackParser):
    _data_structure = TrackParser._base_data_structure | {
        KeyMapping("id"): StringParserFactory(MetadataAttributeItemTrackID),
        KeyMapping("attributes"): {
            KeyMapping("title"): StringParserFactory(MetadataAttributeItemTrackName),
            KeyMapping("isrc"): StringParserFactory(MetadataAttributeItemTrackISRC),
        },
        KeyMapping("artists"): {
            KeySequence(0): {
                KeyMapping("attributes"): {
                    KeyMapping("name"): StringParserFactory(
                        MetadataAttributeItemPerformer),
                },
            },
        },
        KeyMapping("album"): {
            KeyMapping("attributes"): {
                KeyMapping("title"): StringParserFactory(
                    MetadataAttributeItemTrackAlbum),
                KeyMapping("releaseDate"): DateParserFactory(
                    MetadataAttributeItemTrackReleaseDate),
            },
        },
        KeyMapping("album_artists"): {
            KeySequence(0): {
                KeyMapping("attributes"): {
                    KeyMapping("name"): StringParserFactory(
                        MetadataAttributeItemTrackArtist),
                },
            },
        },
        KeyMapping("position"): {
            KeyMapping("volumeNumber"): IntParserFactory(
                MetadataAttributeItemDiscNumber),
            KeyMapping("trackNumber"): IntParserFactory(
                MetadataAttributeItemTrackNumber),
        },
    }
