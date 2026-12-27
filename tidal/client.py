import time
from collections.abc import Iterator
from itertools import batched

import requests

from playlist_organizer.settings import BASE_DIR, env
from tidal.auth import TidalAuth


class TidalClient:
    """
    Client of the official API (https://tidal-music.github.io/tidal-api-reference/),
    only with what the reader and the writer need
    """
    _base_url = "https://openapi.tidal.com/v2"
    _content_type = "application/vnd.api+json"
    _max_attempts = 6
    _min_interval = 0.45  # Seconds, going faster than this is answered with 429

    _ids_batch = 20
    _items_batch = 50

    def __init__(self, auth: TidalAuth, session: requests.Session = None):
        self._auth = auth
        self._session = session or requests.Session()
        self._last_request = 0.0

    def playlists(self) -> Iterator[dict]:
        for page in self._pages("/playlists", {"filter[owners.id]": "me"}):
            yield from page["data"]

    def loose_playlists(self) -> Iterator[dict]:
        """Identifiers of the ones that are out of any folder"""
        for page in self._pages("/userCollectionPlaylists/me/relationships/items",
                                {"collectionView": "FOLDERS"}):
            yield from (item for item in page["data"] if item["type"] == "playlists")

    def playlist_items(self, playlist_id: str) -> Iterator[dict]:
        """Identifiers only, `meta.itemId` is the position of the track in the list"""
        for page in self._pages(f"/playlists/{playlist_id}/relationships/items"):
            yield from (item for item in page["data"] if item["type"] == "tracks")

    def saved_albums(self) -> Iterator[dict]:
        """One document for each batch, the last saved come first"""
        ids = [
            item["id"]
            for page in self._pages("/userCollectionAlbums/me/relationships/items")
            for item in page["data"] if item["type"] == "albums"
        ]
        for batch in batched(ids, self._ids_batch):
            yield self._request("GET", "/albums", params={
                "filter[id]": batch, "include": "artists"})

    def album_items(self, album_id: str) -> Iterator[dict]:
        for page in self._pages(f"/albums/{album_id}/relationships/items"):
            yield from (item for item in page["data"] if item["type"] == "tracks")

    def tracks(self, ids: list[str]) -> Iterator[dict]:
        """One document for each batch, with the albums and the artists included"""
        for batch in batched(ids, self._ids_batch):
            yield self._request("GET", "/tracks", params={
                "filter[id]": batch,
                "include": ["artists", "albums", "albums.artists"],
            })

    def tracks_by_isrc(self, isrcs: list[str]) -> Iterator[dict]:
        """Documents, as in `tracks`. An ISRC may have many tracks"""
        for batch in batched(isrcs, self._ids_batch):
            yield from self._pages(
                "/tracks", {"filter[isrc]": batch, "include": "albums"})

    def search_tracks(self, query: str) -> dict:
        return self._request("GET", "/searchResults", params={
            "filter[query]": query,
            "include": ["tracks", "tracks.artists"],
        })

    def create_playlist(self, name: str, description: str) -> str:
        return self._request("POST", "/playlists", json={"data": {
            "type": "playlists",
            "attributes": {
                "name": name,
                "description": description,
                "accessType": "UNLISTED",
            },
        }})["data"]["id"]

    def change_details(self, playlist_id: str, name: str, description: str) -> None:
        self._request("PATCH", f"/playlists/{playlist_id}", json={"data": {
            "type": "playlists",
            "id": playlist_id,
            "attributes": {"name": name, "description": description},
        }})

    def add_tracks(self, playlist_id: str, track_ids: list[str]) -> None:
        for batch in batched(track_ids, self._items_batch):
            self._request(
                "POST", f"/playlists/{playlist_id}/relationships/items",
                json={"data": [{"type": "tracks", "id": id} for id in batch]},
            )

    def remove_items(self, playlist_id: str, items: list[dict]) -> None:
        for batch in batched(items, self._items_batch):
            self._request(
                "DELETE", f"/playlists/{playlist_id}/relationships/items",
                json={"data": [
                    {
                        "type": item["type"],
                        "id": item["id"],
                        "meta": {"itemId": item["meta"]["itemId"]},
                    }
                    for item in batch
                ]},
            )

    def _pages(self, path: str, params: dict = None) -> Iterator[dict]:
        while path:
            page = self._request("GET", path, params=params)
            yield page
            # The next link already has the other params
            path, params = page.get("links", {}).get("next"), None

    def _wait_turn(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request = time.monotonic()

    def _request(self, method: str, path: str, **kwargs) -> dict:
        url = self._base_url + path.removeprefix(self._base_url)

        for attempt in range(self._max_attempts):
            self._wait_turn()
            response = self._session.request(
                method, url, timeout=30,
                headers={
                    "Authorization": f"Bearer {self._auth.access_token()}",
                    "Accept": self._content_type,
                    "Content-Type": self._content_type,
                },
                **kwargs
            )
            if response.status_code == 401 and attempt == 0:
                self._auth.refresh()
            elif response.status_code == 429 or (
                    method == "GET" and response.status_code >= 500):
                time.sleep(float(response.headers.get("Retry-After", 2 ** attempt)))
            else:
                break

        if not response.ok:
            raise requests.HTTPError(
                f"TIDAL {response.status_code} in {method} {path}: "
                f"{response.text[:500]}",
                response=response,
            )
        return response.json() if response.content else {}


def create_client() -> TidalClient:
    return TidalClient(TidalAuth(
        client_id=env("TIDAL_CLIENT_ID"),
        redirect_uri=env("TIDAL_REDIRECT_URI"),
        token_path=BASE_DIR / ".tidal_cache",
    ))
