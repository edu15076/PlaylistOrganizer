import json

import pytest

from local.adapter import LocalAdapter
from local.writer import WriteMode
from playlist_organizer.index import AllIndex, FolderIndex, GenreIndex
from playlist_organizer.organizer import Organizer
from playlist_organizer.writer import ServiceWriter
from tests.conftest import create_flac
from tests.fakes import FakeResponse


INDEXES = FolderIndex(), GenreIndex()
SERVICES = ("tidal", "spotify")


@pytest.fixture(params=SERVICES)
def service(request):
    """The adapter and what is behind it, every test must work in the same way"""
    state = {"tidal": "tidal_session", "spotify": "spotify_client"}[request.param]
    return request.getfixturevalue(request.param), request.getfixturevalue(state)


def organize(source, target, *indexes, dry_run=False):
    results = Organizer(source, target).organize(*indexes, dry_run=dry_run)
    return {result.name: result for result in results}


def test_library_to_service(local, service):
    adapter, state = service
    results = organize(local, adapter, *INDEXES)
    assert state.names() == {
        "Death": ["1", "2"],  # The second has no ISRC, it is found by the name
        "Wage": ["3"],
        "Death/(1991) Human": ["1", "2"],
        "Wage/(2020) Core: Deluxe *": ["3"],
        "Metal": ["1", "2", "3"],
        "Metal/Death Metal": ["1", "2", "3"],
        "Metal/Deathcore": ["3"],  # Once, even being in two genres
        "Metal/Technical Death Metal": ["1", "2"],
        "Metal/Metalcore": ["3"],
    }
    assert {result.action for result in results.values()} == {"create"}


def test_dry_run_changes_nothing(local, service):
    adapter, state = service
    results = organize(local, adapter, *INDEXES, dry_run=True)
    assert len(results) == 9
    assert state.names() == {}


def test_second_time_gives_the_same(local, service):
    adapter, state = service
    organize(local, adapter, *INDEXES)
    before = state.names()
    results = organize(local, adapter, *INDEXES)
    assert state.names() == before
    assert {(r.action, r.added) for r in results.values()} == {("override", 0)}


def test_action_of_the_playlist_is_respected(local, service):
    adapter, state = service
    state.add_playlist("Metal", "my own list", ["3"])
    state.add_playlist("Death", "action=update", ["3", "2"])
    state.add_playlist("Wage", "action=override", ["1", "2", "1"])
    organize(local, adapter, *INDEXES)
    assert state.names()["Metal"] == ["3"]
    assert state.names()["Death"] == ["3", "2", "1"]
    assert state.names()["Wage"] == ["3"]


def test_generated_playlist_is_renamed(local, service):
    adapter, state = service
    state.add_playlist("Metal/deathcore", "action=override", ["1"])
    state.add_playlist("Wage/(2020) Core: Deluxe", "action=override", ["3"])
    state.add_playlist("Death", "action=override", [])
    state.add_playlist("Death", "my own list", ["3"])
    state.add_playlist("metal", "my own list", ["3"])
    organize(local, adapter, *INDEXES)
    names = [playlist["name"] for playlist in state.playlists.values()]
    assert "Metal/deathcore" not in names and names.count("Metal/Deathcore") == 1
    assert "Wage/(2020) Core: Deluxe" not in names
    assert names.count("Death") == 2
    assert state.names()["Death"] == ["3"]  # The last one, that was made by hand
    assert state.names()["metal"] == ["3"]


def test_recording_in_many_albums(local, service):
    adapter, state = service
    state.catalog = {"9": ("Flattening", "US0000000001", "Death", "Best of", 1, 1),
                     **state.catalog}
    organize(local, adapter, FolderIndex())
    assert state.names()["Death"] == ["1", "2"]


@pytest.mark.parametrize("name, found, expected", [
    ("Suite, L. 75: 3. Clair de lune", "Debussy: Suite, L. 75: III. Clair de lune", True),
    ('Études: No. 3 "La Campanella"', 'Liszt: Etudes: No. 3 in G "La Campanella"', True),
    ("Prelude No. 1", "Chopin: Prelude No. 2", False),
    ("Hollow", "Hollow (Live)", False),
    ("Hollow", "Hollow: Live", False),
])
def test_same_name(name, found, expected):
    assert ServiceWriter._is_same_name(name, found) == expected


def test_service_is_its_own_source(service):
    adapter, state = service
    state.add_playlist("in", "process=True tags=Metal{Death}", ["1", "2"])
    state.add_playlist("in 2", "process=True tags=Metal{Black}", ["2"])
    state.add_playlist("ignored", "tags=Pop", ["3"])
    organize(adapter, adapter, GenreIndex())
    names = state.names()
    assert names["Metal/Death"] == ["1", "2"]
    assert names["Metal/Black"] == ["2"]
    assert names["Metal/Death (Pure)"] == ["1"]
    assert "Pop" not in names


def test_track_that_does_not_exist(local, service):
    adapter, state = service
    state.catalog = {"3": state.catalog["3"]}
    results = organize(local, adapter, FolderIndex())
    assert "Death" not in state.names()
    assert [track.name for track in results["Death"].missing] == [
        "Flattening", "Suicide Machine"]


def test_between_services(spotify, spotify_client, tidal, tidal_session):
    spotify_client.add_playlist("in", "process=True tags=Metal{Death}", ["2", "1"])
    tidal_session.catalog = {
        f"t{id}": track for id, track in tidal_session.catalog.items()}
    organize(spotify, tidal, GenreIndex())
    assert tidal_session.names() == {
        "Metal": ["t1", "t2"], "Metal/Death": ["t1", "t2"]}


def test_spotify_old_item_key(spotify, spotify_client):
    spotify_client.item_key = "track"
    spotify_client.add_playlist("in", "process=True", ["1"])
    assert [track.id for track in spotify.tracks()] == ["1"]


def test_tidal_track_position_and_pages(tidal, tidal_session):
    tidal_session.add_playlist("in", "process=True", ["3", "2", "1"])
    tracks = {track.id: track for track in tidal.tracks()}
    assert len(tracks) == 3
    assert tracks["2"].metadata.item__track_number.data == 2
    assert tracks["2"].album_path == ("Death", "(1991) Human")


def test_tidal_retries(tidal, tidal_session):
    tidal_session.failures = [
        FakeResponse(401), FakeResponse(429, headers={"Retry-After": "0"})]
    assert len(tidal.tracks()) == 0
    assert tidal._client._auth.refreshed == 1


def files(folder):
    return sorted(
        path.relative_to(folder).as_posix()
        for path in folder.rglob("*") if path.is_file())


def test_library_to_folders(local, library, tmp_path):
    before = files(library)
    organize(local, local, *INDEXES)
    human = ["1. Flattening.flac", "1. Flattening.lrc", "2. Suicide Machine.flac",
             "cover.jpg"]
    hollow = "Wage/(2020) Core - Deluxe/CD 2/1. Hollow.flac"
    assert files(tmp_path / "output") == sorted([
        *(f"Artists/Death/(1991) Human/{name}" for name in human),
        f"Artists/{hollow}",
        *(f"Genres/Metal/Death Metal/Technical Death Metal/Death/(1991) Human/{name}"
          for name in human),
        f"Genres/Metal/Death Metal/Deathcore/{hollow}",
        f"Genres/Metal/Metalcore/Deathcore/{hollow}",
    ])
    assert files(library) == before
    assert (tmp_path / "output" / "Artists" / hollow).samefile(
        library / "Wage" / "Core" / "CD 2" / "1. Hollow.flac")


def test_folders_dry_run_and_repetition(local, tmp_path):
    planned = organize(local, local, *INDEXES, dry_run=True)
    assert not (tmp_path / "output").exists()
    written = organize(local, local, *INDEXES)
    assert planned == written
    again = organize(local, local, *INDEXES)
    assert {(r.action, r.added, len(r.notes)) for r in again.values()} == {
        ("keep", 0, 0)}


def test_existing_file_is_not_overwritten(local, tmp_path):
    target = tmp_path / "output/Artists/Death/(1991) Human/1. Flattening.flac"
    target.parent.mkdir(parents=True)
    target.write_text("other")
    results = organize(local, local, FolderIndex())
    assert target.read_text() == "other"
    assert len(results["Artists/Death/(1991) Human"].notes) == 1


def test_copy_mode(library, genres, tmp_path):
    adapter = LocalAdapter(library, genres, tmp_path / "copy", WriteMode.COPY)
    organize(adapter, adapter, FolderIndex())
    copy = tmp_path / "copy/Artists/Death/(1991) Human/1. Flattening.flac"
    assert not copy.samefile(library / "Death/Human/1. Flattening.flac")


def test_output_inside_the_library_is_refused(library, genres):
    adapter = LocalAdapter(library, genres, library / "output")
    with pytest.raises(ValueError):
        adapter.writer


def test_service_classification_in_the_computer(local, tidal, tidal_session, tmp_path):
    tidal_session.add_playlist("in", "process=True tags=Best", ["1"])
    organize(tidal, local, GenreIndex())
    assert "Genres/Best/Death/(1991) Human/1. Flattening.flac" in files(
        tmp_path / "output")


def test_artist_with_different_cases(local, library, service):
    adapter, state = service
    create_flac(library / "WAGE" / "Other" / "1.flac", title="Hollow", artist="WAGE",
                albumartist="WAGE", album="Other", date="2021", genre=["Metal"])
    organize(local, adapter, FolderIndex())
    assert len([name for name in state.names() if name.lower() == "wage"]) == 1


def test_version_chosen_by_hand(local, service, tmp_path, monkeypatch):
    adapter, state = service
    path = tmp_path / "versions.json"
    path.write_text(json.dumps({adapter.name: {"Death - Human - Flattening": "3"}}))
    monkeypatch.setattr("playlist_organizer.writer.abstract.VERSIONS_PATH", path)
    organize(local, adapter, FolderIndex())
    assert state.names()["Death"] == ["3", "2"]


@pytest.mark.parametrize("existing, is_same", [
    ("Death/(1990) Human (Deluxe Reissue) *", True),
    ("Death/Human [2011 Remaster]", True),
    ("Death/(1991) Human - Reissue", True),
    ("Death/(1991) Human (Live)", False),
    ("Other/(1991) Human", False),
])
def test_other_edition_is_the_same_album(local, service, existing, is_same):
    adapter, state = service
    state.add_playlist(existing, "action=override", ["3"])
    results = organize(local, adapter, FolderIndex())
    assert ("Death/(1991) Human" not in state.names()) == is_same
    assert state.names()[existing] == ["3"]
    assert bool(results["Death/(1991) Human"].notes) == is_same


def test_without_pure_genres(service):
    adapter, state = service
    state.add_playlist("a", "process=True tags=Metal{Death}", ["1", "2"])
    state.add_playlist("b", "process=True tags=Metal{Black}", ["2"])
    organize(adapter, adapter, GenreIndex(has_pure=False))
    assert not [name for name in state.names() if "Pure" in name]


def test_all_the_tracks_together(local, tidal, tidal_session, tmp_path):
    organize(local, tidal, AllIndex())
    assert tidal_session.names() == {"All in One Place": ["1", "2", "3"]}
    assert organize(local, tidal, AllIndex())["All in One Place"].added == 0

    organize(local, local, AllIndex())
    assert (tmp_path / "output" / "Playlists" / "All in One Place" / "Death"
            / "(1991) Human" / "1. Flattening.flac").exists()
