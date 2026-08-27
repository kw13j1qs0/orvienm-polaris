import sys
import json
import pytest
from io import StringIO
from orvienm.cli import main


def create_valid_yaml(tmp_path):
    file = tmp_path / "valid.yaml"
    file.write_text(
        """
version: "1.0"
structure:
  name: proj
  directories:
    - src
"""
    )
    return file


def create_invalid_yaml(tmp_path):
    file = tmp_path / "invalid.yaml"
    file.write_text(
        """
structure:
  directories:
    - src
"""
    )
    return file


def run_cli_with_args(args, tmp_path):
    old_argv = sys.argv
    sys.argv = ["orvienm"] + args

    old_stdout = sys.stdout
    sys.stdout = StringIO()

    try:
        with pytest.raises(SystemExit) as e:
            main()
        output = sys.stdout.getvalue()
        return e.value.code, output
    finally:
        sys.argv = old_argv
        sys.stdout = old_stdout


def test_cli_validate_success_unit(tmp_path):
    file = create_valid_yaml(tmp_path)

    code, output = run_cli_with_args(
        ["validate", str(file)],
        tmp_path,
    )

    assert code == 0
    assert "Validation successful" in output


def test_cli_validate_failure_unit(tmp_path):
    file = create_invalid_yaml(tmp_path)

    code, output = run_cli_with_args(
        ["validate", str(file)],
        tmp_path,
    )

    assert code != 0
    assert "Validation failed" in output


def test_cli_fingerprint_unit(tmp_path):
    file = create_valid_yaml(tmp_path)

    code, output = run_cli_with_args(
        ["fingerprint", str(file)],
        tmp_path,
    )

    assert code == 0
    assert "SHA256:" in output