from playlist_organizer.metadata.items import *

from playlist_organizer.parser.abstract_parsers.parser_factory import EnumParserFactory


__all__ = (
    "MetadataControlItemActionParser",
)


MetadataControlItemActionParser = EnumParserFactory(
    MetadataControlItemAction,
    _enum_class=MetadataControlItemAction.Action,
    _default_raw_data="keep"
)
