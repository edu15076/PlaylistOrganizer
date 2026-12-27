"""
Shows the folder of each playlist that is out of any folder in TIDAL.
Moving is done by hand: the official API refuses folders and the site blocks robots.
"""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

from file.adapter import FileAdapter
from file.document import FileError
from playlist_organizer.index import FolderIndex, GenreIndex, PlaylistIndex
from playlist_organizer.metadata.items import MetadataControlItemAction
from playlist_organizer.models import Container
from playlist_organizer.organizer import Organizer
from playlist_organizer.settings import MUSICBEE_GENRES
from tidal.adapter import TidalAdapter


# Genres that share the folders "Rock/Genres" and "Rock/Albums".
# Each one of the others has its own folder
MAIN_GENRES = {"Rock", "Metal"}
TO_LISTEN = "Listen Later"


def is_to_listen(playlist: Container) -> bool:
    """Made by `tidal.albums`, and that wasn't classified yet"""
    return (
        playlist.metadata.item__action.data == MetadataControlItemAction.Action.OVERRIDE
        and playlist.metadata.item__type.data == "album"
        and not playlist.metadata.item__tags
    )


def folder_of(playlist: Container) -> str | None:
    """Where a playlist made by this app goes, or None when it isn't known"""
    if is_to_listen(playlist):
        return TO_LISTEN

    genres = [path[0] for path in playlist.metadata.item__tags.data.paths()]
    if not genres:
        return None

    genre = playlist.name.removesuffix(" (Pure)").split("/")[0]
    if genre in genres:
        return "Rock/Genres" if genre in MAIN_GENRES else genre
    return "Rock/Albums" if MAIN_GENRES.intersection(genres) else genres[0]


def file_folders(file: FileAdapter, adapter: TidalAdapter) -> dict[str, str]:
    """The folder of each playlist that has something of the file, by its id"""
    views = Organizer(file, adapter).views(
        FolderIndex(), GenreIndex(), PlaylistIndex())
    playlists = adapter.reader.containers()
    return {
        playlist.id: view.location for view in views if view.location
        and (playlist := adapter.writer.container_of(view, playlists))
    }


def pending_moves(
        adapter: TidalAdapter, folders: dict[str, str] = None
) -> dict[str, list[Container]]:
    """
    `folders` has the ones that were chosen in a file. The albums in it are shown
    even if they are in a folder, because they were in the Queue.
    """
    folders = folders or {}
    loose = adapter.loose_playlists()
    moves = defaultdict(list)
    for playlist in adapter.reader.containers():
        is_queued = (playlist.id in folders
                     and playlist.metadata.item__type.data == "album")
        if playlist.id not in loose and not is_queued:
            continue
        if folder := folders.get(playlist.id) or folder_of(playlist):
            moves[folder].append(playlist)
    return moves


def main(argv: list[str] = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="tidal.folders", description=__doc__)
    parser.add_argument("--file", type=Path,
                        help="organization file whose folders are used instead of the default ones")
    args = parser.parse_args(argv)
    adapter = TidalAdapter()
    try:
        folders = args.file and file_folders(
            FileAdapter(args.file, MUSICBEE_GENRES), adapter)
    except (FileError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from error
    moves = pending_moves(adapter, folders)

    for folder in sorted(moves):
        print(folder)
        for playlist in sorted(moves[folder], key=lambda playlist: playlist.name):
            print(f"  {playlist.name}  https://tidal.com/playlist/{playlist.id}")
    print(f"{sum(map(len, moves.values()))} playlists to move")


if __name__ == "__main__":
    main()
