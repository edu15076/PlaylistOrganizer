import json
import threading
import time
import urllib.request
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.fakes import FakeResponse
from tidal import auth


@pytest.fixture
def requested(monkeypatch):
    requested = []

    def post(url, data, timeout):
        requested.append(data)
        return FakeResponse(200, {"access_token": "new", "expires_in": 3600}
                            | ({"refresh_token": "r"} if "code" in data else {}))

    monkeypatch.setattr(auth.requests, "post", post)
    return requested


def answer_login(monkeypatch, **changes):
    def open_browser(url):
        query = {key: value[0] for key, value in parse_qs(urlsplit(url).query).items()}
        state = changes.get("state", query["state"])
        threading.Thread(target=lambda: urllib.request.urlopen(
            f"{query['redirect_uri']}?code=abc&state={state}").read()).start()

    monkeypatch.setattr(auth.webbrowser, "open", open_browser)


def test_login_and_refresh(monkeypatch, tmp_path, requested):
    answer_login(monkeypatch)
    path = tmp_path / "token"
    tidal_auth = auth.TidalAuth("id", "http://127.0.0.1:18765/callback", path)
    assert tidal_auth.access_token() == "new"
    assert requested[0]["code"] == "abc"

    path.write_text(json.dumps(
        {"access_token": "old", "refresh_token": "r", "expires_at": time.time()}))
    tidal_auth = auth.TidalAuth("id", "http://127.0.0.1:18765/callback", path)
    assert tidal_auth.access_token() == "new"
    assert requested[1]["grant_type"] == "refresh_token"
    assert json.loads(path.read_text())["refresh_token"] == "r"


def test_login_with_wrong_state(monkeypatch, tmp_path, requested):
    answer_login(monkeypatch, state="other")
    tidal_auth = auth.TidalAuth(
        "id", "http://127.0.0.1:18766/callback", tmp_path / "token")
    with pytest.raises(PermissionError):
        tidal_auth.access_token()
    assert not requested
