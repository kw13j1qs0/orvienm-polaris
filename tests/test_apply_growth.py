"""Regression tests for E-16: apply must grow an already-existing structure.

Apply is additive and conservative. Given a valid specification it creates
what is declared and missing, preserves what is already there, and never
removes or overwrites anything it did not declare.

The engine-level tests drive apply_structure() directly, with no lock and no
drift gate involved - that separation is deliberate. Growing the filesystem
and authorising a specification change are different concerns, and the drift
gate is exercised on its own at the end of this module and in
test_lock_freshness.py.
"""

import json
import os
import sys

import pytest

from orvienm.cli import main
from orvienm.engine import apply_structure, verify_structure, diagnose_structure


def spec(*directories, name="platform"):
    return {
        "version": 1,
        "structure": {"name": name, "directories": list(directories)},
    }


# ---------------------------------------------------------------------------
# 1-4: creating what is declared and missing
# ---------------------------------------------------------------------------

def test_existing_root_gains_a_new_sibling(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))

    assert apply_structure(spec("core", "data")) == "grown"
    assert os.path.isdir(os.path.join("platform", "data"))
    assert os.path.isdir(os.path.join("platform", "core"))


def test_existing_root_gains_a_nested_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))

    assert apply_structure(spec("core", "services/api/v1")) == "grown"
    assert os.path.isdir(os.path.join("platform", "services", "api", "v1"))
    assert os.path.isdir(os.path.join("platform", "services")), "ancestors are created"


def test_multiple_missing_directories_are_all_created(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))

    assert apply_structure(spec("core", "data", "docs", "ops/ci")) == "grown"
    for path in [("data",), ("docs",), ("ops", "ci")]:
        assert os.path.isdir(os.path.join("platform", *path))


def test_some_declared_present_some_missing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core", "data"))

    marker = os.path.join("platform", "core", "keep.txt")
    with open(marker, "w", encoding="utf-8") as f:
        f.write("existing content")

    assert apply_structure(spec("core", "data", "audit")) == "grown"
    assert os.path.isdir(os.path.join("platform", "audit"))
    with open(marker, encoding="utf-8") as f:
        assert f.read() == "existing content", "an existing directory is untouched"


# ---------------------------------------------------------------------------
# 5-6: undeclared content is preserved
# ---------------------------------------------------------------------------

def test_undeclared_sibling_directory_is_preserved(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))
    os.makedirs(os.path.join("platform", "build"))

    assert apply_structure(spec("core", "data")) == "grown"
    assert os.path.isdir(os.path.join("platform", "build")), "apply never removes"


def test_undeclared_nested_content_is_preserved(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))

    os.makedirs(os.path.join("platform", "core", "scratch"))
    note = os.path.join("platform", "core", "scratch", "notes.txt")
    with open(note, "w", encoding="utf-8") as f:
        f.write("user data")

    apply_structure(spec("core", "data"))

    assert os.path.isdir(os.path.join("platform", "core", "scratch"))
    with open(note, encoding="utf-8") as f:
        assert f.read() == "user data", "undeclared files survive untouched"


# ---------------------------------------------------------------------------
# 7-10: convergence and post-growth health
# ---------------------------------------------------------------------------

def test_repeated_apply_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))
    grown = spec("core", "data")

    assert apply_structure(grown) == "grown"
    assert apply_structure(grown) == "compliant"
    assert apply_structure(grown) == "compliant"


def test_plan_converges_after_growth(tmp_path, monkeypatch, capsys):
    from orvienm.engine import plan_structure

    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))

    grown = spec("core", "data")
    apply_structure(grown)
    capsys.readouterr()

    plan_structure(grown)
    out = capsys.readouterr().out

    assert "Create:     0" in out, "plan and apply must agree after a growth"


def test_verify_is_valid_after_growth(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))

    grown = spec("core", "services/api")
    apply_structure(grown)

    assert verify_structure(grown) is True


def test_doctor_is_healthy_after_growth(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))

    grown = spec("core", "data")
    apply_structure(grown)

    report = diagnose_structure(grown)

    assert report["missing_directories"] == []
    assert report["orphan_directories"] == []


def test_dry_run_against_an_existing_root_creates_nothing(tmp_path, monkeypatch, capsys):
    """A dry run reports the gap it would close and touches nothing."""
    monkeypatch.chdir(tmp_path)
    apply_structure(spec("core"))
    capsys.readouterr()

    assert apply_structure(spec("core", "data"), dry_run=True) == "created"
    out = capsys.readouterr().out

    assert "data" in out
    assert not os.path.exists(os.path.join("platform", "data")), "dry run must not create"


def test_dry_run_on_a_compliant_workspace_reports_nothing_to_do(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    compliant = spec("core")
    apply_structure(compliant)
    capsys.readouterr()

    apply_structure(compliant, dry_run=True)

    assert "Nothing to create" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Ordering: a declared parent and a declared child, in either order
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "directories",
    [
        ("Financeiro/Contas a Pagar", "Financeiro"),
        ("Financeiro", "Financeiro/Contas a Pagar"),
    ],
)
def test_declared_parent_and_child_in_any_order(directories, tmp_path, monkeypatch):
    """Declaration order must not decide whether apply succeeds."""
    monkeypatch.chdir(tmp_path)

    assert apply_structure(spec(*directories)) == "created"
    assert os.path.isdir(os.path.join("platform", "Financeiro", "Contas a Pagar"))


# ---------------------------------------------------------------------------
# 11: growth is not a way around the drift gate
# ---------------------------------------------------------------------------

SPEC_ONE = "version: 1\nstructure:\n  name: platform\n  directories:\n    - core\n"
SPEC_TWO = "version: 1\nstructure:\n  name: platform\n  directories:\n    - core\n    - data\n"


def run(args):
    sys.argv = ["orvienm"] + args
    with pytest.raises(SystemExit) as exc:
        main()
    return exc.value.code


def test_growth_does_not_bypass_the_drift_gate(tmp_path, monkeypatch):
    """An unacknowledged specification change still cannot touch the workspace."""
    monkeypatch.chdir(tmp_path)

    with open(".orvienm.yaml", "w", encoding="utf-8") as f:
        f.write(SPEC_ONE)
    run(["apply", ".orvienm.yaml"])

    with open(".orv.lock", encoding="utf-8") as f:
        before = json.load(f)["fingerprint"]

    with open(".orvienm.yaml", "w", encoding="utf-8") as f:
        f.write(SPEC_TWO)

    assert run(["apply", ".orvienm.yaml"]) == 3, "drift still blocks apply"
    assert not os.path.exists(os.path.join("platform", "data")), (
        "the blocked apply must not have grown the structure"
    )

    with open(".orv.lock", encoding="utf-8") as f:
        assert json.load(f)["fingerprint"] == before, "drift evidence survives"
