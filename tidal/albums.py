"""
Playlists of the albums saved in the TIDAL collection, to listen to them before they are
classified. They become the playlist of the album when it is classified.
"""
import argparse
import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from local.adapter import LocalAdapter
from playlist_organizer.index import FolderIndex
from playlist_organizer.metadata.items import MetadataControlItemAction
from playlist_organizer.models import Container, Track
from playlist_organizer.settings import MUSICBEE_GENRES, env
from playlist_organizer.writer import ServiceWriter
from tidal.adapter import TidalAdapter
from tidal.client import TidalClient
from tidal.document import Document
from tidal.folders import is_to_listen


@dataclass(frozen=True)
class Album:
    id: str
    title: str
    artist: str
    year: str

    @property
    def name(self) -> str:
        year = f"({self.year}) " if self.year else ""
        return f"{self.artist}/{year}{self.title}"


class SavedAlbums:
    _description = "action=override type=album"

    def __init__(
            self,
            client: TidalClient,
            playlists: list[Container],
            library: Iterable[Track] = ()
    ):
        self._client = client
        self._library: dict[tuple[str, ...], set[str]] = defaultdict(set)
        for track in library:
            if track.metadata.item__isrc:
                self._library[track.album_path].add(
                    track.metadata.item__isrc.data.upper())
        self._names = {ServiceWriter._normalized(p.name) for p in playlists}
        # The ones made by hand may have only the album title
        self._handmade = {
            self._title(p.name): p.id for p in playlists
            if p.metadata.item__action.data == MetadataControlItemAction.Action.KEEP}

    def new(self) -> list[Album]:
        """The ones without a playlist and that aren't in the library"""
        albums = {}
        for album in self._all():
            name = ServiceWriter._normalized(album.name)
            if name not in self._names:
                albums.setdefault(name, album)
        return [album for album in albums.values()
                if not self._is_handmade(album) and not self._is_owned(album)]

    @staticmethod
    def _title(name: str) -> str:
        """Without the edition, as in Core (2017 Remaster)"""
        return ServiceWriter._normalized(re.sub(r"[(\[].*?[)\]]", "", name))

    def _is_handmade(self, album: Album) -> bool:
        """The title alone may be of another artist, so the tracks are compared"""
        playlist_id = self._handmade.get(self._title(album.title))
        if playlist_id is None:
            return False
        track_ids = {item["id"] for item in self._client.album_items(album.id)}
        return any(item["id"] in track_ids
                   for item in self._client.playlist_items(playlist_id))

    def _is_owned(self, album: Album) -> bool:
        """
        The name may be different, or the edition may have more tracks, so it is owned
        when most of an album of the library is in it
        """
        if not self._library:
            return False
        track_ids = [item["id"] for item in self._client.album_items(album.id)]
        isrcs = {
            track["attributes"]["isrc"].upper()
            for document in self._client.tracks(track_ids) for track in document["data"]
        }
        return any(len(isrcs & owned) * 2 > len(owned)
                   for owned in self._library.values())

    def create_playlist(self, album: Album) -> int:
        track_ids = [item["id"] for item in self._client.album_items(album.id)]
        if track_ids:
            playlist_id = self._client.create_playlist(album.name, self._description)
            self._client.add_tracks(playlist_id, track_ids)
        return len(track_ids)

    def _all(self) -> list[Album]:
        return [
            Album(
                id=album["id"],
                title=album["attributes"]["title"],
                artist=next((artist["attributes"]["name"] for artist
                             in document.related(album, "artists")), "Unknown Artist"),
                year=(album["attributes"].get("releaseDate") or "")[:4],
            )
            for document in map(Document, self._client.saved_albums())
            for album in document.data
        ]


def downloaded(playlists: list[Container], library: LocalAdapter) -> list[Container]:
    """The ones that were waiting and are already in the computer"""
    names = {ServiceWriter._normalized(view.name)
             for view in FolderIndex().nested_views(library.tracks())}
    return [playlist for playlist in playlists if is_to_listen(playlist)
            and ServiceWriter._normalized(playlist.name) in names]


def main(argv: list[str] = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="tidal.albums", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", help="creates a playlist for each new album")
    new.add_argument("--apply", action="store_true",
                     help="really creates, otherwise it only shows")
    commands.add_parser(
        "downloaded", help="shows the ones that are already in the computer")
    args = parser.parse_args(argv)

    adapter = TidalAdapter()
    playlists = list(adapter.reader.containers())
    library = LocalAdapter(Path(env("MUSIC_LIBRARY")), MUSICBEE_GENRES)
    if args.command == "downloaded":
        found = downloaded(playlists, library)
        for playlist in found:
            print(f"{playlist.name}  https://tidal.com/playlist/{playlist.id}")
        print(f"{len(found)} playlists to move to the Queue")
        return

    saved = SavedAlbums(adapter._client, playlists, library.tracks())
    albums = saved.new()
    for album in albums:
        if args.apply:
            print(f"{album.name}  (+{saved.create_playlist(album)})")
        else:
            print(album.name)
    print(f"{len(albums)} new albums" + (
        "" if args.apply else ", nothing was created (use --apply to create)"))


if __name__ == "__main__":
    main()
