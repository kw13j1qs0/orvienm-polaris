"""Regression tests for the Alpha core corrections.

Covers:
    E-02  Plan converges for nested declarations
    E-03  Doctor does not treat implied ancestors as orphans
    E-01  Plan reports undeclared paths without implying deletion
    E-05  verify_structure returns a status that matches what it prints
    E-04  graph_structure accepts show_edges and renders a hierarchy

These tests encode behaviour a user can observe, not internal structure.
"""

import os

import pytest

from orvienm.engine import (
    apply_structure,
    diagnose_structure,
    expand_expected_directories,
    graph_structure,
    plan_structure,
    verify_structure,
)


def spec(directories, name="platform"):
    return {
        "version": 1,
        "structure": {"name": name, "directories": list(directories)},
    }


def norm(paths):
    """Compare using the host separator, so assertions hold on Windows."""
    return {os.path.normpath(p) for p in paths}


# ---------------------------------------------------------------------------
# E-02 — expansion of declared paths into the directories they imply
# ---------------------------------------------------------------------------

def test_expand_single_directory():
    assert norm(expand_expected_directories(["core"])) == norm(["core"])


def test_expand_two_level_path():
    assert norm(expand_expected_directories(["services/api"])) == norm(
        ["services", "services/api"]
    )


def test_expand_three_level_path():
    assert norm(expand_expected_directories(["a/b/c"])) == norm(["a", "a/b", "a/b/c"])


def test_expand_siblings_collapse_shared_ancestor():
    expanded = expand_expected_directories(["services/api", "services/worker"])

    assert norm(expanded) == norm(["services", "services/api", "services/worker"])
    # The shared ancestor appears exactly once.
    assert len(expanded) == len(set(expanded))


def test_expand_is_independent_of_declaration_order():
    a = expand_expected_directories(["a/b", "c", "a/d"])
    b = expand_expected_directories(["c", "a/d", "a/b"])

    assert a == b, "expansion must be deterministic regardless of order"


def test_expand_ignores_redundant_prefixes():
    assert norm(expand_expected_directories(["./core"])) == norm(["core"])


# ---------------------------------------------------------------------------
# E-02 — Plan converges after Apply
# ---------------------------------------------------------------------------

def test_plan_converges_after_apply_for_nested_paths(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["services/api", "services/worker", "data/raw"])

    apply_structure(data)
    capsys.readouterr()

    plan_structure(data)
    out = capsys.readouterr().out

    assert "create" not in out, "a fully applied structure must plan no creations"
    assert "Create:     0" in out
    assert "Undeclared: 0" in out
    assert out.count("= keep") == 5


def test_plan_lists_implied_ancestors_before_apply(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["services/api"])

    plan_structure(data)
    out = capsys.readouterr().out

    # Both the ancestor and the leaf are created by Apply, so both are planned.
    assert "+ create services/" in out
    assert "+ create services/api/" in out


# ---------------------------------------------------------------------------
# E-01 — Plan does not advertise deletions Apply will not perform
# ---------------------------------------------------------------------------

def test_plan_reports_undeclared_without_removal_language(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["core"])

    apply_structure(data)
    os.makedirs(os.path.join("platform", "build"))
    capsys.readouterr()

    plan_structure(data)
    out = capsys.readouterr().out

    assert "? undeclared build/" in out
    assert "Undeclared: 1" in out
    assert "remove" not in out.lower(), "Apply never deletes; Plan must not say remove"
    assert "delete" not in out.lower()


def test_apply_preserves_undeclared_directories(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["core"])

    apply_structure(data)
    extra = os.path.join("platform", "build")
    os.makedirs(extra)

    apply_structure(data)
    capsys.readouterr()

    assert os.path.isdir(extra), "Apply must never remove an undeclared directory"


# ---------------------------------------------------------------------------
# E-03 — Doctor and implied ancestors
# ---------------------------------------------------------------------------

def test_doctor_healthy_after_apply_of_nested_paths(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["services/api", "data/raw"])

    apply_structure(data)
    capsys.readouterr()

    diagnosis = diagnose_structure(data)

    assert diagnosis["orphan_directories"] == [], (
        "directories Apply created for a nested path are not orphans"
    )
    assert diagnosis["missing_directories"] == []
    assert diagnosis["diagnosis"] == "HEALTHY"


def test_doctor_still_reports_genuine_orphans(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["services/api"])

    apply_structure(data)
    os.makedirs(os.path.join("platform", "scratch"))
    capsys.readouterr()

    diagnosis = diagnose_structure(data)

    assert norm(diagnosis["orphan_directories"]) == norm(["scratch"])
    assert diagnosis["diagnosis"] == "CRITICAL"


# ---------------------------------------------------------------------------
# E-05 — verify_structure reports a status callers can act on
# ---------------------------------------------------------------------------

def test_verify_returns_true_when_structure_is_complete(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["services/api"])

    apply_structure(data)
    capsys.readouterr()

    assert verify_structure(data) is True
    assert "Status: VALID" in capsys.readouterr().out


def test_verify_returns_false_when_root_is_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    assert verify_structure(spec(["core"])) is False
    assert "Status: INVALID" in capsys.readouterr().out


def test_verify_returns_false_when_a_declared_directory_is_missing(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    data = spec(["core", "data"])

    apply_structure(data)
    os.rmdir(os.path.join("platform", "data"))
    capsys.readouterr()

    assert verify_structure(data) is False
    assert "Status: INVALID" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# E-04 — graph no longer raises on the CLI's call signature
# ---------------------------------------------------------------------------

def test_graph_accepts_show_edges_keyword(capsys):
    """The CLI calls graph_structure(data, show_edges=...); it must not raise."""
    graph_structure(spec(["services/api"]), show_edges=False)
    out = capsys.readouterr().out

    assert "platform" in out
    assert "services" in out
    assert "api" in out


def test_graph_with_edges_does_not_claim_relationship_support(capsys):
    graph_structure(spec(["core"]), show_edges=True)
    out = capsys.readouterr().out

    assert "Edges" in out
    assert "none" in out, (
        "the validator rejects relationship keys, so graph must not imply support"
    )


def test_graph_defaults_to_no_edges(capsys):
    graph_structure(spec(["core"]))
    assert "Edges" not in capsys.readouterr().out
