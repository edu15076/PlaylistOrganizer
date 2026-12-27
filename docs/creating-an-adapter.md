# Creating an adapter

An adapter teaches the program to read from and write to a new place. The classification,
the playlist rules and the command line already exist, so you only write what is specific to
your service.

This guide builds a complete adapter for a small service that keeps everything in a JSON
file. It needs no account, so you can run it and then replace each part with your own.

* [How the parts fit together](#how-the-parts-fit-together)
* [1. The client](#1-the-client)
* [2. The parsers](#2-the-parsers)
* [3. The reader](#3-the-reader)
* [4. The writer](#4-the-writer)
* [5. The adapter](#5-the-adapter)
* [6. Add it to the command line](#6-add-it-to-the-command-line)
* [7. Test it](#7-test-it)
* [Optional behavior](#optional-behavior)
* [Places that aren't a playlist service](#places-that-arent-a-playlist-service)
* [Checklist](#checklist)

## How the parts fit together

| Part    | Responsibility                                      | Base class                       |
|---------|-----------------------------------------------------|----------------------------------|
| Client  | Talks to the service. Knows nothing of this project | None                             |
| Parsers | Tell where each value is in the raw data            | `ContainerParser`, `TrackParser` |
| Reader  | Gives the raw playlists and tracks                  | `ServiceReader`                  |
| Writer  | Finds tracks, and creates and changes playlists     | `ServiceWriter`                  |
| Adapter | Puts the reader and the writer together             | `Adapter`                        |

In the code, a playlist is a *container*. The class diagrams are in
[Architecture](architecture.md#class-diagrams), and each method is in the [reference](reference.md).

The example has this structure:

```
json_service/
    __init__.py        (empty)
    client.py
    parser.py
    reader.py
    writer.py
    adapter.py
```

## 1. The client

If your service has a Python library, use it and skip this step, as `spotify/` does with
`spotipy`. Otherwise, write a small class with only the requests you need, as in
`tidal/client.py`.

`json_service/client.py`

```python
import json
from pathlib import Path


class JsonClient:
    """
    The file has this form:
    {
        "tracks": {"t1": {"id": "t1", "title": ..., "isrc": ..., "artist": ...,
                          "disc": 1, "number": 1,
                          "album": {"title": ..., "artist": ..., "date": ...}}},
        "playlists": {"p1": {"id": "p1", "name": ..., "description": ...,
                             "track_ids": ["t1"]}}
    }
    """

    def __init__(self, path: Path):
        self._path = path
        self._data = json.loads(path.read_text(encoding="utf-8"))

    def playlists(self) -> list[dict]:
        return list(self._data["playlists"].values())

    def all_tracks(self) -> list[dict]:
        return list(self._data["tracks"].values())

    def track_ids(self, playlist_id: str) -> list[str]:
        return list(self._data["playlists"][playlist_id]["track_ids"])

    def tracks(self, ids: list[str]) -> list[dict]:
        return [self._data["tracks"][id] for id in ids]

    def create_playlist(self, name: str, description: str) -> str:
        id = f"p{len(self._data['playlists']) + 1}"
        self._data["playlists"][id] = {
            "id": id, "name": name, "description": description, "track_ids": []}
        self._save()
        return id

    def change_playlist(self, playlist_id: str, **values) -> None:
        self._data["playlists"][playlist_id].update(values)
        self._save()

    def _save(self) -> None:
        self._path.write_text(
            json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
```

## 2. The parsers

A parser has no code, only a `_data_structure`: a map with the same form as the raw data,
which has at each end a factory with the metadata item to create.

For this raw track:

```json
{"title": "Vermillion", "album": {"title": "Sunbather"}}
```

the structure is:

```python
{
    KeyMapping("title"): StringParserFactory(MetadataAttributeItemTrackName),
    KeyMapping("album"): {
        KeyMapping("title"): StringParserFactory(MetadataAttributeItemTrackAlbum),
    },
}
```

**Keys** tell how to go one level deeper:

| Key                   | Reads          |
|-----------------------|----------------|
| `KeyMapping("name")`  | `data["name"]` |
| `KeySequence(0)`      | `data[0]`      |
| `KeyClass("name")`    | `data.name`    |

**Factories** tell how to convert the value:

| Factory                | Result                                                        |
|------------------------|---------------------------------------------------------------|
| `StringParserFactory`  | Text                                                          |
| `IntParserFactory`     | Number, also from `"3/12"`                                    |
| `BoolParserFactory`    | `True` only when the text is `true`, in any case              |
| `DateParserFactory`    | Date from `2013-06-11`, `2013-06` or `2013`                   |
| `TagTreeParserFactory` | Tree of genres from `Metal{Black Metal,Doom Metal}`           |

A value that doesn't exist becomes the default of its factory: empty text, `1`, `False`, no
date or an empty tree. It is never an error.

`json_service/parser.py`

```python
from playlist_organizer.metadata.items import *
from playlist_organizer.parser import *
from playlist_organizer.parser.abstract_parsers import *
from playlist_organizer.parser.abstract_parsers.parser_factory import *


class JsonPlaylistParser(ContainerParser):
    _data_structure = {
        KeyMapping("description"): ContainerParser._description_structure,
        KeyMapping("name"): StringParserFactory(MetadataAttributeItemContainerName),
        KeyMapping("id"): StringParserFactory(MetadataAttributeItemContainerID),
    }


class JsonTrackParser(TrackParser):
    _data_structure = TrackParser._base_data_structure | {
        KeyMapping("id"): StringParserFactory(MetadataAttributeItemTrackID),
        KeyMapping("title"): StringParserFactory(MetadataAttributeItemTrackName),
        KeyMapping("isrc"): StringParserFactory(MetadataAttributeItemTrackISRC),
        KeyMapping("artist"): StringParserFactory(MetadataAttributeItemPerformer),
        KeyMapping("disc"): IntParserFactory(MetadataAttributeItemDiscNumber),
        KeyMapping("number"): IntParserFactory(MetadataAttributeItemTrackNumber),
        KeyMapping("album"): {
            KeyMapping("title"): StringParserFactory(MetadataAttributeItemTrackAlbum),
            KeyMapping("artist"): StringParserFactory(MetadataAttributeItemTrackArtist),
            KeyMapping("date"): DateParserFactory(MetadataAttributeItemTrackReleaseDate),
        },
    }
```

Keep in mind:

* `_description_structure` and `_base_data_structure` read the data that the program writes
  in the playlist descriptions. Always include them.
* The raw playlist must have its text in `description`, at the first level. If your service
  keeps it elsewhere, move it in the reader, as `tidal/reader.py` does.
* **Every item above is required**, even if your service doesn't have the value. Without an
  item, the parser fails with `... is not present in the metadata`. For a missing value, use
  a key that doesn't exist, and the default is used.
* `Performer` is the artist of the track, and `TrackArtist` is the artist of the album,
  which gives the name to the folder.

## 3. The reader

The reader gives the raw data, and the base class parses it, ignores the playlists without
`process=True` and merges the repeated tracks.

`json_service/reader.py`

```python
from collections.abc import Iterable

from json_service.client import JsonClient
from json_service.parser import JsonPlaylistParser, JsonTrackParser
from playlist_organizer.reader import ServiceReader


class JsonReader(ServiceReader):
    _container_parser = JsonPlaylistParser()
    _track_parser = JsonTrackParser()

    def __init__(self, source: str, client: JsonClient):
        super().__init__(source)
        self._client = client

    def _raw_containers(self) -> Iterable[dict]:
        return self._client.playlists()

    def _raw_tracks(self, container_id: str) -> Iterable[dict]:
        return self._client.tracks(self._client.track_ids(container_id))
```

Here you also need to:

* go through **all the pages** of the answers, for both the playlists and the tracks;
* skip what isn't a track, such as podcasts and videos, and what has no ID;
* give the tracks **in the order of the playlist**, because it is kept when it is copied.

If the service tells how many items a playlist has, return it in `_items_count`. The program
then warns when some of them are no longer available.

## 4. The writer

The base class decides what to do with each playlist. You only write the basic operations:

| Method                | What it must do                                                     |
|-----------------------|---------------------------------------------------------------------|
| `_containers`         | Return the existing playlists. The reader already has them          |
| `_track_ids`          | Return the track IDs of a playlist, in order                        |
| `_find_by_isrc`       | Return `{isrc: {track id: album name}}` of the ones that were found |
| `_search`             | Return `(id, name, artist)` of the candidates for a track           |
| `_create`             | Create an **empty** playlist and return its ID                      |
| `_change_details`     | Change only the name and the description                            |
| `_add`                | Add tracks to the end                                               |
| `_replace`            | Leave the playlist with exactly these tracks, in this order         |

`json_service/writer.py`

```python
from collections.abc import Iterable

from json_service.client import JsonClient
from json_service.reader import JsonReader
from playlist_organizer.models import Container, ContainersManager, Track
from playlist_organizer.writer import ServiceWriter


class JsonWriter(ServiceWriter):
    _description_limit = 500

    def __init__(self, target: str, client: JsonClient, reader: JsonReader):
        super().__init__(target)
        self._client = client
        self._reader = reader

    def _containers(self) -> ContainersManager:
        return self._reader.containers()

    def _track_ids(self, container: Container) -> list[str]:
        return self._client.track_ids(container.id)

    def _find_by_isrc(self, isrcs: list[str]) -> dict[str, dict[str, str]]:
        return {
            track["isrc"]: {track["id"]: track["album"]["title"]}
            for track in self._client.all_tracks() if track["isrc"] in isrcs
        }

    def _search(self, track: Track) -> Iterable[tuple[str, str, str]]:
        for found in self._client.all_tracks():
            yield found["id"], found["title"], found["artist"]

    def _create(self, name: str, description: str) -> str:
        return self._client.create_playlist(name, description)

    def _change_details(self, container_id: str, name: str, description: str) -> None:
        self._client.change_playlist(
            container_id, name=name, description=description)

    def _add(self, container_id: str, track_ids: list[str]) -> None:
        current_ids = self._client.track_ids(container_id)
        self._client.change_playlist(container_id, track_ids=current_ids + track_ids)

    def _replace(self, container_id: str, track_ids: list[str]) -> None:
        self._client.change_playlist(container_id, track_ids=track_ids)
```

Keep in mind:

* `_description_limit` is the longest description that the service accepts. When the data
  doesn't fit, only the `action` is written.
* Set `_has_folders = False` when the service has no folders. They are then put in the name of
  the playlist, as in `spotify/writer.py`.
* `_find_by_isrc` receives the codes in upper case and must return them that way.
* `_search` can be generous. The base class only accepts a candidate with the same name and
  artist, ignoring case, spaces and punctuation.
* `_find_by_isrc` and `_search` are also used without `--apply`, so they **must not change
  anything**. The last four methods are only called with `--apply`.
* Services limit how many tracks go in each request. Split them with `itertools.batched`.
* If `_replace` needs more than one request, add the new tracks before removing the old ones.
  A failure in the middle then loses nothing, as in `tidal/writer.py`.

## 5. The adapter

`json_service/adapter.py`

```python
from functools import cached_property
from pathlib import Path

from json_service.client import JsonClient
from json_service.reader import JsonReader
from json_service.writer import JsonWriter
from playlist_organizer.adapter import Adapter


class JsonAdapter(Adapter):
    name = "json"

    def __init__(self, path: Path):
        self._path = path

    @cached_property
    def _client(self) -> JsonClient:
        return JsonClient(self._path)

    def _create_reader(self) -> JsonReader:
        return JsonReader(self.name, self._client)

    def _create_writer(self) -> JsonWriter:
        return JsonWriter(self.name, self._client, self.reader)
```

* `name` must be unique. It tells whether the ID of a track is valid in this service or the
  track has to be searched for.
* Create the client in a `cached_property`, so the login only happens when it is needed and
  the tests can replace it.

You can already use it from Python:

```python
from pathlib import Path

from json_service.adapter import JsonAdapter
from playlist_organizer.index import FolderIndex, GenreIndex
from playlist_organizer.organizer import Organizer

adapter = JsonAdapter(Path("music.json"))
for result in Organizer(adapter).organize(FolderIndex(), GenreIndex(), dry_run=True):
    print(result.action, result.name, result.added)
```

`Organizer(source, target)` uses two different adapters.

## 6. Add it to the command line

In `playlist_organizer/__main__.py`, write a function that creates the adapter and add it to
`ADAPTERS`:

```python
def create_json(args: argparse.Namespace) -> Adapter:
    from json_service.adapter import JsonAdapter
    return JsonAdapter(Path(env("JSON_SERVICE_PATH")))


ADAPTERS = {
    "file": create_file,
    "json": create_json,
    "local": create_local,
    "spotify": create_spotify,
    "tidal": create_tidal,
}
```

The import is inside the function so that the other services work without your dependencies.

`env` reads `.env`. Add the new names to `.env.example` **without their values**, the new
dependencies to `requirements.txt`, and any file with a saved login to `.gitignore`.

It is now available as a source and as a target:

```powershell
python -m playlist_organizer --source local --target json
```

## 7. Test it

The tests in `tests/test_adapters.py` that use the `service` fixture check the behavior
that every service must have: creating, repeating with no changes, respecting the `action`
and changing nothing without `--apply`. To run them for your service:

1. In `tests/fakes.py`, write a fake with the same answers as your service, in memory. It
   needs `names()`, `add_playlist()` and `catalog`, as the existing ones have.
2. In `tests/conftest.py`, create a fixture for the fake and one for the adapter that uses
   it.
3. In `tests/test_adapters.py`, add your service to `SERVICES` and to the dictionary in the
   `service` fixture.

```powershell
python -m pytest
```

Before the first `--apply` in a real account, run without it and use `--only` to choose a
single playlist.

## Optional behavior

Most adapters don't need any of these. Each one has a default in the base class:

| To | Change | Example |
|----|--------|---------|
| Say that the tracks are only a part of the groups, so that nothing is removed | `is_partial` in the adapter | `file/adapter.py` |
| Use other classifications without `--index` | `default_indexes` in the adapter | `file/adapter.py` |
| Choose which groups are made, their folders or their names | `select()` in the adapter | `file/adapter.py` |
| Keep the ids that were found in the target | `remember()` in the adapter | `file/adapter.py` |
| Warn about items that are no longer available | `_items_count()` in the reader | `tidal/reader.py` |
| Change the raw data before it is parsed | `_pre_parse()` in the parser | `playlist_organizer/parser/parsers.py` |

## Places that aren't a playlist service

If your target isn't made of playlists, use `Reader` and `Writer` directly instead of
`ServiceReader` and `ServiceWriter`, as `local/` does:

* `Reader` needs `tracks()`, which returns a `TracksManager`. Use `self._parse_track(raw)` to
  create each track. If the place has playlists, also write `playlists(accepts)`, which gives a
  `Playlist` for each accepted name, as `file/reader.py` does.
* `Writer` needs `write(views, dry_run)`, which gives a `WriteResult` for each view.
* If the target has folders inside folders, set `_is_nested = True` in the adapter. It then
  receives only the deepest groups, and `view.location or view.category` with
  `view.folder(track)` tells where each track goes.

## Checklist

- [ ] The reader goes through all the pages.
- [ ] Every item of the track is in the parser.
- [ ] `_description_limit` is the real limit of the service.
- [ ] Requests are split into the size that the service accepts.
- [ ] Nothing changes without `--apply`.
- [ ] A second run with `--apply` changes nothing.
- [ ] Playlists without an `action` stay the same.
- [ ] Passwords, tokens and saved logins are out of git.
