import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "statement",
    ["import rio", "from rio import App"],
)
def test_import_does_not_write_to_terminal(statement: str) -> None:
    # Test a fresh interpreter: Revel used to alter the cursor at import time
    # and write ANSI escape codes even when stdout was redirected.
    result = subprocess.run(
        [sys.executable, "-c", f"{statement}; print('imported')"],
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout == "imported\n"
    assert result.stderr == ""
