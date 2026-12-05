import pytest

import rio
from tests.utils.layouting import verify_layout


async def test_max_size_below_natural_size_has_no_effect() -> None:
    """
    A maximum below the component's natural size never shrinks it - the
    `min-content` floor wins, the same way a minimum below the natural size
    has no effect.
    """
    layouter = await verify_layout(
        lambda: rio.Stack(
            rio.Text(
                "short-text",
                max_width=1,
                key="child",
            ),
            min_width=50,
            min_height=10,
            align_x=0,
            align_y=0,
        )
    )

    child = layouter.get_layout_by_key("child")

    assert child.allocated_inner_width == child.natural_width


async def test_max_size_centers_the_component() -> None:
    """
    Without an alignment, a component that stops at its maximum is centered
    in the leftover space.
    """
    layouter = await verify_layout(
        lambda: rio.Stack(
            rio.Text(
                "hi",
                min_width=10,
                max_width=10,
                key="child",
            ),
            min_width=50,
            min_height=10,
            align_x=0,
            align_y=0,
            key="parent",
        )
    )

    parent = layouter.get_layout_by_key("parent")
    child = layouter.get_layout_by_key("child")

    assert parent.allocated_inner_width == 50
    assert parent.left_in_viewport_inner == 0

    assert child.allocated_inner_width == 10
    assert child.left_in_viewport_inner == 20


@pytest.mark.parametrize(
    ("align_x", "expected_left"),
    [
        (0, 0),
        (0.5, 20),
        (1, 40),
    ],
)
async def test_max_size_with_alignment(
    align_x: float, expected_left: float
) -> None:
    """
    An explicit alignment positions the component within the leftover space
    instead of centering it.
    """
    layouter = await verify_layout(
        lambda: rio.Stack(
            rio.Text(
                "hi",
                min_width=10,
                max_width=10,
                align_x=align_x,
                key="child",
            ),
            min_width=50,
            min_height=10,
            align_x=0,
            align_y=0,
        )
    )

    child = layouter.get_layout_by_key("child")

    assert child.allocated_inner_width == 10
    assert child.left_in_viewport_inner == expected_left


async def test_max_size_freezes_growers_and_hands_space_to_siblings() -> None:
    """
    A child that would grow past its maximum is frozen at it, and the surplus
    is handed to its siblings. This mirrors the "resolve flexible lengths"
    step of CSS flexbox, which is what the client uses.
    """
    layouter = await verify_layout(
        lambda: rio.Row(
            rio.Text(
                "a",
                min_width=10,
                max_width=10,
                grow_x=True,
                key="capped",
            ),
            rio.Text(
                "b",
                min_width=10,
                grow_x=True,
                key="growing",
            ),
            min_width=50,
            align_x=0,
            spacing=0,
        )
    )

    capped = layouter.get_layout_by_key("capped")
    growing = layouter.get_layout_by_key("growing")

    assert capped.allocated_inner_width == 10
    assert capped.left_in_viewport_inner == 0

    assert growing.allocated_inner_width == 40
    assert growing.left_in_viewport_inner == 10


async def test_max_size_redistributes_to_multiple_siblings() -> None:
    """
    The space a capped child can't use is split between all remaining
    growers, not just one of them.
    """
    layouter = await verify_layout(
        lambda: rio.Row(
            rio.Text(
                "a",
                min_width=10,
                max_width=10,
                grow_x=True,
                key="capped",
            ),
            rio.Text(
                "b",
                min_width=10,
                grow_x=True,
                key="sibling1",
            ),
            rio.Text(
                "c",
                min_width=10,
                grow_x=True,
                key="sibling2",
            ),
            min_width=60,
            align_x=0,
            spacing=0,
        )
    )

    capped = layouter.get_layout_by_key("capped")
    sibling1 = layouter.get_layout_by_key("sibling1")
    sibling2 = layouter.get_layout_by_key("sibling2")

    assert capped.allocated_inner_width == 10
    assert capped.left_in_viewport_inner == 0

    assert sibling1.allocated_inner_width == 25
    assert sibling1.left_in_viewport_inner == 10

    assert sibling2.allocated_inner_width == 25
    assert sibling2.left_in_viewport_inner == 35


async def test_max_size_leaves_leftover_at_the_end() -> None:
    """
    If every child is capped, the leftover space stays at the end, just like
    in a flexbox.
    """
    layouter = await verify_layout(
        lambda: rio.Row(
            rio.Text(
                "a",
                min_width=10,
                max_width=10,
                key="first",
            ),
            rio.Text(
                "b",
                min_width=10,
                max_width=10,
                key="second",
            ),
            min_width=50,
            align_x=0,
            spacing=0,
        )
    )

    first = layouter.get_layout_by_key("first")
    second = layouter.get_layout_by_key("second")

    assert first.allocated_inner_width == 10
    assert first.left_in_viewport_inner == 0

    assert second.allocated_inner_width == 10
    assert second.left_in_viewport_inner == 10


async def test_max_size_below_min_size_is_ignored() -> None:
    """
    A maximum below the minimum is contradictory. The minimum wins, so the
    component ends up at its minimum size.
    """
    layouter = await verify_layout(
        lambda: rio.Stack(
            rio.Text(
                "hi",
                min_width=20,
                max_width=10,
                key="child",
            ),
            min_width=50,
            min_height=10,
            align_x=0,
            align_y=0,
        )
    )

    child = layouter.get_layout_by_key("child")

    assert child.allocated_inner_width == 20


async def test_max_height_freezes_growers_and_hands_space_to_siblings() -> None:
    """
    The vertical axis behaves the same way as the horizontal one.
    """
    layouter = await verify_layout(
        lambda: rio.Column(
            rio.Text(
                "a",
                min_height=10,
                max_height=10,
                grow_y=True,
                key="capped",
            ),
            rio.Text(
                "b",
                min_height=10,
                grow_y=True,
                key="growing",
            ),
            min_height=40,
            align_y=0,
            spacing=0,
        )
    )

    capped = layouter.get_layout_by_key("capped")
    growing = layouter.get_layout_by_key("growing")

    assert capped.allocated_inner_height == 10
    assert capped.top_in_viewport_inner == 0

    assert growing.allocated_inner_height == 30
    assert growing.top_in_viewport_inner == 10
