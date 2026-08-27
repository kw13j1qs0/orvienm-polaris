"""The Engine reports one version, everywhere.

`orvienm --version`, the version in `pyproject.toml` and the `orvienm_version`
recorded in `.orv.lock` drifted apart across four release tags: the CLI said
0.3.0 while packaging and every lock file written said 0.1.0. These tests hold
the three to the single canonical constant so they cannot separate again.
"""

import json
import pathlib
import re
import subprocess
import sys

import orvienm
from orvienm.fingerprint import generate_lock_file


PYPROJECT = pathlib.Path(__file__).resolve().parents[1] / "pyproject.toml"


def _pyproject_version() -> str:
    # Read with a regex rather than tomllib: requires-python allows 3.10,
    # where tomllib does not exist, and a parser is not worth a dependency.
    text = PYPROJECT.read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    assert match, "pyproject.toml declares no version"
    return match.group(1)


def test_canonical_version_is_the_alpha_release():
    assert orvienm.__version__ == "0.3.0"


def test_packaging_matches_the_canonical_version():
    assert _pyproject_version() == orvienm.__version__


def test_cli_version_banner_matches_the_canonical_version():
    result = subprocess.run(
        [sys.executable, "-m", "orvienm.cli", "--version"],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert result.stdout.strip() == f"Orvienm v{orvienm.__version__}"


def test_lock_metadata_names_the_engine_that_wrote_it():
    data = {
        "version": 1,
        "structure": {"name": "platform", "directories": ["core"]},
    }

    lock = generate_lock_file(data)

    assert lock["orvienm_version"] == orvienm.__version__


def test_applied_lock_file_records_the_canonical_version(tmp_path):
    spec = tmp_path / ".orvienm.yaml"
    spec.write_text(
        "version: 1\nstructure:\n  name: platform\n  directories:\n    - core\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [sys.executable, "-m", "orvienm.cli", "apply", str(spec)],
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )

    assert result.returncode == 0

    lock = json.loads((tmp_path / ".orv.lock").read_text(encoding="utf-8"))
    assert lock["orvienm_version"] == orvienm.__version__
