"""Doctor reports by default and gates under --strict.

STRICT_BEHAVIOR_MATRIX.md is the contract: detection is identical in both
modes and only the consequence differs. The flag previously changed nothing,
because every non-healthy diagnosis exited 2 with or without it, which left
CI_INTEGRATION_GUIDE.md documenting a gate that was not one.
"""

import subprocess
import sys


SPEC = """version: 1
structure:
  name: platform
  directories:
    - core
    - governance
"""


def run_cli(args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "orvienm.cli", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def build_workspace(tmp_path, healthy=True):
    (tmp_path / ".orvienm.yaml").write_text(SPEC, encoding="utf-8")

    (tmp_path / "platform" / "core").mkdir(parents=True)
    if healthy:
        (tmp_path / "platform" / "governance").mkdir(parents=True)
        run_cli(["apply", ".orvienm.yaml"], tmp_path)


def test_healthy_workspace_exits_zero_in_both_modes(tmp_path):
    build_workspace(tmp_path)

    assert run_cli(["doctor", ".orvienm.yaml"], tmp_path).returncode == 0
    assert run_cli(["doctor", ".orvienm.yaml", "--strict"], tmp_path).returncode == 0


def test_critical_diagnosis_is_informational_by_default(tmp_path):
    build_workspace(tmp_path, healthy=False)

    result = run_cli(["doctor", ".orvienm.yaml"], tmp_path)

    assert result.returncode == 0
    assert "Diagnosis: CRITICAL" in result.stdout


def test_critical_diagnosis_blocks_under_strict(tmp_path):
    build_workspace(tmp_path, healthy=False)

    result = run_cli(["doctor", ".orvienm.yaml", "--strict"], tmp_path)

    assert result.returncode == 2
    assert "Diagnosis: CRITICAL" in result.stdout


def test_strict_does_not_change_the_json_schema(tmp_path):
    build_workspace(tmp_path, healthy=False)

    plain = run_cli(["doctor", ".orvienm.yaml", "--json"], tmp_path)
    strict = run_cli(["doctor", ".orvienm.yaml", "--json", "--strict"], tmp_path)

    assert plain.stdout == strict.stdout
    assert plain.returncode == 0
    assert strict.returncode == 2


def test_missing_root_blocks_under_strict(tmp_path):
    (tmp_path / ".orvienm.yaml").write_text(SPEC, encoding="utf-8")

    assert run_cli(["doctor", ".orvienm.yaml"], tmp_path).returncode == 0
    assert run_cli(["doctor", ".orvienm.yaml", "--strict"], tmp_path).returncode == 2
