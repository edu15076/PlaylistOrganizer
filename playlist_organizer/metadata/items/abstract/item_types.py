from abc import ABC

from .metadata_item import ItemData


__all__ = (
    "MetadataControlItem",
    "MetadataAttributeItem",
    "MetadataClassificationItem",
)


class MetadataControlItem(ItemData, ABC):
    def __or__(self, other: 'MetadataControlItem') -> 'MetadataControlItem':
        return self

    def __and__(self, other: 'MetadataControlItem') -> 'MetadataControlItem':
        return self


class MetadataAttributeItem(ItemData, ABC):
    """
    This is constant classification for the data and is not modified at all
    """

    def __or__(self, other: 'MetadataAttributeItem') -> 'MetadataAttributeItem':
        """
        Filled data comes first, then the more specialized one in the subclass tree
        """
        if not other:
            return self
        if not self:
            return other
        if type(other) is not type(self) and isinstance(other, type(self)):
            return other
        return self

    def __and__(self, other: 'MetadataAttributeItem') -> 'MetadataAttributeItem':
        if self.data == other.data:
            return self
        return self.__class__(None)


class MetadataClassificationItem(ItemData, ABC):
    """
    This is data classification that can be intersected or united
    """

    def __or__(self, other: 'MetadataClassificationItem'
               ) -> 'MetadataClassificationItem':
        if self.name != other.name:
            raise ValueError
        if not other:
            return self
        return self.__class__(self.data | other.data)

    def __and__(self, other: 'MetadataClassificationItem'
                ) -> 'MetadataClassificationItem':
        if self.name != other.name or other is None:
            raise ValueError
        return self.__class__(self.data & other.data)
