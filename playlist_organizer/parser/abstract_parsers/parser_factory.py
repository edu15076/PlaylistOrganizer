from abc import ABC

from .parser import ItemParser, KeyType
from .mixins import *
from ...metadata.items.abstract.metadata_item import ItemData

__all__ = (
    "ItemParserFactory",
    "BoolParserFactory",
    "IntParserFactory",
    "StringParserFactory",
    "TagTreeParserFactory",
    "DateParserFactory",
    "EnumParserFactory",
)


class ItemParserFactory(ABC):
    _mixin: type

    def __init__(
            self,
            data_cls: type[ItemData],
            **kwargs
    ):
        self._data_class = data_cls
        self._kwargs = kwargs
        self._parser_class = self.factor()

    def factor(self) -> type[ItemParser]:
        class _ItemParser(self._mixin, ItemParser):
            _data_cls = self._data_class

        for key, value in self._kwargs.items():
            setattr(_ItemParser, key, value)

        return _ItemParser

    def __call__(self, data_path: tuple[KeyType, ...]) -> ItemParser:
        """Lets a factory be used in a `_data_structure` as if it was the class"""
        return self._parser_class(data_path)


class BoolParserFactory(ItemParserFactory):
    _mixin = BoolParserMixin


class IntParserFactory(ItemParserFactory):
    _mixin = IntParserMixin


class StringParserFactory(ItemParserFactory):
    _mixin = StringParserMixin


class TagTreeParserFactory(ItemParserFactory):
    _mixin = TagTreeParserMixin


class DateParserFactory(ItemParserFactory):
    _mixin = DateParserMixin


class EnumParserFactory(ItemParserFactory):
    _mixin = EnumParserMixin
