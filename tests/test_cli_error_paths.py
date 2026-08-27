import subprocess
import sys

def test_cli_invalid_command():
    result = subprocess.run(
        [sys.executable, "-m", "orvienm.cli", "unknown"],
        capture_output=True,
        text=True
    )

    assert result.returncode != 0
    assert "Unknown command" in result.stdout or result.stderr

def test_cli_missing_file():
    result = subprocess.run(
        [sys.executable, "-m", "orvienm.cli", "validate", "nonexistent.yaml"],
        capture_output=True,
        text=True
    )

    assert result.returncode != 0

import tempfile
from pathlib import Path

def test_cli_invalid_yaml():
    with tempfile.TemporaryDirectory() as tmp:
        file_path = Path(tmp) / "bad.yaml"
        file_path.write_text("invalid: [unclosed")

        result = subprocess.run(
            [sys.executable, "-m", "orvienm.cli", "validate", str(file_path)],
            capture_output=True,
            text=True
        )

        assert result.returncode != 0

def test_cli_doctor_strict_failure(tmp_path):
    # cria estrutura vazia
    bad_file = tmp_path / "test.orv.yaml"
    bad_file.write_text("""
version: 1
structure:
  name: test
  directories:
    - src
""")

    result = subprocess.run(
        [sys.executable, "-m", "orvienm.cli", "doctor", str(bad_file), "--strict"],
        capture_output=True,
        text=True,
        cwd=tmp_path
    )

    assert result.returncode != 0