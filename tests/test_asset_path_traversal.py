"""
Tests that the app server never serves files from outside its asset
directories.

Several routes map part of the requested URL to a file on disk. These tests
try to escape the directory each route serves from, both through real HTTP
requests to every such route, and by handing raw paths straight to the shared
file serving code, which is the only way to test paths that HTTP clients would
clean up before sending.
"""

from __future__ import annotations

import gzip
import typing as t
from pathlib import Path

import fastapi
import fastapi.testclient
import pytest

import rio
import rio.testing
from rio.app_server import fastapi_server

# Routes that serve files out of a directory on disk. All of them share the
# same containment check, and each one is tested so that a route which stops
# using it gets noticed.
ROUTES = [
    "/rio/assets/user",
    "/rio/assets/hosted",
    "/rio/frontend/assets",
]


def _write_asset(path: Path, text: str) -> None:
    """
    Writes a file both as plain text and as a gzipped copy.

    The frontend route never serves a file under the name that was requested.
    It appends `.gz` and serves the compressed copy instead. Writing both
    versions lets every route be tested against the same directory layout.
    """
    # Write the plain file
    path.write_text(text)

    # Write the compressed copy next to it
    path.with_name(path.name + ".gz").write_bytes(gzip.compress(text.encode()))


@pytest.fixture
def client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> fastapi.testclient.TestClient:
    """
    A test client for an app whose asset routes all serve the same directory.

    The client talks to a real Rio app server. The user, hosted and frontend
    asset routes are all pointed at one temporary directory, and secret files
    are placed right outside of it, including in a sibling directory whose name
    starts the same way. Every secret really exists on disk, so a 404 for one
    means the request was rejected, not that the file was missing.
    """
    # Fill the assets directory, including a subdirectory for paths that step
    # down and back up again
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    (assets_dir / "nested").mkdir()
    _write_asset(assets_dir / "public.txt", "public")

    # Place secrets right next to the directory, and in a sibling whose name
    # shares its prefix
    _write_asset(tmp_path / "secret.txt", "secret")
    (tmp_path / "assets-private").mkdir()
    _write_asset(tmp_path / "assets-private" / "secret.txt", "secret")

    # Point the built-in asset routes at the same directory as the user assets,
    # so every route can be attacked the same way
    monkeypatch.setattr("rio.utils.HOSTED_ASSETS_DIR", assets_dir)
    monkeypatch.setattr("rio.utils.FRONTEND_ASSETS_DIR", assets_dir)

    # Build the app server
    app = rio.App(build=rio.Spacer, assets_dir=assets_dir)
    fastapi_app = app._as_fastapi(
        debug_mode=False,
        running_in_window=False,
        internal_on_app_start=None,
        base_url=None,
    )
    return fastapi.testclient.TestClient(fastapi_app)


@pytest.mark.parametrize("route", ROUTES)
def test_serves_assets(
    client: fastapi.testclient.TestClient,
    route: str,
) -> None:
    """
    Checks that every asset route serves files from inside its directory.

    This is the counterpart to the rejection tests below. Without it, a route
    that rejected every request would pass all of them.
    """
    response = client.get(f"{route}/public.txt")
    assert response.status_code == 200
    assert response.text == "public"


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    "path",
    [
        "%2e%2e/secret.txt",
        "..%2fsecret.txt",
        # Only a traversal on Windows, where backslashes separate directories
        "..%5csecret.txt",
        "%2e%2e%2fsecret.txt",
        "%2e%2e/assets-private/secret.txt",
    ],
)
def test_rejects_path_traversal(
    client: fastapi.testclient.TestClient,
    route: str,
    path: str,
) -> None:
    """
    Checks that no asset route serves files from outside its directory.

    The paths are percent-encoded, because that is how `..` segments survive
    an HTTP client and reach the server. They aim both at a file right next to
    the assets directory and at one in a sibling directory whose name starts
    the same way, which a plain string prefix check would let through.
    """
    response = client.get(f"{route}/{path}")
    assert response.status_code == 404
    assert "secret" not in response.text


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize(
    "path",
    [
        "nested",
        "public.txt%00.png",
    ],
)
def test_treats_non_files_as_missing(
    client: fastapi.testclient.TestClient,
    route: str,
    path: str,
) -> None:
    """
    Checks that requests for things other than files are answered with a 404.

    A path inside the assets directory may still not name a file: it can name
    a folder, or contain a null byte, which the operating system refuses to
    look up at all. Such requests must fail like any missing file would,
    instead of raising an error inside the server.
    """
    response = client.get(f"{route}/{path}")
    assert response.status_code == 404


def test_temp_assets_reject_path_traversal(
    client: fastapi.testclient.TestClient,
) -> None:
    """
    Checks that the temporary asset route can't be used to reach files.

    Temporary assets are looked up by their ID in a table rather than on disk,
    so a path given in place of an ID must simply not be found.
    """
    response = client.get("/rio/assets/temp/%2e%2e/secret.txt")
    assert response.status_code == 404
    assert "secret" not in response.text


def test_follows_symlinks_inside_assets_dir(
    client: fastapi.testclient.TestClient,
    tmp_path: Path,
) -> None:
    """
    Checks that symlinks placed in the assets directory are still followed.

    Developers may link files from elsewhere into their assets directory on
    purpose. The containment check only looks at the requested path, never at
    where links lead, so files behind such a link stay reachable. A check that
    resolved links first would wrongly reject them.
    """
    # Link a directory from outside into the assets directory. Some systems,
    # such as Windows without developer mode, don't allow this.
    target = tmp_path / "shared"
    target.mkdir()
    (target / "file.txt").write_text("shared")

    try:
        (tmp_path / "assets" / "shared").symlink_to(
            target,
            target_is_directory=True,
        )
    except OSError:
        pytest.skip("This system doesn't allow creating symlinks")

    # The linked file must be served
    response = client.get("/rio/assets/user/shared/file.txt")
    assert response.status_code == 200
    assert response.text == "shared"


async def _serve_directly(
    client: fastapi.testclient.TestClient,
    asset_id: str,
) -> int:
    """
    Requests a path from the shared file serving code, bypassing HTTP.

    HTTP clients, including the test client, quietly remove `.` and `..`
    segments from URLs before sending them. An attacker writing to a raw socket
    doesn't, so the server must also be safe for paths that still contain
    them. Calling the serving code directly is the only way to hand it such
    paths in a test. Returns the status code of the response.
    """
    # Get hold of the app server and the directory it serves user assets from
    server = t.cast(fastapi_server.FastapiServer, client.app)
    assets_dir = server.app.assets_dir

    # Build a bare request. Only its headers are ever looked at.
    request = fastapi.Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
            "query_string": b"",
        }
    )

    # Serve the path and report the outcome
    response = await server._serve_file_from_directory(
        request,
        assets_dir,
        asset_id,
    )
    return response.status_code


@pytest.mark.parametrize(
    "asset_id",
    [
        "../secret.txt",
        "nested/../../secret.txt",
        "../assets-private/secret.txt",
        # Only a traversal on Windows, where backslashes separate directories
        "..\\secret.txt",
    ],
)
async def test_rejects_raw_path_traversal(
    client: fastapi.testclient.TestClient,
    asset_id: str,
) -> None:
    """
    Checks that paths with literal `..` segments can't leave the directory.

    These are the paths an attacker sends from a raw socket, which no HTTP
    client would send as they are. Each one points at a secret that exists on
    disk, so a 404 can only mean the path was rejected.
    """
    assert await _serve_directly(client, asset_id) == 404


async def test_rejects_absolute_paths(
    client: fastapi.testclient.TestClient,
    tmp_path: Path,
) -> None:
    """
    Checks that an absolute path can't point the server anywhere on disk.

    Joining an absolute path onto a directory throws the directory away and
    keeps only the absolute path, so this is a traversal of its own that needs
    no `..` segments at all.
    """
    secret_path = str(tmp_path / "secret.txt")
    assert await _serve_directly(client, secret_path) == 404


@pytest.mark.parametrize(
    "asset_id",
    [
        "public.txt",
        "./public.txt",
        "nested/../public.txt",
    ],
)
async def test_allows_paths_that_stay_inside(
    client: fastapi.testclient.TestClient,
    asset_id: str,
) -> None:
    """
    Checks that harmless `.` and `..` segments don't cause a rejection.

    A path may wander around and still end up inside the assets directory.
    Such paths must be served, so that the rejections above are known to come
    from leaving the directory, not from merely containing dots.
    """
    assert await _serve_directly(client, asset_id) == 200


@pytest.fixture(autouse=True)
def _report_asset_paths_as_urls(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Lets test sessions create URLs for files in the assets directory.

    The server behind test sessions doesn't serve any files, so it can't build
    URLs for them either. Answering with the file's path inside the assets
    directory instead shows exactly which file a session asked for.
    """
    monkeypatch.setattr(
        rio.app_server.TestingServer,
        "external_url_for_user_asset",
        lambda self, relative_asset_path: rio.URL(
            relative_asset_path.as_posix()
        ),
    )


@pytest.mark.parametrize(
    "asset_id",
    [
        "../secret.txt",
        "nested/../../secret.txt",
        "../assets-private/secret.txt",
    ],
)
async def test_asset_urls_reject_paths_outside(
    client: fastapi.testclient.TestClient,
    tmp_path: Path,
    asset_id: str,
) -> None:
    """
    Checks that no URL is handed out for a file outside the assets directory.

    A session only creates URLs for files in the app's assets directory. Paths
    that start inside it but climb back out with `..` segments point at
    secrets that exist on disk, so the only reason to refuse them is that they
    leave the directory.
    """
    app = rio.App(build=rio.Spacer, assets_dir=tmp_path / "assets")

    async with rio.testing.DummyClient(app) as test_client:
        with pytest.raises(ValueError):
            test_client.session.url_for_asset(tmp_path / "assets" / asset_id)


@pytest.mark.parametrize(
    "asset_id",
    [
        "public.txt",
        "./public.txt",
        "nested/../public.txt",
    ],
)
async def test_asset_urls_allow_paths_that_stay_inside(
    client: fastapi.testclient.TestClient,
    tmp_path: Path,
    asset_id: str,
) -> None:
    """
    Checks that harmless `.` and `..` segments still produce a working URL.

    A path may wander around and still end up inside the assets directory.
    Such paths must lead to the file, so that the rejections above are known to
    come from leaving the directory, not from merely containing dots.
    """
    app = rio.App(build=rio.Spacer, assets_dir=tmp_path / "assets")

    async with rio.testing.DummyClient(app) as test_client:
        url = test_client.session.url_for_asset(tmp_path / "assets" / asset_id)

    assert url == rio.URL("public.txt")


async def test_asset_urls_accept_relative_paths(
    client: fastapi.testclient.TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    Checks that a path relative to the working directory produces a URL.

    The assets directory is always stored as an absolute path, so a relative
    path to a file inside it must be completed before the two are compared.
    """
    monkeypatch.chdir(tmp_path)
    app = rio.App(build=rio.Spacer, assets_dir=tmp_path / "assets")

    async with rio.testing.DummyClient(app) as test_client:
        url = test_client.session.url_for_asset(Path("assets/public.txt"))

    assert url == rio.URL("public.txt")


async def test_asset_urls_reject_missing_files(
    client: fastapi.testclient.TestClient,
    tmp_path: Path,
) -> None:
    """
    Checks that no URL is handed out for a file that doesn't exist.

    A URL for a missing file would only fail once a browser requests it, far
    away from the mistake that caused it. Refusing it right away points at the
    real problem, such as a typo in the file name.
    """
    app = rio.App(build=rio.Spacer, assets_dir=tmp_path / "assets")

    async with rio.testing.DummyClient(app) as test_client:
        with pytest.raises(FileNotFoundError):
            test_client.session.url_for_asset(
                tmp_path / "assets" / "missing.txt"
            )
