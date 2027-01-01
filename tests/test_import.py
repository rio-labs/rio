import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "statement",
    ["import rio", "from rio import App"],
)
def test_import_does_not_write_to_terminal(statement: str) -> None:
    # Test in a fresh interpreter, since normal test collection imports Rio.
    result = subprocess.run(
        [sys.executable, "-c", f"{statement}; print('imported')"],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )

    assert result.stdout == "imported\n"
    assert result.stderr == ""
