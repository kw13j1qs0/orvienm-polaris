"""Regression tests for output encoding safety and policy scope.

Covers:
    E-13  CLI output must not crash on a console that cannot encode glyphs
    E-09  Policy must evaluate the declared structure, not the working directory
"""

import io
import os
import sys

import pytest

from orvienm import ui
from orvienm.engine import apply_structure, graph_structure, plan_structure
from orvienm.policy import run_policy


class LegacyConsole(io.StringIO):
    """A stream that reports a code page unable to encode box glyphs."""

    encoding = "cp1252"


class EncodinglessStream(io.StringIO):
    """A stream exposing no encoding at all, as some capture layers do."""

    encoding = None


def spec(directories, name="platform", policy=None):
    data = {
        "version": 1,
        "structure": {"name": name, "directories": list(directories)},
    }
    if policy is not None:
        data["policy"] = policy
    return data


# ---------------------------------------------------------------------------
# E-13 — encoding-safe output
# ---------------------------------------------------------------------------

def test_glyph_falls_back_when_stream_cannot_encode(monkeypatch):
    monkeypatch.setattr(sys, "stdout", LegacyConsole())
    assert ui.glyph("✔", "OK") == "OK"


class UnicodeConsole(io.StringIO):
    """A stream that reports a codec able to encode the preferred glyphs."""

    encoding = "utf-8"


def test_glyph_used_when_stream_can_encode(monkeypatch):
    monkeypatch.setattr(sys, "stdout", UnicodeConsole())
    assert ui.glyph("✔", "OK") == "✔"


def test_glyph_falls_back_when_stream_reports_no_encoding(monkeypatch):
    monkeypatch.setattr(sys, "stdout", EncodinglessStream())
    assert ui.glyph("✔", "OK") == "OK"


@pytest.mark.parametrize("render", [ui.success, ui.warning, ui.error])
def test_status_messages_encode_on_a_legacy_console(monkeypatch, render):
    monkeypatch.setattr(sys, "stdout", LegacyConsole())
    rendered = render("something happened")

    # The whole line must survive the console's own codec.
    rendered.encode("cp1252")
    assert "something happened" in rendered


def test_plan_output_encodes_on_a_legacy_console(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    stream = LegacyConsole()
    monkeypatch.setattr(sys, "stdout", stream)

    plan_structure(spec(["services/api"]))

    stream.getvalue().encode("cp1252")


def test_graph_output_encodes_on_a_legacy_console(monkeypatch):
    stream = LegacyConsole()
    monkeypatch.setattr(sys, "stdout", stream)

    graph_structure(spec(["services/api"]))

    stream.getvalue().encode("cp1252")


# ---------------------------------------------------------------------------
# E-09 — policy scope
# ---------------------------------------------------------------------------

def write_config(directory, data):
    import yaml

    path = os.path.join(directory, ".orvienm.yaml")
    with open(path, "w", encoding="utf-8") as f:
        yaml.dump(data, f, sort_keys=False)
    return path


def test_policy_ignores_forbidden_name_outside_the_structure(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    data = spec(["core"], policy={"forbid": ["secrets"]})
    config = write_config(str(tmp_path), data)

    apply_structure(data)
    os.makedirs("secrets")  # beside the config, not inside the structure
    capsys.readouterr()

    assert run_policy(config) is True
    assert "Policy status: OK" in capsys.readouterr().out


def test_policy_reports_forbidden_name_inside_the_structure(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    data = spec(["core"], policy={"forbid": ["secrets"]})
    config = write_config(str(tmp_path), data)

    apply_structure(data)
    os.makedirs(os.path.join("platform", "secrets"))
    capsys.readouterr()

    assert run_policy(config) is False
    assert "forbidden directory: secrets" in capsys.readouterr().out


def test_policy_finds_a_nested_violation(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    data = spec(["core"], policy={"forbid": ["secrets"]})
    config = write_config(str(tmp_path), data)

    apply_structure(data)
    os.makedirs(os.path.join("platform", "core", "secrets"))
    capsys.readouterr()

    assert run_policy(config) is False
    assert "core/secrets" in capsys.readouterr().out


def test_policy_without_rules_is_a_pass(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    config = write_config(str(tmp_path), spec(["core"]))

    assert run_policy(config) is True
    assert "No policy rules defined." in capsys.readouterr().out


def test_policy_before_apply_reports_nothing_to_check(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    config = write_config(
        str(tmp_path), spec(["core"], policy={"forbid": ["secrets"]})
    )

    assert run_policy(config) is True
    assert "not found" in capsys.readouterr().out
