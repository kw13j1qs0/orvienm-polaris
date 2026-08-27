"""`structure.name` names a child root, in every command including init.

Init used to name the structure after the current directory and then create
the declared directories *in* the current directory. The specification pointed
at a child root that did not exist while its contents sat one level above it,
so the first apply produced a second nested root beside them. These tests pin
the corrected model: init declares, apply materialises, and the workspace
converges.
"""

import os
import subprocess
import sys

import yaml

from orvienm.engine import init_project


def run_cli(args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "orvienm.cli", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def test_init_declares_a_child_root_without_creating_anything(tmp_path):
    result = run_cli(["init", "platform"], tmp_path)

    assert result.returncode == 0

    config = yaml.safe_load((tmp_path / ".orvienm.yaml").read_text(encoding="utf-8"))
    assert config["structure"]["name"] == "platform"

    # Init writes a specification and stops. Materialising it is Apply's job.
    assert not (tmp_path / "platform").exists()
    assert not (tmp_path / "core").exists()
    assert sorted(os.listdir(tmp_path)) == [".orvienm.yaml"]


def test_init_honours_its_name_argument(tmp_path):
    # The argument was previously declared and ignored, so every project was
    # named after the current directory no matter what the user typed.
    run_cli(["init", "chosen-name"], tmp_path)

    config = yaml.safe_load((tmp_path / ".orvienm.yaml").read_text(encoding="utf-8"))
    assert config["structure"]["name"] == "chosen-name"
    assert config["structure"]["name"] != tmp_path.name


def test_init_requires_a_name(tmp_path):
    result = run_cli(["init"], tmp_path)

    # Without a name there is no child root to declare, and deriving one from
    # the current directory is what produced the doubled root.
    assert result.returncode != 0


def test_init_is_idempotent_and_never_overwrites(tmp_path):
    run_cli(["init", "platform"], tmp_path)
    original = (tmp_path / ".orvienm.yaml").read_text(encoding="utf-8")

    result = run_cli(["init", "different"], tmp_path)

    assert result.returncode == 0
    assert "already initialized" in result.stdout
    assert (tmp_path / ".orvienm.yaml").read_text(encoding="utf-8") == original


def test_init_project_reports_whether_it_wrote_anything(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert init_project("platform") is True
    assert init_project("platform") is False


def test_first_run_lifecycle_converges_after_init(tmp_path):
    assert run_cli(["init", "platform"], tmp_path).returncode == 0
    assert run_cli(["validate", ".orvienm.yaml"], tmp_path).returncode == 0

    first_plan = run_cli(["plan"], tmp_path)
    assert first_plan.returncode == 0
    assert "+ create platform/" in first_plan.stdout

    assert run_cli(["apply"], tmp_path).returncode == 0

    # The declared root is created beneath the directory the command ran in,
    # and nothing is created beside it.
    assert (tmp_path / "platform" / "core").is_dir()
    assert not (tmp_path / "platform" / "platform").exists()
    assert not (tmp_path / "core").exists()

    second_plan = run_cli(["plan"], tmp_path)
    assert "Create:     0" in second_plan.stdout

    assert run_cli(["verify", ".orvienm.yaml"], tmp_path).returncode == 0
    assert run_cli(["doctor", ".orvienm.yaml", "--strict"], tmp_path).returncode == 0
    assert run_cli(["status", ".orvienm.yaml"], tmp_path).returncode == 0


def test_apply_after_init_does_not_double_the_root(tmp_path):
    run_cli(["init", "platform"], tmp_path)
    run_cli(["apply"], tmp_path)
    run_cli(["apply"], tmp_path)

    nested = tmp_path / "platform" / "platform"
    assert not nested.exists()
