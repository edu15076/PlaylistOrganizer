from playlist_organizer.metadata.items import *
from playlist_organizer.parser import *
from playlist_organizer.parser.abstract_parsers import *
from playlist_organizer.parser.abstract_parsers.parser_factory import *


__all__ = (
    "SpotifyPlaylistParser",
    "SpotifyTrackParser",
)


class SpotifyPlaylistParser(ContainerParser):
    _data_structure = {
        KeyMapping("description"): ContainerParser._description_structure,
        KeyMapping("name"): StringParserFactory(MetadataAttributeItemContainerName),
        KeyMapping("id"): StringParserFactory(MetadataAttributeItemContainerID),
    }


class SpotifyTrackParser(TrackParser):
    _data_structure = TrackParser._base_data_structure | {
        KeyMapping("id"): StringParserFactory(MetadataAttributeItemTrackID),
        KeyMapping("name"): StringParserFactory(MetadataAttributeItemTrackName),
        KeyMapping("disc_number"): IntParserFactory(MetadataAttributeItemDiscNumber),
        KeyMapping("track_number"): IntParserFactory(MetadataAttributeItemTrackNumber),
        KeyMapping("external_ids"): {
            KeyMapping("isrc"): StringParserFactory(MetadataAttributeItemTrackISRC),
        },
        KeyMapping("artists"): {
            KeySequence(0): {
                KeyMapping("name"): StringParserFactory(MetadataAttributeItemPerformer),
            },
        },
        KeyMapping("album"): {
            KeyMapping("name"): StringParserFactory(MetadataAttributeItemTrackAlbum),
            KeyMapping("release_date"): DateParserFactory(
                MetadataAttributeItemTrackReleaseDate),
            KeyMapping("artists"): {
                KeySequence(0): {
                    KeyMapping("name"): StringParserFactory(
                        MetadataAttributeItemTrackArtist),
                },
            },
        },
    }
