# These tests are AI generated

"""
Tests that icon names can't reach files outside the icon folders.

Rio serves icons to anyone who asks for one by name, and turns that name into a
path to the icon's file. A crafted name could point that path at other files on
the server, so Rio refuses names that leave the icon folders, and only looks on
disk for icon sets that have been registered.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rio import icon_registry
from rio.errors import AssetError

# Names that point outside the icon folders, either through the icon set or
# through the icon itself
ESCAPING_NAMES = [
    "../probe",
    "..\\..\\probe/probe",
    "C:\\Users/probe",
    "material/..\\probe",
    "material/probe:..",
]


@pytest.fixture
def icon_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """
    A temporary icon folder, with an SVG file placed just outside it.

    The file outside the folder is what a crafted name would try to read. It
    sits where stepping up out of the icon folders leads, so a name that
    reaches it gets an icon back instead of an error.
    """
    # Keep icon sets in the temporary folder
    icon_sets_dir = tmp_path / "icon_sets"
    (icon_sets_dir / "material").mkdir(parents=True)

    monkeypatch.setattr(
        icon_registry,
        "_icon_set_extraction_dir",
        lambda icon_set: icon_sets_dir / icon_set,
    )

    # Place the file that must stay out of reach
    (tmp_path / "probe.svg").write_text("<svg>secret</svg>")

    # Start without any icons remembered from other tests
    monkeypatch.setattr(icon_registry, "cached_icons", {})

    return icon_sets_dir


@pytest.mark.parametrize("icon_name", ESCAPING_NAMES)
def test_escaping_icon_names_are_invalid(icon_name: str) -> None:
    # Backslashes only separate folders on some systems, so check the names
    # themselves rather than relying on the files they would reach here
    with pytest.raises(AssetError):
        icon_registry.parse_icon_name(icon_name)


@pytest.mark.parametrize("icon_name", ESCAPING_NAMES)
def test_icon_names_cannot_leave_the_icon_folders(
    icon_folder: Path,
    icon_name: str,
) -> None:
    with pytest.raises(AssetError):
        icon_registry.get_icon_svg(icon_name)


def test_unregistered_icon_sets_are_refused(icon_folder: Path) -> None:
    # Create a folder for a set nobody registered
    (icon_folder / "unregistered").mkdir()
    (icon_folder / "unregistered" / "probe.svg").write_text("<svg></svg>")

    with pytest.raises(AssetError):
        icon_registry.get_icon_svg("unregistered/probe")


def test_registered_icons_still_load(icon_folder: Path) -> None:
    # Add an icon to a registered set
    (icon_folder / "material" / "castle.svg").write_text("<svg>castle</svg>")

    assert icon_registry.get_icon_svg("material/castle") == "<svg>castle</svg>"
