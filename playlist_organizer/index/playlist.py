__all__ = (
    "PlaylistIndex",
)


class PlaylistIndex:
    """
    The playlists as they are, with their names and order. They aren't made from the
    tracks as in the other indexes, the adapter gives them.
    """
    name = "playlist"
