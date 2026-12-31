import alt_pytest_asyncio.protocols
import pytest

from rio.testing import prepare_browser_client


# Somewhat counter-intuitively, `scope='module'` would be incorrect here. That
# would execute the fixture once for each submodule. Scoping it to the session
# instead does exactly what we want: It runs only once, and only if it's needed.
@pytest.fixture(scope="session", autouse=True)
async def manage_server(
    async_timeout: alt_pytest_asyncio.protocols.AsyncTimeout,
):
    # Allow more time than the default for tests, since launching the browser
    # can be slow. The timeout is in seconds, and applies separately to the
    # startup and the shutdown.
    async_timeout.set_timeout_seconds(60)

    # Keep the browser and web server running until all tests are done
    async with prepare_browser_client():
        yield
