"""A declared directory is satisfied only by a directory.

`os.path.exists` accepted a regular file standing where a directory was
declared, so verify, status, doctor and apply all reported a workspace as
compliant when it did not have the declared structure. Apply must reject the
collision rather than resolve it: the file is the user's, and nothing about
the declaration says it may be removed.
"""

import subprocess
import sys

from orvienm.engine import (
    apply_structure,
    diagnose_structure,
    verify_structure,
)


SPEC = """version: 1
structure:
  name: platform
  directories:
    - core
    - data
"""

DATA = {
    "version": 1,
    "structure": {"name": "platform", "directories": ["core", "data"]},
}


def run_cli(args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "orvienm.cli", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def build_collision(tmp_path):
    """A workspace where `data` is declared as a directory but is a file."""
    (tmp_path / ".orvienm.yaml").write_text(SPEC, encoding="utf-8")
    (tmp_path / "platform" / "core").mkdir(parents=True)
    (tmp_path / "platform" / "data").write_text("not a directory", encoding="utf-8")


def test_verify_rejects_a_file_standing_in_for_a_directory(tmp_path, monkeypatch):
    build_collision(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert verify_structure(DATA) is False


def test_doctor_reports_the_declared_directory_as_missing(tmp_path, monkeypatch):
    build_collision(tmp_path)
    monkeypatch.chdir(tmp_path)

    diagnosis = diagnose_structure(DATA)

    assert "data" in diagnosis["missing_directories"]
    assert diagnosis["diagnosis"] == "CRITICAL"


def test_verify_exits_two_at_the_cli(tmp_path):
    build_collision(tmp_path)

    result = run_cli(["verify", ".orvienm.yaml"], tmp_path)

    assert result.returncode == 2
    assert "Status: INVALID" in result.stdout


def test_status_does_not_call_the_workspace_compliant(tmp_path):
    build_collision(tmp_path)

    result = run_cli(["status", ".orvienm.yaml"], tmp_path)

    assert result.returncode == 2
    assert "Structure: INVALID" in result.stdout


def test_apply_fails_safely_and_preserves_the_file(tmp_path, monkeypatch):
    build_collision(tmp_path)
    monkeypatch.chdir(tmp_path)

    assert apply_structure(DATA) == "error"

    # The user's file is untouched: still a file, still its own content.
    collided = tmp_path / "platform" / "data"
    assert collided.is_file()
    assert collided.read_text(encoding="utf-8") == "not a directory"


def test_apply_exits_two_and_names_the_colliding_path(tmp_path):
    build_collision(tmp_path)

    result = run_cli(["apply", ".orvienm.yaml"], tmp_path)

    assert result.returncode == 2
    assert "platform/data" in result.stdout
    assert (tmp_path / "platform" / "data").read_text(encoding="utf-8") == "not a directory"


def test_apply_creates_nothing_when_a_collision_is_present(tmp_path):
    (tmp_path / ".orvienm.yaml").write_text(SPEC, encoding="utf-8")
    (tmp_path / "platform").mkdir()
    (tmp_path / "platform" / "data").write_text("not a directory", encoding="utf-8")

    result = run_cli(["apply", ".orvienm.yaml"], tmp_path)

    assert result.returncode == 2
    # `core` was missing and creatable, but Apply stops before touching disk
    # rather than leaving a half-created tree behind a reported failure.
    assert not (tmp_path / "platform" / "core").exists()


def test_a_file_standing_in_for_the_root_is_rejected(tmp_path):
    (tmp_path / ".orvienm.yaml").write_text(SPEC, encoding="utf-8")
    (tmp_path / "platform").write_text("not a directory", encoding="utf-8")

    assert run_cli(["verify", ".orvienm.yaml"], tmp_path).returncode == 2

    apply_result = run_cli(["apply", ".orvienm.yaml"], tmp_path)
    assert apply_result.returncode == 2
    assert (tmp_path / "platform").read_text(encoding="utf-8") == "not a directory"
