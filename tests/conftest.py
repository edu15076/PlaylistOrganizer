from pathlib import Path

import pytest

from local.adapter import LocalAdapter
from spotify.adapter import SpotifyAdapter
from tests.fakes import FakeAuth, FakeSpotify, FakeTidalSession
from tidal.adapter import TidalAdapter
from tidal.client import TidalClient


GENRES = """\
Metal::genre

    Death Metal::genre
        Technical Death Metal::genre
        Deathcore::genre
    Metalcore::genre
        Deathcore::genre
Rock::genre
    Folk & Acoustic::genre
        Folk Rock::genre
"""

# Track id in the services: (title, isrc, artist, album, disc, number)
CATALOG = {
    "1": ("Flattening", "US0000000001", "Death", "Human", 1, 1),
    "2": ("Suicide Machine", "US0000000002", "Death", "Human", 1, 2),
    "3": ("Hollow", "US0000000003", "Wage", "Core", 1, 1),
}


def create_flac(path: Path, **tags) -> None:
    """The smallest valid file: a STREAMINFO block with 44.1 kHz and 16 bits, and the tags"""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream_info = (
        b"\x10\x00\x10\x00" + bytes(6) + bytes.fromhex("0ac442f000000000") + bytes(16))
    comments = [
        f"{key.upper()}={value}".encode()
        for key, values in tags.items()
        for value in ([values] if isinstance(values, str) else values)
    ]
    vorbis = _sized(b"tests") + len(comments).to_bytes(4, "little")
    vorbis += b"".join(map(_sized, comments))
    path.write_bytes(
        b"fLaC" + b"\x00" + len(stream_info).to_bytes(3, "big") + stream_info
        + b"\x84" + len(vorbis).to_bytes(3, "big") + vorbis)


def _sized(data: bytes) -> bytes:
    return len(data).to_bytes(4, "little") + data


@pytest.fixture
def genres(tmp_path) -> Path:
    path = tmp_path / "Genres.txt"
    path.write_text(GENRES, encoding="utf-8-sig")
    return path


@pytest.fixture
def library(tmp_path) -> Path:
    library = tmp_path / "library"
    human = library / "Death" / "Human"
    technical = ["Technical Death Metal", "Death Metal", "Metal"]
    create_flac(human / "1. Flattening.flac", title="Flattening", artist="Death",
                albumartist="Death", album="Human", date="1991-10-22", tracknumber="1",
                discnumber="1", tracktotal="2", isrc="US0000000001", genre=technical)
    create_flac(human / "2. Suicide Machine.flac", title="Suicide Machine",
                artist="Death", albumartist="Death", album="Human", date="1991-10-22",
                tracknumber="2", discnumber="1", tracktotal="2", genre=technical)
    (human / "1. Flattening.lrc").write_text("lyrics")
    (human / "cover.jpg").write_text("cover")
    create_flac(library / "Wage" / "Core" / "CD 2" / "1. Hollow.flac", title="Hollow",
                artist="Wage", albumartist="Wage", album="Core: Deluxe", date="2020",
                tracknumber="1/9", discnumber="2/2", isrc="US0000000003",
                genre=["Deathcore", "Metalcore", "Death Metal", "Metal"])
    return library


@pytest.fixture
def local(library, genres, tmp_path) -> LocalAdapter:
    return LocalAdapter(library, genres, tmp_path / "output")


@pytest.fixture
def tidal_session() -> FakeTidalSession:
    return FakeTidalSession(dict(CATALOG))


@pytest.fixture
def tidal(tidal_session) -> TidalAdapter:
    adapter = TidalAdapter()
    adapter._client = TidalClient(FakeAuth(), tidal_session)
    adapter._client._min_interval = 0
    return adapter


@pytest.fixture
def spotify_client() -> FakeSpotify:
    return FakeSpotify(dict(CATALOG))


@pytest.fixture
def spotify(spotify_client) -> SpotifyAdapter:
    adapter = SpotifyAdapter()
    adapter._client = spotify_client
    return adapter
