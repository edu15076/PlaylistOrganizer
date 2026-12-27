from abc import abstractmethod, ABC
from collections.abc import Sequence, Mapping
from dataclasses import dataclass
from typing import Any

from playlist_organizer.metadata.abstract import Metadata
from playlist_organizer.metadata.items.abstract.metadata_item import ItemData


__all__ = (
    "KeyType",
    "KeyMapping",
    "KeySequence",
    "KeyClass",
    "ItemParser",
    "Parser",
)


@dataclass(frozen=True)
class KeyType(ABC):
    key: Any

    @abstractmethod
    def get_data(self, data):
        pass

    @abstractmethod
    def is_in(self, data: Any) -> bool:
        pass


@dataclass(frozen=True)
class KeyMapping(KeyType):
    key: Any

    def get_data(self, data: Mapping) -> Any:
        return data[self.key]

    def is_in(self, data: Mapping) -> bool:
        return isinstance(data, Mapping) and self.key in data


@dataclass(frozen=True)
class KeySequence(KeyType):
    key: int

    def get_data(self, data: Sequence) -> Any:
        return data[self.key]

    def is_in(self, data: Sequence) -> bool:
        return isinstance(data, Sequence) and -len(data) <= self.key < len(data)


@dataclass(frozen=True)
class KeyClass(KeyType):
    key: str

    def get_data(self, data) -> Any:
        return getattr(data, self.key)

    def is_in(self, data: Any) -> bool:
        return hasattr(data, self.key)


class ItemParser(ABC):
    _data_cls: type[ItemData]
    _default_raw_data: Any

    def __init__(self, data_path: tuple[KeyType, ...]) -> None:
        self._data_path: tuple[KeyType, ...] = data_path

    @abstractmethod
    def _parse_data(self, raw_data: Any) -> Any:
        pass

    def _parse_valid_data(self, raw_data: Any = None) -> Any:
        if not raw_data:
            raw_data = self._default_raw_data
        return self._parse_data(raw_data)

    def parse(self, raw_data: Any) -> ItemData:
        for key_type in self._data_path:
            if not key_type.is_in(raw_data):
                return self._data_cls(self._parse_valid_data())
            raw_data = key_type.get_data(raw_data)
        return self._data_cls(self._parse_valid_data(raw_data))


class Parser(ABC):
    """
    _data_structure is of the form:
    {
        KeyMapping("some_key"): {
            KeySequence(0): ItemParser class or ItemParserFactory,
            ...
        },
        ...
    }
    TODO: Add Metaclass to assert that structure
    """

    _data_structure: Mapping
    _metadata_class: type[Metadata]

    def parse(self, raw_data: Any) -> Metadata:
        parsed_data = self._parse(self._pre_parse(raw_data), self._data_structure)
        return self._metadata_class(*self._post_parse(parsed_data).values())

    def _pre_parse(self, raw_data: Any) -> Any:
        """This must be implemented if subclass needs extra parsing"""
        return raw_data

    def _post_parse(self, parsed_data: dict[str, ItemData]) -> dict[str, ItemData]:
        """This must be implemented if subclass needs extra parsing"""
        return parsed_data

    def _parse(
            self,
            raw_data: Any,
            data_structure: Mapping,
            data_path: tuple[KeyType, ...] = ()
    ) -> dict[str, ItemData]:
        parsed_data: dict[str, ItemData] = {}

        for key_type, branch in data_structure.items():
            branch_path = data_path + (key_type,)

            if isinstance(branch, Mapping):
                items = self._parse(raw_data, branch, branch_path).values()
            else:
                items = (branch(branch_path).parse(raw_data),)

            for item in items:
                # The union knows which one of the conflicting items is more relevant
                if item.name in parsed_data:
                    item = parsed_data[item.name] | item
                parsed_data[item.name] = item

        return parsed_data
