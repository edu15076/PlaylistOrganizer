import datetime

import pytest

from local.hierarchy import GenreHierarchy
from playlist_organizer.metadata.items import *
from playlist_organizer.models import TracksManager
from playlist_organizer.parser import BASE_DATA_KEY
from playlist_organizer.parser.abstract_parsers.tag_tree import TagTree
from playlist_organizer.parser.description import parse_description
from spotify.parser import SpotifyPlaylistParser, SpotifyTrackParser
from tests.fakes import FakeSpotify
from tests.conftest import CATALOG

NOTEBOOK_TREE = (
    "Favorite{&Metal/Death Metal,&Metal},"
    "Metal{Death Metal{Blackned Death},Black Metal}"
)


def parse_track(id: str, description: str = ""):
    return SpotifyTrackParser().parse(
        FakeSpotify(CATALOG)._track(id) | {BASE_DATA_KEY: {"description": description}})


def test_tag_tree_operations_from_the_notebook():
    a = TagTree(NOTEBOOK_TREE)
    b = TagTree("Favorite{&Metal},Metal{Black Metal,&Other/Glam Metal},"
                "Other{Glam Metal}")
    assert a & b == TagTree("Metal{Black Metal},Favorite{&Metal}")
    assert TagTree(str(a | b)) == a | b


def test_tag_tree_paths():
    tree = TagTree("Metal{Death Metal{Slam},Black Metal},Rock")
    assert tree.paths(leaves_only=True) == [
        ("Metal", "Death Metal", "Slam"), ("Metal", "Black Metal"), ("Rock",)]
    assert ("Metal", "Death Metal") in tree.paths()
    assert TagTree.from_paths(tree.paths()) == tree


def test_description_is_read_back():
    raw = {"id": "1", "name": "x", "description":
           f'my text action=update process=True tags="{NOTEBOOK_TREE}" artist="A = B"'}
    metadata = SpotifyPlaylistParser().parse(raw)
    assert metadata.item__action.data == MetadataControlItemAction.Action.UPDATE
    assert metadata.item__artist.data == "A = B"
    again = SpotifyPlaylistParser().parse(raw | {"description": str(metadata)})
    assert again == metadata


def test_description_is_unescaped():
    assert parse_description("tags=&quot;A{&amp;B},B&quot;") == {"tags": "A{&B},B"}


@pytest.mark.parametrize("description", ["", None, "Only a text", "= a=\"b"])
def test_playlists_of_the_user_are_kept(description):
    metadata = SpotifyPlaylistParser().parse(
        {"id": "1", "name": "x", "description": description})
    assert not metadata.item__process
    assert metadata.item__action.data == MetadataControlItemAction.Action.KEEP


def test_description_is_more_relevant_than_the_track():
    metadata = parse_track("1", 'album="True Album" release_date=1980')
    assert metadata.item__album.data == "True Album"
    assert metadata.item__release_date.data == datetime.date(1980, 1, 1)
    assert metadata.item__artist.data == "Death"
    assert metadata.item__track_name.data == "Flattening"
    assert metadata.item__track_id.data == "1"


def test_union_and_intersection_of_tracks():
    a = parse_track("1", "tags=Metal{Death},Rock complete=True")
    b = parse_track("2", "tags=Metal{Death,Black} complete=True")
    common = a & b
    assert common.item__tags.data == TagTree("Metal{Death}")
    assert common.item__album.data == "Human"
    assert common.item__complete
    assert not common.item__track_name  # They are different

    same = a | parse_track("1", 'tags=Jazz album="Other Name"')
    assert same.item__tags.data == TagTree("Metal{Death},Rock,Jazz")
    assert same.item__album.data == "Other Name"

    override = parse_track("1", "tags=Pop override_metadata=True")
    assert (a | override).item__tags.data == TagTree("Pop")


def test_genre_hierarchy(genres):
    hierarchy = GenreHierarchy(genres)
    assert hierarchy.tag_tree(["Deathcore", "Metalcore", "Metal"]) == TagTree(
        "Metal{Metalcore{Deathcore}}")
    assert hierarchy.tag_tree(["Deathcore; Metalcore", "Death Metal", "Metal"]) == (
        TagTree("Metal{Metalcore{Deathcore},Death Metal{Deathcore}}"))
    # A missing parent is added and an unknown genre is kept
    assert hierarchy.tag_tree(["Folk Rock", "Rock", "New"]) == TagTree(
        "Rock{Folk & Acoustic{Folk Rock}},New")


def test_empty_manager():
    assert len(TracksManager()) == 0
