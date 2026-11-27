"""
Tests that Rio refuses to open unsafe URLs.

An unsafe URL doesn't lead anywhere. Opening it runs code inside the app, with
the access of whoever opened it, such as with a `javascript:` URL. Apps often
build links from what their users entered, such as the homepage on a profile,
so such a URL can easily come from an attacker. Rio refuses to open unsafe
URLs, both from links and when navigating from Python, and logs a warning
instead.
"""

from __future__ import annotations

import asyncio
import typing as t

import pytest

import rio
import rio.testing
from rio import utils

# Unsafe URLs, which run code when opened, including the disguises browsers
# still accept: odd capitalization, spaces and control characters at either end, and
# tabs or line breaks anywhere
UNSAFE_URLS = [
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    " javascript:alert(1)",
    "\x01javascript:alert(1)",
    "javascript:alert(1) \n",
    "java\tscript:alert(1)",
    "java\nscript:alert(1)",
    "java\rscript:alert(1)",
    "javascript://%0aalert(1)",
]

# Safe URLs, which must keep working, including some that merely look unsafe
SAFE_URLS = [
    "https://example.com",
    "http://example.com/javascript:alert(1)",
    "/javascript-guide",
    "javascript-guide",
    "mailto:someone@example.com",
    "#javascript:alert(1)",
]


@pytest.mark.parametrize("url", UNSAFE_URLS)
def test_recognizes_unsafe_urls(url: str) -> None:
    """
    Checks that unsafe URLs are recognized, even in disguise.

    Browsers are lenient when reading URLs. They ignore the case of the scheme,
    spaces and control characters at either end, and tabs and line breaks
    anywhere. Each of these disguises still runs the code, so each must be
    recognized, both as text and once parsed into a URL.
    """
    assert not utils.is_safe_url(url)
    assert not utils.is_safe_url(rio.URL(url))


@pytest.mark.parametrize("url", SAFE_URLS)
def test_recognizes_safe_urls(url: str) -> None:
    """
    Checks that safe URLs aren't mistaken for unsafe ones.

    Refusing a URL breaks the link, so only URLs that actually run code may be
    refused. That includes URLs which merely mention `javascript:` somewhere
    other than at the start, such as in their path or fragment.
    """
    assert utils.is_safe_url(url)


@pytest.mark.parametrize("url", UNSAFE_URLS)
async def test_links_to_unsafe_urls_lead_nowhere(url: str) -> None:
    """
    Checks that a link to an unsafe URL is sent without a target.

    The link is still displayed, but the browser gets no address for it, so
    clicking it does nothing.
    """
    async with rio.testing.DummyClient(
        lambda: rio.Link("Homepage", target_url=url)
    ) as test_client:
        link = test_client.get_component(rio.Link)
        assert link._custom_serialize_()["targetUrl"] is None


async def test_links_to_safe_urls_keep_their_target() -> None:
    """
    Checks that a link to a safe URL is sent with its target.

    This makes sure the check for unsafe URLs doesn't break ordinary links.
    """
    async with rio.testing.DummyClient(
        lambda: rio.Link("Homepage", target_url="https://example.com")
    ) as test_client:
        link = test_client.get_component(rio.Link)
        target_url = link._custom_serialize_()["targetUrl"]
        assert target_url == "https://example.com"


@pytest.mark.parametrize("url", UNSAFE_URLS)
async def test_pdf_viewers_refuse_unsafe_urls(url: str) -> None:
    """
    Checks that a PDF viewer given an unsafe URL is sent no document.

    The browser gets no address at all, neither for the document nor for the
    download link shown when the document can't be displayed.
    """
    async with rio.testing.DummyClient(
        lambda: rio.PdfViewer(rio.URL(url))
    ) as test_client:
        viewer = test_client.get_component(rio.PdfViewer)
        assert viewer._custom_serialize_()["pdfUrl"] is None


async def test_pdf_viewers_keep_safe_urls() -> None:
    """
    Checks that a PDF viewer given a safe URL is sent that URL.

    This makes sure the check for unsafe URLs doesn't break ordinary documents.
    """
    async with rio.testing.DummyClient(
        lambda: rio.PdfViewer(rio.URL("https://example.com/document.pdf"))
    ) as test_client:
        viewer = test_client.get_component(rio.PdfViewer)
        pdf_url = viewer._custom_serialize_()["pdfUrl"]
        assert pdf_url == "https://example.com/document.pdf"


async def _navigate_and_record(
    url: str,
    app: rio.App | None = None,
) -> list[str]:
    """
    Navigates to the given URL and returns the JavaScript sent to the browser.

    Navigating to another site works by telling the browser to go there with
    a piece of JavaScript. This function records that JavaScript instead of
    sending it, so tests can see whether, and where, the browser was told to
    go.
    """
    # Record the JavaScript instead of sending it
    sent_javascript: list[str] = []

    async def record(java_script_source: str) -> t.Any:
        sent_javascript.append(java_script_source)

    if app is None:
        app = rio.App(build=lambda: rio.Text("Hello"))

    async with rio.testing.DummyClient(app) as client:
        client.session._evaluate_javascript = record  # type: ignore

        # Navigate, and give the navigation a moment to run
        client.session.navigate_to(url)

        for _ in range(10):
            await asyncio.sleep(0)

    return sent_javascript


@pytest.mark.parametrize("url", UNSAFE_URLS)
async def test_navigating_to_unsafe_urls_does_nothing(url: str) -> None:
    """
    Checks that navigating to an unsafe URL is refused.

    Navigation from Python hands external URLs to the browser, which opens
    them right away. An unsafe URL must never get that far.
    """
    assert await _navigate_and_record(url) == []


async def test_navigating_to_other_sites_still_works() -> None:
    """
    Checks that navigating to a safe external URL still reaches the browser.

    This makes sure the check for unsafe URLs doesn't break navigation to
    other sites. It also shows that the test above would notice if a URL
    reached the browser.
    """
    sent_javascript = await _navigate_and_record("https://example.com")
    assert any("https://example.com" in source for source in sent_javascript)


async def test_guards_cant_redirect_to_unsafe_urls() -> None:
    """
    Checks that a guard redirecting to an unsafe URL is refused as well.

    A page's guard can send the user somewhere else instead, often to a URL
    taken from the request, such as the page to return to after logging in.
    If that's an unsafe URL, the navigation must fail, just like when a guard
    crashes, and the URL must never reach the browser.
    """
    # Create an app with a page whose guard redirects to an unsafe URL
    app = rio.App(
        build=rio.PageView,
        pages=[
            rio.ComponentPage(
                name="Home",
                url_segment="",
                build=lambda: rio.Text("Home"),
            ),
            rio.ComponentPage(
                name="Guarded",
                url_segment="guarded",
                build=lambda: rio.Text("Guarded"),
                guard=lambda _: "javascript:alert(1)",
            ),
        ],
    )

    # Make sure navigating to that page fails without reaching the browser
    with pytest.raises(rio.NavigationFailed):
        await _navigate_and_record("/guarded", app)
