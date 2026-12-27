from playlist_organizer.metadata.items import *
from playlist_organizer.parser import *
from playlist_organizer.parser.abstract_parsers import *
from playlist_organizer.parser.abstract_parsers.parser_factory import *


__all__ = (
    "FileTrackParser",
)


class FileTrackParser(TrackParser):
    _data_structure = TrackParser._base_data_structure | {
        KeyMapping("id"): StringParserFactory(MetadataAttributeItemTrackID),
        KeyMapping("isrc"): StringParserFactory(MetadataAttributeItemTrackISRC),
        KeyMapping("title"): StringParserFactory(MetadataAttributeItemTrackName),
        KeyMapping("artist"): StringParserFactory(MetadataAttributeItemPerformer),
        KeyMapping("album_artist"): StringParserFactory(
            MetadataAttributeItemTrackArtist),
        KeyMapping("album"): StringParserFactory(MetadataAttributeItemTrackAlbum),
        KeyMapping("date"): DateParserFactory(MetadataAttributeItemTrackReleaseDate),
        KeyMapping("disc"): IntParserFactory(MetadataAttributeItemDiscNumber),
        KeyMapping("number"): IntParserFactory(MetadataAttributeItemTrackNumber),
        KeyMapping("complete"): BoolParserFactory(MetadataAttributeItemComplete),
        KeyMapping("genres"): TagTreeParserFactory(MetadataClassificationItemTags),
    }
