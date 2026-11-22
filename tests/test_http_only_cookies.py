# These tests are AI generated

"""
Tests that settings stored as cookies only reach the session they belong to.

Browsers only accept cookies hidden from scripts as part of an HTTP response, so
each session keeps such cookies waiting until its page asks the app server for
them. These tests check that the session hands its cookies to its own page and
nobody else, so nobody can plant their own cookies, such as their login, in
someone else's browser, and that each cookie is handed over only once.
"""

from __future__ import annotations

import typing as t

import fastapi.testclient
import pytest

import rio.testing
from rio.app_server import fastapi_server


class LoginSettings(rio.UserSettings):
    auth_token: rio.HttpOnly[str | None] = None


@pytest.fixture
def client() -> fastapi.testclient.TestClient:
    """
    A test client for a real Rio app server.
    """
    app = rio.App(build=rio.Spacer)
    fastapi_app = app._as_fastapi(
        debug_mode=False,
        running_in_window=False,
        internal_on_app_start=None,
        base_url=None,
    )
    return fastapi.testclient.TestClient(fastapi_app)


def _add_session(
    client: fastapi.testclient.TestClient,
    session_token: str,
    pending_cookies: dict[str, str],
) -> None:
    """
    Registers a stand-in session with waiting cookies on the client's server.

    A real session needs a connected browser. The server only asks a session
    for its waiting cookies though, so a session that was never started, with
    nothing but its waiting cookies, can stand in for one.
    """
    session = rio.Session.__new__(rio.Session)
    session._pending_cookies = pending_cookies

    server = t.cast(fastapi_server.FastapiServer, client.app)
    server._active_session_tokens[session_token] = session


def test_the_page_collects_its_cookies(
    client: fastapi.testclient.TestClient,
) -> None:
    _add_session(client, "token-a", {"auth_token": "secret-a"})

    response = client.post(
        "/rio/cookies",
        headers={"X-Rio-Session-Token": "token-a"},
    )

    assert response.status_code == 200
    assert response.cookies["auth_token"] == "secret-a"


def test_pages_only_collect_their_own_cookies(
    client: fastapi.testclient.TestClient,
) -> None:
    _add_session(client, "token-a", {"auth_token": "secret-a"})
    _add_session(client, "token-b", {"auth_token": "secret-b"})

    response = client.post(
        "/rio/cookies",
        headers={"X-Rio-Session-Token": "token-b"},
    )

    assert response.cookies["auth_token"] == "secret-b"


@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Rio-Session-Token": "no-such-session"}],
    ids=["no token", "unknown token"],
)
def test_requests_without_a_session_get_nothing(
    client: fastapi.testclient.TestClient,
    headers: dict[str, str],
) -> None:
    _add_session(client, "token-a", {"auth_token": "secret-a"})

    response = client.post("/rio/cookies", headers=headers)

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


def test_links_carrying_a_token_get_nothing(
    client: fastapi.testclient.TestClient,
) -> None:
    _add_session(client, "token-a", {"auth_token": "secret-a"})

    # Links can carry a token in the URL, but never in a header
    response = client.get("/rio/cookies?session_token=token-a")

    assert "set-cookie" not in response.headers


def test_cookies_are_handed_over_only_once(
    client: fastapi.testclient.TestClient,
) -> None:
    _add_session(client, "token-a", {"auth_token": "secret-a"})
    headers = {"X-Rio-Session-Token": "token-a"}

    client.post("/rio/cookies", headers=headers)
    response = client.post("/rio/cookies", headers=headers)

    # Asking again is fine, there's just nothing left to hand over
    assert response.status_code == 200
    assert "set-cookie" not in response.headers


async def test_saving_a_setting_has_the_page_collect_it() -> None:
    async with rio.testing.DummyClient(
        running_in_window=False,
        default_attachments=(LoginSettings(),),
    ) as test_client:
        session = test_client.session

        # Record the scripts the session asks the page to run
        scripts: list[str] = []

        async def record(script: str) -> None:
            scripts.append(script)

        session._evaluate_javascript = record  # type: ignore

        # Change a setting stored as a cookie, and save it
        session[LoginSettings].auth_token = "secret"
        await session._save_settings_now()

        # The cookie waits in the session, and the page is told to collect it
        # with its session token
        assert session._pending_cookies == {"auth_token": '"secret"'}
        assert len(scripts) == 1
        assert "rio/cookies" in scripts[0]
        assert "X-Rio-Session-Token" in scripts[0]
