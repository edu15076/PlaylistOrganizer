import datetime
from abc import ABC
from enum import Enum

from .tag_tree import TagTree

__all__ = (
    "BoolParserMixin",
    "IntParserMixin",
    "StringParserMixin",
    "TagTreeParserMixin",
    "DateParserMixin",
    "EnumParserMixin",
)


class BoolParserMixin(ABC):
    _default_raw_data = "false"

    def _parse_data(self, raw_data: str) -> bool:
        return str(raw_data).lower() == "true"


class IntParserMixin(ABC):
    _default_raw_data = "1"

    def _parse_data(self, raw_data: str | int) -> int:
        """Accepts the "number/total" form used by audio files"""
        try:
            return int(str(raw_data).split("/")[0])
        except ValueError:
            return int(self._default_raw_data)


class StringParserMixin(ABC):
    _default_raw_data = ""

    def _parse_data(self, raw_data: str) -> str:
        return str(raw_data)


class TagTreeParserMixin(ABC):
    _default_raw_data: str = ""

    def _parse_data(self, raw_data: str) -> TagTree:
        return TagTree(raw_data)


class DateParserMixin(ABC):
    _default_raw_data = ""

    def _parse_data(self, raw_data: str) -> datetime.date | None:
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.datetime.strptime(str(raw_data), fmt).date()
            except ValueError:
                pass
        return None


class EnumParserMixin(ABC):
    _enum_class: type[Enum]
    _default_raw_data: str

    def _parse_data(self, raw_data: str) -> Enum:
        members = self._enum_class.__members__
        return members.get(raw_data.upper(), members[self._default_raw_data.upper()])
