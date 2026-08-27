import subprocess
import sys
import json
import os
import yaml


def create_valid_yaml(tmp_path):
    data = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["src"]
        }
    }
    file = tmp_path / "valid.yaml"
    file.write_text(yaml.dump(data))
    return file


def create_invalid_yaml(tmp_path):
    data = {
        "structure": {
            "directories": ["src"]
        }
    }
    file = tmp_path / "invalid.yaml"
    file.write_text(yaml.dump(data))
    return file


def run_cli(args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "orvienm.cli"] + args,
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def test_cli_validate_success(tmp_path):
    file = create_valid_yaml(tmp_path)

    result = run_cli(["validate", str(file)], tmp_path)

    assert result.returncode == 0
    assert "Validation successful" in result.stdout


def test_cli_validate_failure(tmp_path):
    file = create_invalid_yaml(tmp_path)

    result = run_cli(["validate", str(file)], tmp_path)

    assert result.returncode != 0
    assert "Validation failed" in result.stdout


def test_cli_fingerprint(tmp_path):
    file = create_valid_yaml(tmp_path)

    result = run_cli(["fingerprint", str(file)], tmp_path)

    assert result.returncode == 0
    assert "SHA256:" in result.stdout


def test_cli_doctor_json(tmp_path):
    file = create_valid_yaml(tmp_path)

    # Create structure manually
    os.makedirs(tmp_path / "proj" / "src")

    result = run_cli(["doctor", str(file), "--json"], tmp_path)

    assert result.returncode in (0, 2)

    parsed = json.loads(result.stdout)
    assert "diagnosis" in parsed