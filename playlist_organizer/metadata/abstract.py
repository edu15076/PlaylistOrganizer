from abc import ABC

from playlist_organizer.metadata.items.abstract.metadata_item import ItemData


class Metadata(ABC):
    _required_metadata_items: set[type[ItemData]]
    _str_filter_out: set[type[ItemData]] = set()

    def __init__(self, *metadata_items: ItemData):
        self.items = {item.name: item for item in metadata_items}
        self._assert_all_required_metadata_items_present()
        self._assert_no_extra_metadata_is_present()
        self._add_attrs_from_items()

    def _assert_all_required_metadata_items_present(self) -> None:
        for item_type in self._required_metadata_items:
            if item_type.name not in self.items:
                raise ValueError(f"{item_type.name} is not present in the metadata.")

    def _assert_no_extra_metadata_is_present(self) -> None:
        for item in self.items.values():
            if not self._accepts(item):
                raise ValueError(f"{item.name} shouldn't be present in the metadata.")

    def _add_attrs_from_items(self):
        for name, item in self.items.items():
            setattr(self, f"item__{name}", item)

    @classmethod
    def _accepts(cls, item: ItemData) -> bool:
        return isinstance(item, tuple(cls._required_metadata_items))

    def __eq__(self, other: 'Metadata') -> bool:
        if not isinstance(other, Metadata):
            return NotImplemented
        return self.items == other.items

    def __str__(self, join_value: str = ' ', filter: bool = True):
        filter_out = tuple(self._str_filter_out) if filter else ()

        return join_value.join(
            item_str
            for item_str in (
                str(item) for item in self.items.values()
                if not isinstance(item, filter_out)
            )
            if item_str
        )

    def __repr__(self):
        return f"{self.__class__.__name__}(items=[{self.__str__(', ', False)}])"
