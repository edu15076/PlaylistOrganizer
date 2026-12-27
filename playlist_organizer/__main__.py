import argparse
import sys
from fnmatch import fnmatch
from pathlib import Path

from file.document import FileError
from playlist_organizer.adapter import Adapter
from playlist_organizer.index import (
    AllIndex, FolderIndex, GenreIndex, PlaylistIndex
)
from playlist_organizer.organizer import Organizer
from playlist_organizer.settings import MUSICBEE_GENRES, PURE_GENRES, env


INDEXES = {index.name: index for index in (
    AllIndex(), FolderIndex(), GenreIndex(PURE_GENRES), PlaylistIndex())}


def create_spotify(args: argparse.Namespace) -> Adapter:
    from spotify.adapter import SpotifyAdapter
    return SpotifyAdapter()


def create_tidal(args: argparse.Namespace) -> Adapter:
    from tidal.adapter import TidalAdapter
    return TidalAdapter()


def create_file(args: argparse.Namespace) -> Adapter:
    from file.adapter import FileAdapter
    if args.file is None:
        raise SystemExit("--file is needed to use an organization file")
    if args.source == args.target:
        raise SystemExit("The file can't be the source and the target")
    return FileAdapter(args.file, MUSICBEE_GENRES)


def create_local(args: argparse.Namespace) -> Adapter:
    from local.adapter import LocalAdapter
    from local.writer import WriteMode
    return LocalAdapter(
        library=args.library or Path(env("MUSIC_LIBRARY")),
        genres=MUSICBEE_GENRES,
        output=args.output,
        mode=WriteMode(args.mode),
    )


ADAPTERS = {
    "file": create_file,
    "local": create_local,
    "spotify": create_spotify,
    "tidal": create_tidal,
}


def parse_args(argv: list[str] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="playlist_organizer",
        description="Classifies tracks by folder or by genre in any service",
    )
    parser.add_argument("--source", choices=ADAPTERS, default="local",
                        help="where the tracks and their genres are read")
    parser.add_argument("--target", choices=ADAPTERS, required=True,
                        help="where the result is written")
    parser.add_argument("--index", choices=INDEXES, nargs="+",
                        help="types of classification, or the playlists as they are "
                             "(default: folder genre, and playlist when the source "
                             "is a file)")
    parser.add_argument("--only", metavar="PATTERN", default="*",
                        help="only what has this name, as in 'Metal/Black Metal*'")
    parser.add_argument("--apply", action="store_true",
                        help="really writes, otherwise it only shows what would be done")
    parser.add_argument("--library", type=Path,
                        help="local: folder of the musics (default: MUSIC_LIBRARY)")
    parser.add_argument("--file", type=Path,
                        help="file: the organization file, as in library.yaml")
    parser.add_argument("--output", type=Path,
                        help="local: folder where the organized files are created")
    parser.add_argument("--mode", choices=("link", "copy"), default="link",
                        help="local: how the files are created")
    return parser.parse_args(argv)


def main(argv: list[str] = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        run(parse_args(argv))
    except (FileError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from error


def run(args: argparse.Namespace) -> None:
    source = ADAPTERS[args.source](args)
    target = source if args.target == args.source else ADAPTERS[args.target](args)

    results = Organizer(source, target).organize(
        *(INDEXES[name] for name in args.index or source.default_indexes),
        dry_run=not args.apply,
        only=lambda name: fnmatch(name, args.only),
    )

    total = 0
    missing = set()
    for result in results:
        total += 1
        missing.update(result.missing)
        print(f"{result.action:>8}  {result.name}  (+{result.added})"
              + (f"  [{len(result.missing)} missing]" if result.missing else ""))
        for note in result.notes:
            print(f"{'':>10}! {note}")

    if missing:
        print("\nTracks not found:")
        for track in sorted(missing):
            print(f"  {track.artist} - {track.album} - {track.name}")

    print(f"\n{total} groups" + ("" if args.apply else
                                 ", nothing was written (use --apply to write)"))


if __name__ == "__main__":
    main()
