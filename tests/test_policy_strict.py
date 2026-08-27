"""Policy reports by default and gates under --strict.

Adding a `policy` block to a specification must not fail a pipeline that was
green the day before, so the default stays informational. `--strict` is the
opt-in that turns the same finding into a blocking failure, matching the shape
`doctor --strict` already uses.
"""

import subprocess
import sys


CLEAN_SPEC = """version: 1
structure:
  name: platform
  directories:
    - core
    - governance

policy:
  forbid:
    - tmp
    - backup
"""


def run_cli(args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "orvienm.cli", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def build_workspace(tmp_path, violation=False):
    spec = tmp_path / ".orvienm.yaml"
    spec.write_text(CLEAN_SPEC, encoding="utf-8")

    (tmp_path / "platform" / "core").mkdir(parents=True)
    (tmp_path / "platform" / "governance").mkdir(parents=True)

    if violation:
        (tmp_path / "platform" / "core" / "tmp").mkdir(parents=True)

    return spec


def test_clean_workspace_default_exits_zero(tmp_path):
    build_workspace(tmp_path)

    result = run_cli(["policy", ".orvienm.yaml"], tmp_path)

    assert result.returncode == 0
    assert "Policy status: OK" in result.stdout


def test_violation_default_reports_but_exits_zero(tmp_path):
    build_workspace(tmp_path, violation=True)

    result = run_cli(["policy", ".orvienm.yaml"], tmp_path)

    assert result.returncode == 0
    assert "Policy violation detected" in result.stdout
    assert "core/tmp" in result.stdout


def test_clean_workspace_strict_exits_zero(tmp_path):
    build_workspace(tmp_path)

    result = run_cli(["policy", ".orvienm.yaml", "--strict"], tmp_path)

    assert result.returncode == 0


def test_violation_strict_exits_non_zero(tmp_path):
    build_workspace(tmp_path, violation=True)

    result = run_cli(["policy", ".orvienm.yaml", "--strict"], tmp_path)

    assert result.returncode == 2
    assert "Policy violation detected" in result.stdout


def test_strict_still_scans_the_declared_root_not_the_working_directory(tmp_path):
    build_workspace(tmp_path)

    # A forbidden name beside the declared root is outside what the policy
    # governs, so it must not fail even under --strict.
    (tmp_path / "tmp").mkdir()

    result = run_cli(["policy", ".orvienm.yaml", "--strict"], tmp_path)

    assert result.returncode == 0
