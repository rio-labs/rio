# These tests are AI generated

"""
Tests that input components enforce their rules on the server.

The browser page keeps users from breaking an input's rules, such as changing a
disabled dropdown or typing a number above a maximum. Anyone can send the
server messages by hand though, so the server has to enforce the same rules.
These tests send such hand-made messages and check that the rules still hold.
"""

from __future__ import annotations

import math
from datetime import date

import pytest

import rio
import rio.testing

# Values that only pass for numbers, which no browser would send as a number
NON_NUMBERS = [True, math.inf, -math.inf, math.nan, "5", None]


async def test_disabled_dropdowns_ignore_changes() -> None:
    async with rio.testing.DummyClient(
        lambda: rio.Dropdown(
            {"Small": 1, "Large": 2},
            selected_value=1,
            is_sensitive=False,
        )
    ) as test_client:
        dropdown = test_client.get_component(rio.Dropdown)

        await dropdown._on_message_({"name": "Large"})

        assert dropdown.selected_value == 1


async def test_enabled_dropdowns_accept_changes() -> None:
    async with rio.testing.DummyClient(
        lambda: rio.Dropdown({"Small": 1, "Large": 2}, selected_value=1)
    ) as test_client:
        dropdown = test_client.get_component(rio.Dropdown)

        await dropdown._on_message_({"name": "Large"})

        assert dropdown.selected_value == 2


async def test_disabled_calendars_ignore_changes() -> None:
    async with rio.testing.DummyClient(
        lambda: rio.Calendar(date(2000, 1, 1), is_sensitive=False)
    ) as test_client:
        calendar = test_client.get_component(rio.Calendar)

        await calendar._on_message_({"year": 2030, "month": 6, "day": 15})

        assert calendar.value == date(2000, 1, 1)


async def test_enabled_calendars_accept_changes() -> None:
    async with rio.testing.DummyClient(
        lambda: rio.Calendar(date(2000, 1, 1))
    ) as test_client:
        calendar = test_client.get_component(rio.Calendar)

        await calendar._on_message_({"year": 2030, "month": 6, "day": 15})

        assert calendar.value == date(2030, 6, 15)


@pytest.mark.parametrize(
    "sent_value, expected_value",
    [
        (5, 5),
        (-1000, 1),
        (1000, 10),
        (3.14159, 3.14),
    ],
    ids=["allowed", "below minimum", "above maximum", "extra decimals"],
)
async def test_number_inputs_keep_values_within_their_rules(
    sent_value: float,
    expected_value: float,
) -> None:
    async with rio.testing.DummyClient(
        lambda: rio.NumberInput(5, minimum=1, maximum=10, decimals=2)
    ) as test_client:
        number_input = test_client.get_component(rio.NumberInput)

        # Record what the change handler is told
        reported_values: list[float] = []
        number_input.on_change = lambda event: reported_values.append(
            event.value
        )

        await number_input._on_message_(
            {"type": "confirm", "value": sent_value}
        )

        assert number_input.value == expected_value

        if sent_value != 5:
            assert reported_values == [expected_value]


@pytest.mark.parametrize("sent_value", NON_NUMBERS, ids=repr)
async def test_number_inputs_refuse_non_numbers(sent_value: object) -> None:
    async with rio.testing.DummyClient(
        lambda: rio.NumberInput(5)
    ) as test_client:
        number_input = test_client.get_component(rio.NumberInput)

        with pytest.raises(AssertionError):
            await number_input._on_message_(
                {"type": "confirm", "value": sent_value}
            )

        assert number_input.value == 5


@pytest.mark.parametrize(
    "sent_value, expected_value",
    [
        (4, 4),
        (4.000000000001, 4.000000000001),
        (-50, 0),
        (50, 10),
        (4.4, 4),
    ],
    ids=[
        "allowed",
        "rounding error",
        "below minimum",
        "above maximum",
        "between steps",
    ],
)
async def test_sliders_keep_values_within_their_rules(
    sent_value: float,
    expected_value: float,
) -> None:
    async with rio.testing.DummyClient(
        lambda: rio.Slider(value=5, minimum=0, maximum=10, step=1)
    ) as test_client:
        slider = test_client.get_component(rio.Slider)

        # Record what the change handler is told
        reported_values: list[float] = []
        slider.on_change = lambda event: reported_values.append(event.value)

        await test_client.session._component_state_update(
            slider._id_, {"value": sent_value}
        )

        assert slider.value == expected_value
        assert reported_values == [expected_value]


@pytest.mark.parametrize("sent_value", NON_NUMBERS, ids=repr)
async def test_sliders_refuse_non_numbers(sent_value: object) -> None:
    async with rio.testing.DummyClient(
        lambda: rio.Slider(value=0.5)
    ) as test_client:
        slider = test_client.get_component(rio.Slider)

        with pytest.raises(AssertionError):
            await test_client.session._component_state_update(
                slider._id_, {"value": sent_value}
            )

        assert slider.value == 0.5
