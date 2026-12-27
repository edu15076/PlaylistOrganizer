import re
from dataclasses import dataclass, fields
from string import Formatter


__all__ = (
    "Naming",
)


@dataclass(frozen=True)
class Naming:
    """How the groups are named, each `/` separates a folder from what is inside it"""
    artist: str = "{artist}"
    album: str = "{artist}/({year}) {album}"
    incomplete: str = " *"
    genre: str = "{genre}"
    subgenre: str = "{genre}/{subgenre}"
    pure: str = " (Pure)"

    @classmethod
    def allowed_fields(cls) -> dict[str, set[str]]:
        """What can be between braces in each one"""
        return {
            field.name: cls._fields(field.default) for field in fields(cls)
        }

    @classmethod
    def error_in(cls, name: str, template: str) -> str | None:
        try:
            used = cls._fields(template)
        except ValueError as error:
            return str(error)
        allowed = cls.allowed_fields()[name]
        if unknown := used - allowed:
            return f"{{{sorted(unknown)[0]}}} can't be used here"
        # Without them, different groups would have the same name
        if missing := allowed - used - {"year"}:
            return f"{{{sorted(missing)[0]}}} is missing"
        if name == "pure" and not template:
            return "it can't be empty"
        return None

    @staticmethod
    def _fields(template: str) -> set[str]:
        return {name for _, name, _, _ in Formatter().parse(template)
                if name is not None}

    def artist_parts(self, path: tuple[str, ...]) -> tuple[str, ...]:
        return self._parts(self.artist, artist=path[0])

    def album_parts(self, path: tuple[str, ...]) -> tuple[str, ...]:
        """`path` is as in `Track.album_path`"""
        artist, album = path
        match = re.match(r"\((\d{4})\) (.*)", album, re.DOTALL)
        if match:
            return self._parts(
                self.album, artist=artist, year=match[1], album=match[2])
        without_year = re.sub(r"[(\[]?\{year\}[)\]]?[\s-]*", "", self.album)
        return self._parts(without_year, artist=artist, album=album)

    def genre_parts(self, path: tuple[str, ...]) -> tuple[str, ...]:
        if len(path) == 1:
            return self._parts(self.genre, genre=path[0])
        return self._parts(self.subgenre, genre=path[0], subgenre=path[-1])

    @staticmethod
    def _parts(template: str, **values: str) -> tuple[str, ...]:
        # Splits first, because the values may have a "/", as in AC/DC
        return tuple(part.format(**values) for part in template.split("/") if part)
