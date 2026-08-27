"""Regression tests for lock-file freshness and the drift gate.

Covers E-07: a successful apply must leave .orv.lock representing the
specification the workspace now stands on, without ever overwriting drift
evidence the user has not acknowledged.

These drive the CLI, because the lock write and the drift gate both live in
the command layer rather than in the engine.
"""

import json
import os
import sys

import pytest

from orvienm.cli import main

LOCK = ".orv.lock"

SPEC_ONE = """
version: 1
structure:
  name: platform
  directories:
    - core
"""

SPEC_TWO = """
version: 1
structure:
  name: platform
  directories:
    - core
    - data
"""


def run(args):
    sys.argv = ["orvienm"] + args
    with pytest.raises(SystemExit) as exc:
        main()
    return exc.value.code


def write_spec(path, body):
    with open(path, "w", encoding="utf-8") as f:
        f.write(body)


def test_lock_written_when_apply_creates_the_structure(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write_spec(".orvienm.yaml", SPEC_ONE)

    assert run(["apply", ".orvienm.yaml"]) == 0
    assert os.path.exists(LOCK)


def test_lock_written_when_the_structure_already_matched(tmp_path, monkeypatch):
    """Applying over a pre-existing compliant tree must still record identity.

    Previously the lock was written only when apply actually created something,
    so a workspace that already matched never started tracking a fingerprint
    and status reported ATTENTION REQUIRED indefinitely.
    """
    monkeypatch.chdir(tmp_path)
    write_spec(".orvienm.yaml", SPEC_ONE)
    os.makedirs(os.path.join("platform", "core"))

    assert run(["apply", ".orvienm.yaml"]) == 0
    assert os.path.exists(LOCK), "a compliant apply must record the specification"


def test_status_is_clean_after_applying_over_an_existing_structure(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    write_spec(".orvienm.yaml", SPEC_ONE)
    os.makedirs(os.path.join("platform", "core"))

    run(["apply", ".orvienm.yaml"])
    capsys.readouterr()

    assert run(["status", ".orvienm.yaml"]) == 0
    assert "CLEAN" in capsys.readouterr().out


def test_drift_still_blocks_apply_after_the_specification_changes(
    tmp_path, monkeypatch
):
    monkeypatch.chdir(tmp_path)
    write_spec(".orvienm.yaml", SPEC_ONE)
    run(["apply", ".orvienm.yaml"])

    write_spec(".orvienm.yaml", SPEC_TWO)

    assert run(["apply", ".orvienm.yaml"]) == 3, "drift must gate apply"


def test_drift_evidence_survives_a_blocked_apply(tmp_path, monkeypatch):
    """A changed specification must not silently overwrite the recorded one."""
    monkeypatch.chdir(tmp_path)
    write_spec(".orvienm.yaml", SPEC_ONE)
    run(["apply", ".orvienm.yaml"])

    with open(LOCK, encoding="utf-8") as f:
        before = json.load(f)["fingerprint"]

    write_spec(".orvienm.yaml", SPEC_TWO)
    run(["apply", ".orvienm.yaml"])

    with open(LOCK, encoding="utf-8") as f:
        after = json.load(f)["fingerprint"]

    assert after == before, "the blocked apply must leave the lock untouched"


def test_removing_the_lock_clears_the_gate_and_apply_grows_the_structure(
    tmp_path, monkeypatch
):
    """E-16: after the gate is cleared, apply creates the newly declared entry.

    Replaces a test that pinned the old limitation, where apply refused to
    create a directory under an existing root while plan reported "+ create"
    for that same entry.

    Removing the lock is the acknowledgement path the CLI itself prints when
    it blocks on drift ("Update YAML or remove .orv.lock to proceed"), so this
    is the supported workflow rather than a way around the gate.
    """
    monkeypatch.chdir(tmp_path)
    write_spec(".orvienm.yaml", SPEC_ONE)
    run(["apply", ".orvienm.yaml"])

    with open(LOCK, encoding="utf-8") as f:
        first = json.load(f)["fingerprint"]

    write_spec(".orvienm.yaml", SPEC_TWO)
    os.remove(LOCK)

    assert run(["apply", ".orvienm.yaml"]) == 0, "apply must grow the structure"
    assert os.path.isdir(os.path.join("platform", "data"))
    assert os.path.isdir(os.path.join("platform", "core")), "the existing entry survives"

    with open(LOCK, encoding="utf-8") as f:
        after = json.load(f)["fingerprint"]

    assert after != first, "the grown workspace stands on the new specification"

    # Apply converged: the new specification is now the recorded one, so a
    # repeat apply is compliant rather than blocked.
    assert run(["apply", ".orvienm.yaml"]) == 0


def test_dry_run_never_writes_a_lock(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    write_spec(".orvienm.yaml", SPEC_ONE)

    assert run(["apply", ".orvienm.yaml", "--dry-run"]) == 0
    assert not os.path.exists(LOCK)
