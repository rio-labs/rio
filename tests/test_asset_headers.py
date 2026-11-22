# These tests are AI generated

"""
Tests that the app server labels the files it serves safely.

A file whose content came from one of the app's users, such as an uploaded
image, must never run as a web page of the app's site when someone opens its URL
directly. These tests check the response headers that prevent that: every
response forbids browsers from guessing its type, files of unknown type are
declared as generic binary data, and temporary assets are sandboxed unless they
are PDFs meant for display.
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
from rio import assets
from rio.app_server import fastapi_server

# An SVG image that runs a script when opened as a page of its own
MALICIOUS_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg">'
    b"<script>alert(document.domain)</script>"
    b"</svg>"
)


# Routes that serve files out of a directory on disk, rather than assets the
# app created while running
DIRECTORY_ROUTES = [
    "/rio/assets/user",
    "/rio/assets/hosted",
    "/rio/frontend/assets",
]

# The files placed in the served directory, and the type each one must be
# declared as. They cover a type told by the extension, a type that can't be
# told at all, and the script and stylesheet types the frontend can't load
# without.
DIRECTORY_FILES = {
    "manual.pdf": "application/pdf",
    "data.unknown-extension": "application/octet-stream",
    "app.js": "text/javascript",
    "style.css": "text/css",
}


@pytest.fixture
def client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> fastapi.testclient.TestClient:
    """
    A test client for an app whose file routes all serve the same directory.

    The client talks to a real Rio app server. The developer's assets, Rio's
    hosted assets and the frontend's files are all served from one temporary
    directory, so every route that serves files from disk can be checked
    against the same files. Temporary assets can be hosted on the server on
    top of that.
    """
    # Fill the assets directory. The frontend route serves a compressed copy of
    # each file instead of the file itself, so write both.
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()

    for file_name in DIRECTORY_FILES:
        content = b"some content"
        (assets_dir / file_name).write_bytes(content)
        (assets_dir / f"{file_name}.gz").write_bytes(gzip.compress(content))

    # Point the built-in file routes at the same directory as the developer's
    # assets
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


def _host(
    client: fastapi.testclient.TestClient,
    asset: assets.HostedAsset,
) -> str:
    """
    Hosts an asset on the client's server and returns the URL to fetch it from.

    The server holds hosted assets only as long as something else keeps them
    alive, so callers must keep a reference to the asset until they are done
    requesting it.
    """
    server = t.cast(fastapi_server.FastapiServer, client.app)
    return str(server.weakly_host_asset(asset))


@pytest.mark.parametrize(
    "kind",
    ["bytes", "file", "cached url", "fetched url"],
)
def test_every_kind_of_temp_asset_is_protected(
    client: fastapi.testclient.TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    """
    Checks that a temporary asset is protected no matter where its content is.

    A temporary asset's content can live in memory, in a file on disk, or at a
    URL that Rio fetches and serves itself, either from a local copy or straight
    from the internet. The server sends each of these in its own way, so each
    one is checked for its declared type, for forbidding browsers to guess the
    type, and for the sandbox.
    """
    # Create an asset of the given kind, holding a malicious SVG
    if kind == "bytes":
        asset = assets.Asset.new(MALICIOUS_SVG, media_type="image/svg+xml")

    elif kind == "file":
        path = tmp_path / "upload.svg"
        path.write_bytes(MALICIOUS_SVG)
        asset = assets.Asset.new(path, media_type="image/svg+xml")

    elif kind == "cached url":
        # Place the local copy where the asset will look for it, so nothing is
        # downloaded
        monkeypatch.setattr(assets, "CACHE_DIR", tmp_path)
        asset = assets.Asset.new(
            rio.URL("https://example.com/cached.svg"),
            media_type="image/svg+xml",
            rehost=True,
            cache_locally=True,
        )
        assert asset.local_cache_path is not None
        asset.local_cache_path.write_bytes(MALICIOUS_SVG)

    else:
        # Answer the download without reaching the internet
        async def fake_download(
            self: assets.UrlAsset,
        ) -> tuple[bytes, str | None]:
            return MALICIOUS_SVG, None

        monkeypatch.setattr(
            assets.UrlAsset,
            "_fetch_from_internet",
            fake_download,
        )
        asset = assets.Asset.new(
            rio.URL("https://example.com/fetched.svg"),
            media_type="image/svg+xml",
            rehost=True,
        )

    # Fetch the asset, keeping it alive until the request is done
    assert isinstance(asset, assets.HostedAsset)
    response = client.get(_host(client, asset))

    # Check the headers that keep it from running as a page
    assert response.status_code == 200
    assert response.content == MALICIOUS_SVG
    assert response.headers["content-type"] == "image/svg+xml"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-security-policy"] == "sandbox"


def test_temp_assets_are_sandboxed(
    client: fastapi.testclient.TestClient,
) -> None:
    """
    Checks that a user's SVG is served so that it can't run as a page.

    This is the attack the headers exist for. The SVG is recognized and
    declared as an image, so it still displays in an image element, but the
    sandbox keeps its script from running when its URL is opened directly.
    """
    asset = assets.Asset.from_image(MALICIOUS_SVG)
    assert isinstance(asset, assets.HostedAsset)

    response = client.get(_host(client, asset))
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/svg+xml"
    assert response.headers["content-security-policy"] == "sandbox"


def test_temp_assets_of_unknown_type_are_generic_binary(
    client: fastapi.testclient.TestClient,
) -> None:
    """
    Checks that content of unknown type is declared as generic binary data.

    Leaving the type out would let browsers guess it from the content, and
    content that looks like a web page would be run as one. Generic binary data
    is downloaded instead when opened directly.
    """
    asset = assets.Asset.new(b"<html><script>alert(1)</script></html>")
    assert isinstance(asset, assets.HostedAsset)

    response = client.get(_host(client, asset))
    assert response.headers["content-type"] == "application/octet-stream"
    assert response.headers["content-security-policy"] == "sandbox"


def test_unsandboxed_pdfs_keep_their_type(
    client: fastapi.testclient.TestClient,
) -> None:
    """
    Checks that a PDF meant for display is served without the sandbox.

    Browsers' built-in PDF viewers refuse to show sandboxed files, so PDFs
    turn the sandbox off. They stay safe only because they are still declared
    as PDF and browsers may not guess otherwise, which is checked as well.
    """
    asset = assets.Asset.new(
        b"%PDF-1.4 not really a pdf",
        media_type="application/pdf",
        is_sandboxed=False,
    )
    assert isinstance(asset, assets.HostedAsset)

    response = client.get(_host(client, asset))
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" not in response.headers


def test_sandboxing_is_part_of_the_asset_identity() -> None:
    """
    Checks that sandboxed and unsandboxed assets are never mixed up.

    Assets for the same input are shared. If the sandbox setting weren't part
    of what makes them the same, an asset created with the sandbox off could be
    handed to code that expects it on.
    """
    sandboxed = assets.Asset.new(b"same bytes", media_type="application/pdf")
    unsandboxed = assets.Asset.new(
        b"same bytes",
        media_type="application/pdf",
        is_sandboxed=False,
    )

    assert sandboxed is not unsandboxed
    assert sandboxed.is_sandboxed
    assert not unsandboxed.is_sandboxed


def test_same_data_served_differently_gets_separate_urls(
    client: fastapi.testclient.TestClient,
) -> None:
    """
    Checks that the same data served in different ways doesn't share a URL.

    One piece of data can be hosted as several assets, such as once as a video
    and once without a declared type, or once with the sandbox and once without.
    The server keeps one asset per URL, so if these shared a URL, whichever was
    hosted last would decide the headers for all of them. Each one must instead
    have its own URL, and be served with its own headers.
    """
    # Host the same bytes in three different ways, keeping all of them alive
    # until the requests are done
    data = b"the same bytes"
    as_video = assets.Asset.new(data, media_type="video/mp4")
    untyped = assets.Asset.new(data)
    as_pdf = assets.Asset.new(
        data,
        media_type="application/pdf",
        is_sandboxed=False,
    )

    assert isinstance(as_video, assets.HostedAsset)
    assert isinstance(untyped, assets.HostedAsset)
    assert isinstance(as_pdf, assets.HostedAsset)

    urls = [_host(client, asset) for asset in (as_video, untyped, as_pdf)]

    # Make sure each got a URL of its own
    assert len(set(urls)) == 3

    # Make sure each is served the way it was created, regardless of the order
    # they were hosted in
    video_response = client.get(urls[0])
    assert video_response.headers["content-type"] == "video/mp4"
    assert video_response.headers["content-security-policy"] == "sandbox"

    untyped_response = client.get(urls[1])
    assert (
        untyped_response.headers["content-type"] == "application/octet-stream"
    )
    assert untyped_response.headers["content-security-policy"] == "sandbox"

    pdf_response = client.get(urls[2])
    assert pdf_response.headers["content-type"] == "application/pdf"
    assert "content-security-policy" not in pdf_response.headers


def test_asset_ids_depend_on_a_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Checks that an asset's id can't be computed from what identifies it.

    Anyone who has an asset's id can download the asset. Some assets are
    identified by something others can guess, such as a file's path, so the id
    has to mix in a secret that only the running program knows. The same path
    must therefore produce a different id once that secret is different.
    """
    # Compute the id of a file under the current secret. The assets are
    # created directly, so the second one isn't taken from the cache of
    # existing assets.
    path = Path("/data/invoices/42.pdf")
    original_id = assets.PathAsset(path).secret_id

    # Compute the id of the same file under a different secret
    monkeypatch.setattr(rio.utils, "_SECURE_HASH_SEED", b"another secret")
    other_id = assets.PathAsset(path).secret_id

    # Make sure the id changed with the secret
    assert original_id != other_id


def test_different_kinds_of_assets_never_share_an_id() -> None:
    """
    Checks that assets of different kinds get unrelated ids.

    A file, a text and some bytes can be identified by the same characters, such
    as a file named "foo" and a text that reads "foo". The kind of asset is part
    of its id, so these must still get entirely different hashes, not only a
    different tag in front.
    """
    # Create one asset of each kind, all identified by the same characters
    same_assets = [
        assets.BytesAsset(b"foo"),
        assets.StringAsset("foo"),
        assets.PathAsset(Path("foo")),
        assets.RehostedUrlAsset(rio.URL("foo")),
    ]

    # Make sure their hashes differ, ignoring the tag in front
    hashes = {asset.secret_id.partition("-")[2] for asset in same_assets}
    assert len(hashes) == len(same_assets)


def test_secure_hash_keeps_values_apart() -> None:
    """
    Checks that the secure hash knows where one value ends and the next begins.

    The hash combines several values, such as an asset's path and its type.
    Values that only add up to the same characters, such as "ab" followed by "c"
    and "a" followed by "bc", must still produce different hashes. Otherwise two
    different assets could end up with the same id.
    """
    assert rio.utils.secure_hash("ab", "c") != rio.utils.secure_hash("a", "bc")


@pytest.mark.parametrize("route", DIRECTORY_ROUTES)
@pytest.mark.parametrize("file_name, media_type", DIRECTORY_FILES.items())
def test_directory_files_are_typed_but_not_sandboxed(
    client: fastapi.testclient.TestClient,
    route: str,
    file_name: str,
    media_type: str,
) -> None:
    """
    Checks the headers of files served from a directory on disk.

    Only the developer and Rio itself put files into these directories, and
    they are meant to work when opened directly, so they are served without
    the sandbox. They still get a declared type, falling back to generic binary
    data when the extension doesn't reveal one, and browsers are forbidden to
    guess a different one. Because browsers then refuse to run scripts and
    stylesheets of any other type, the frontend's own files must be declared
    correctly, or no app would load.
    """
    response = client.get(f"{route}/{file_name}")
    assert response.status_code == 200
    assert response.headers["content-type"] == media_type
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" not in response.headers


@pytest.mark.parametrize(
    "file_name, media_type",
    [
        ("app.js", "text/javascript"),
        ("style.css", "text/css"),
    ],
)
def test_frontend_files_are_typed_on_misconfigured_machines(
    client: fastapi.testclient.TestClient,
    monkeypatch: pytest.MonkeyPatch,
    file_name: str,
    media_type: str,
) -> None:
    """
    Checks that scripts and stylesheets get their type from Rio, not the system.

    Rio usually asks the operating system which type a file extension stands
    for, but some machines are set up to call scripts and stylesheets plain
    text. Browsers refuse to run a script or apply a stylesheet declared that
    way, so the frontend would fail to load. This test pretends to be such a
    machine and checks that the frontend's files are still declared correctly.
    """
    # Pretend that the operating system calls every file plain text
    monkeypatch.setattr(
        "mimetypes.guess_type",
        lambda *args, **kwargs: ("text/plain", None),
    )

    # Fetch the file through the frontend's route
    response = client.get(f"/rio/frontend/assets/{file_name}")
    assert response.status_code == 200
    assert response.headers["content-type"] == media_type


async def test_pdf_viewer_turns_the_sandbox_off() -> None:
    """
    Checks that the PDF viewer serves its document without the sandbox.

    Browsers' built-in PDF viewers refuse to show sandboxed files, so the PDF
    viewer component has to turn the sandbox off for the document it displays,
    and declare it as a PDF so that this stays safe. Without this test, the
    viewer could lose that setting and go blank in most browsers while every
    other test still passes.
    """
    async with rio.testing.DummyClient(
        lambda: rio.PdfViewer(b"%PDF-1.4 not really a pdf")
    ) as test_client:
        viewer = test_client.get_component(rio.PdfViewer)
        asset = viewer._get_pdf_asset()

        assert asset.media_type == "application/pdf"
        assert not asset.is_sandboxed


@pytest.mark.parametrize(
    "data",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"></svg>',
        b"  \n\t<svg>",
        b'<?xml version="1.0" encoding="UTF-8"?>\n<svg/>',
        b"<!-- Created with an editor -->\n<svg width='1'/>",
        # A byte order mark and a document type with inline definitions, as
        # some editors write them
        b"\xef\xbb\xbf<?xml version='1.0'?>"
        b'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "svg11.dtd" ['
        b'<!ENTITY ns "http://www.w3.org/2000/svg">'
        b"]>\n<svg>",
    ],
)
def test_recognizes_svg_content(data: bytes) -> None:
    """
    Checks that SVG content is recognized from how it starts.

    Browsers only display SVGs whose type is declared, so they must be
    recognized. Editors may write various things before the SVG tag itself,
    such as an XML declaration or comments.
    """
    assert assets.detect_important_image_types(data) == "image/svg+xml"


@pytest.mark.parametrize(
    "data",
    [
        # A raster image that merely mentions an SVG tag, such as in metadata
        b"\x89PNG\r\n\x1a\n metadata: <svg>",
        b"<html><body><svg></svg></body></html>",
        b"<svgx>",
        b"",
    ],
)
def test_ignores_content_that_isnt_svg(data: bytes) -> None:
    """
    Checks that content which isn't an SVG document isn't labelled as one.

    Mislabelling a raster image as SVG would keep it from displaying, so an
    SVG tag somewhere in the middle of the content must not count.
    """
    assert assets.detect_important_image_types(data) is None
