import asyncio

import rio
import rio.testing


class TallPage(rio.Component):
    def build(self) -> rio.Component:
        return rio.Rectangle(
            fill=rio.Color.RED,
            min_height=200,
        )


class OtherPage(rio.Component):
    def build(self) -> rio.Component:
        return rio.Rectangle(
            fill=rio.Color.BLUE,
            min_height=200,
        )


def build_app() -> rio.App:
    return rio.App(
        build=lambda: rio.ScrollContainer(
            rio.PageView(grow_y=True),
            scroll_y="auto",
            grow_y=True,
        ),
        pages=[
            rio.ComponentPage(
                name="Home",
                url_segment="",
                build=TallPage,
            ),
            rio.ComponentPage(
                name="Other",
                url_segment="other",
                build=OtherPage,
            ),
        ],
    )


GET_SCROLL_TOP_JS = """
() => {
    const container = document.querySelector(".rio-scroll-container");
    return container.firstElementChild.scrollTop;
}
"""


async def test_navigate_to_scrolls_user_scroll_containers_to_top() -> None:
    async with rio.testing.BrowserClient(build_app()) as client:
        # Give the browser a moment to render the page
        await asyncio.sleep(0.5)

        # Scroll the user's scroll container down
        await client.execute_js(
            """
            () => {
                const container = document.querySelector(
                    ".rio-scroll-container"
                );
                container.firstElementChild.scrollTop = 100;
            }
            """
        )
        assert await client.execute_js(GET_SCROLL_TOP_JS) == 100

        # Navigate to another page
        client.session.navigate_to("/other")
        await client.wait_for_refresh()

        # Wait for the smooth scroll animation to finish
        scroll_top = 100
        for _ in range(30):
            scroll_top = await client.execute_js(GET_SCROLL_TOP_JS)
            if scroll_top == 0:
                break
            await asyncio.sleep(0.1)

        assert scroll_top == 0
