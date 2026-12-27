"""In memory services, that answer in the same format as the real ones"""
import json
from itertools import count

import requests


class FakeResponse:
    def __init__(self, status_code: int, body: dict = None, headers: dict = None):
        self.status_code = status_code
        self.ok = status_code < 400
        self.headers = headers or {}
        self.text = json.dumps(body or {})
        self.content = self.text.encode() if body is not None else b""

    def raise_for_status(self) -> None:
        if not self.ok:
            raise requests.HTTPError(response=self)

    def json(self) -> dict:
        return json.loads(self.text)


class FakeAuth:
    refreshed = 0

    def access_token(self) -> str:
        return "token"

    def refresh(self) -> None:
        self.refreshed += 1


class FakeTidalSession:
    """`catalog` is {track id: (title, isrc, artist, album, disc, number)}"""

    def __init__(self, catalog: dict[str, tuple]):
        self.catalog = catalog
        self.playlists: dict[str, dict] = {}
        self.saved_albums: list[str] = []
        self.calls: list[tuple] = []
        self.failures: list[FakeResponse] = []
        self._ids = count(1)

    def add_playlist(self, name: str, description: str, track_ids=()) -> str:
        id = f"p{next(self._ids)}"
        self.playlists[id] = {"name": name, "description": description, "items": []}
        self._add(id, track_ids)
        return id

    def names(self) -> dict[str, list[str]]:
        return {
            playlist["name"]: [item["id"] for item in playlist["items"]]
            for playlist in self.playlists.values()
        }

    def _add(self, id: str, track_ids) -> None:
        self.playlists[id]["items"] += [
            {"type": "tracks", "id": track_id, "meta": {"itemId": f"i{next(self._ids)}"}}
            for track_id in track_ids
        ]

    def request(self, method, url, params=None, json=None, **kwargs) -> FakeResponse:
        path = url.removeprefix("https://openapi.tidal.com/v2")
        self.calls.append((method, path, params, json))
        if self.failures:
            return self.failures.pop(0)
        return FakeResponse(200, self._answer(method, path, params or {}, json))

    def _answer(self, method, path, params, body) -> dict:
        path, _, query = path.partition("?")
        parts = path.strip("/").split("/")

        if parts[0] == "playlists":
            if len(parts) == 1 and method == "GET":
                return {"links": {}, "data": [
                    {"id": id, "type": "playlists", "attributes": {
                        "name": playlist["name"],
                        "description": playlist["description"],
                        "numberOfItems": len(playlist["items"]),
                    }}
                    for id, playlist in self.playlists.items()
                ]}
            if method == "POST" and len(parts) == 1:
                attributes = body["data"]["attributes"]
                return {"data": {"id": self.add_playlist(
                    attributes["name"], attributes["description"])}}
            playlist = self.playlists[parts[1]]
            if method == "PATCH":
                playlist.update(body["data"]["attributes"])
            elif method == "POST":
                self._add(parts[1], [item["id"] for item in body["data"]])
            elif method == "DELETE":
                removed = {item["meta"]["itemId"] for item in body["data"]}
                playlist["items"] = [
                    item for item in playlist["items"]
                    if item["meta"]["itemId"] not in removed
                ]
            else:  # Pages of 2 items
                start = int(query.partition("=")[2] or 0)
                links = {}
                if start + 2 < len(playlist["items"]):
                    links["next"] = f"{path}?page[cursor]={start + 2}"
                return {"data": playlist["items"][start:start + 2], "links": links}
            return {}

        if parts[0] == "userCollectionAlbums":
            return {"links": {}, "data": [
                {"id": id, "type": "albums"} for id in self.saved_albums]}

        if path == "/albums":
            albums = {
                resource["id"]: resource
                for resource in self._tracks(list(self.catalog))["included"]
                if resource["type"] == "albums"
            }
            included = self._tracks(list(self.catalog))["included"]
            return {"data": [albums[id] for id in params["filter[id]"]],
                    "included": [r for r in included if r["type"] == "artists"]}

        if parts[0] == "albums":
            return {"links": {}, "data": [
                {"id": id, "type": "tracks",
                 "meta": {"volumeNumber": track[4], "trackNumber": track[5]}}
                for id, track in self.catalog.items() if track[3] == parts[1]
            ]}

        if parts[0] == "searchResults":
            ids = [id for id, track in self.catalog.items()
                   if track[0] in params["filter[query]"]]
            document = self._tracks(ids)
            return {
                "data": [{"id": "s", "type": "searchResults", "relationships": {
                    "tracks": {"data": [{"id": id, "type": "tracks"} for id in ids]}}}],
                "included": document["included"] + document["data"],
            }

        if ids := params.get("filter[id]"):
            return self._tracks(sorted(id for id in ids if id in self.catalog))
        isrcs = params["filter[isrc]"]
        return self._tracks(
            [id for id, track in self.catalog.items() if track[1] in isrcs])

    def _tracks(self, ids: list[str]) -> dict:
        data, included = [], {}
        for id in ids:
            title, isrc, artist, album, _, _ = self.catalog[id]
            artists = {"data": [{"type": "artists", "id": artist}]}
            data.append({
                "id": id, "type": "tracks",
                "attributes": {"title": title, "isrc": isrc},
                "relationships": {
                    "artists": artists,
                    "albums": {"data": [{"type": "albums", "id": album}]},
                },
            })
            included[artist] = {
                "id": artist, "type": "artists", "attributes": {"name": artist}}
            included[album] = {
                "id": album, "type": "albums",
                "attributes": {"title": album, "releaseDate": "1991-10-22"},
                "relationships": {"artists": artists},
            }
        return {"data": data, "included": list(included.values())}


class FakeSpotify:
    """The methods of `spotipy.Spotify` that are used, `catalog` is as in TIDAL"""

    def __init__(self, catalog: dict[str, tuple]):
        self.catalog = catalog
        self.playlists: dict[str, dict] = {}
        self.item_key = "item"

    def add_playlist(self, name: str, description: str, track_ids=()) -> str:
        id = f"p{len(self.playlists)}"
        self.playlists[id] = {
            "id": id, "name": name, "description": description, "ids": list(track_ids)}
        return id

    def names(self) -> dict[str, list[str]]:
        return {p["name"]: p["ids"] for p in self.playlists.values()}

    def _track(self, id: str) -> dict:
        name, isrc, artist, album, disc, number = self.catalog[id]
        return {
            "id": id, "name": name, "type": "track",
            "disc_number": disc, "track_number": number,
            "external_ids": {"isrc": isrc},
            "artists": [{"name": artist}],
            "album": {"name": album, "release_date": "1991",
                      "artists": [{"name": artist}]},
        }

    def current_user_playlists(self, limit):
        return {"next": None, "items": [
            playlist | {"items": {"total": len(playlist["ids"])}}
            for playlist in self.playlists.values()
        ]}

    def playlist_items(self, playlist_id, limit, additional_types):
        return {"next": None, "items": [
            {self.item_key: self._track(id)} for id in self.playlists[playlist_id]["ids"]
            if id in self.catalog
        ]}

    def search(self, query, limit, type):
        found = [
            self._track(id) for id, track in self.catalog.items()
            if query == f"isrc:{track[1]}" or f"track:{track[0]} " in query
        ]
        return {"tracks": {"items": found[:limit]}}

    def current_user_playlist_create(self, name, public, description):
        return {"id": self.add_playlist(name, description)}

    def playlist_change_details(self, playlist_id, name, description):
        self.playlists[playlist_id].update(name=name, description=description)

    def playlist_add_items(self, playlist_id, items):
        assert len(items) <= 100
        self.playlists[playlist_id]["ids"] += items

    def playlist_replace_items(self, playlist_id, items):
        assert len(items) <= 100
        self.playlists[playlist_id]["ids"] = list(items)
