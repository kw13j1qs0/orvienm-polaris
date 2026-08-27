import sys
import pytest
from orvienm.cli import main


def run_cli_with_args(args):
    sys.argv = ["orvienm"] + args
    with pytest.raises(SystemExit) as exc:
        main()
    return exc.value.code


def test_cli_validate_success(tmp_path):
    file = tmp_path / "ok.yaml"
    file.write_text("""
version: 1
structure:
  name: proj
  directories:
    - src
""")

    code = run_cli_with_args(["validate", str(file)])
    assert code == 0


def test_cli_validate_missing_file():
    code = run_cli_with_args(["validate", "nonexistent.yaml"])
    assert code != 0


def test_cli_invalid_command():
    sys.argv = ["orvienm", "invalid"]
    with pytest.raises(SystemExit):
        main()

def test_cli_fingerprint(tmp_path):
    file = tmp_path / "ok.yaml"
    file.write_text("""
version: 1
structure:
  name: proj
  directories:
    - src
""")

    code = run_cli_with_args(["fingerprint", str(file)])
    assert code == 0

def test_cli_status(tmp_path):
    file = tmp_path / "ok.yaml"
    file.write_text("""
version: 1
structure:
  name: proj
  directories:
    - src
""")

    code = run_cli_with_args(["status", str(file)])
    assert code != 99  # só garantir que executou

def test_cli_apply_dry_run(tmp_path):
    file = tmp_path / "ok.yaml"
    file.write_text("""
version: 1
structure:
  name: proj
  directories:
    - src
""")

    code = run_cli_with_args(["apply", str(file), "--dry-run"])
    assert code == 0

VERIFY_SPEC = """
version: 1
structure:
  name: proj
  directories:
    - src
"""


def test_cli_verify_reports_success_for_an_applied_structure(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    file = tmp_path / "ok.yaml"
    file.write_text(VERIFY_SPEC)

    run_cli_with_args(["apply", str(file)])

    code = run_cli_with_args(["verify", str(file)])
    assert code == 0


def test_cli_verify_fails_when_the_structure_is_missing(tmp_path, monkeypatch):
    """Verification must be usable as a gate: a mismatch is a non-zero exit.

    This previously asserted 0 while the declared structure had never been
    created, which encoded the defect rather than the contract.
    """
    monkeypatch.chdir(tmp_path)
    file = tmp_path / "ok.yaml"
    file.write_text(VERIFY_SPEC)

    code = run_cli_with_args(["verify", str(file)])
    assert code == 2

