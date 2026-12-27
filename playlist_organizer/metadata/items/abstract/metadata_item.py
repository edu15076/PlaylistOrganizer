from abc import ABC, abstractmethod


__all__ = (
    'ItemData',
)


class ItemData(ABC):
    name: str  # TODO: Add a Metaclass to assert name is unique and serves as id

    def __init__(self, data) -> None:
        self.data = data

    def __bool__(self) -> bool:
        return bool(self.data)

    def __hash__(self):
        return hash(self.name)

    def __eq__(self, other: 'ItemData') -> bool:
        if not isinstance(other, ItemData):
            raise NotImplementedError
        return self.name == other.name and self.data == other.data

    @abstractmethod
    def __or__(self, other: 'ItemData') -> 'ItemData':
        raise NotImplementedError

    @abstractmethod
    def __and__(self, other: 'ItemData') -> 'ItemData':
        raise NotImplementedError

    def __str__(self):
        data_str = str(self.data).replace('"', "'")
        if ' ' in data_str:
            data_str = '"' + data_str + '"'
        if self:
            return f'{self.name}={data_str}'
        return ""

    def __repr__(self):
        return str(self)
