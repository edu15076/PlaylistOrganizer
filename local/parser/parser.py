from playlist_organizer.metadata.items import *
from playlist_organizer.parser import *
from playlist_organizer.parser.abstract_parsers import *
from playlist_organizer.parser.abstract_parsers.parser_factory import *


__all__ = (
    "LocalTrackParser",
)


class LocalTrackParser(TrackParser):
    _data_structure = TrackParser._base_data_structure | {
        KeyMapping("path"): StringParserFactory(MetadataAttributeItemTrackID),
        KeyMapping("complete"): BoolParserFactory(MetadataAttributeItemComplete),
        KeyMapping("genres"): TagTreeParserFactory(MetadataClassificationItemTags),
        KeyMapping("tags"): {
            KeyMapping("title"): {
                KeySequence(0): StringParserFactory(MetadataAttributeItemTrackName),
            },
            KeyMapping("isrc"): {
                KeySequence(0): StringParserFactory(MetadataAttributeItemTrackISRC),
            },
            KeyMapping("artist"): {
                KeySequence(0): StringParserFactory(MetadataAttributeItemPerformer),
            },
            KeyMapping("albumartist"): {
                KeySequence(0): StringParserFactory(MetadataAttributeItemTrackArtist),
            },
            KeyMapping("album"): {
                KeySequence(0): StringParserFactory(MetadataAttributeItemTrackAlbum),
            },
            KeyMapping("date"): {
                KeySequence(0): DateParserFactory(
                    MetadataAttributeItemTrackReleaseDate),
            },
            KeyMapping("discnumber"): {
                KeySequence(0): IntParserFactory(MetadataAttributeItemDiscNumber),
            },
            KeyMapping("tracknumber"): {
                KeySequence(0): IntParserFactory(MetadataAttributeItemTrackNumber),
            },
        },
    }
