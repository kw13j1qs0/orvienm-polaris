import pytest
import yaml
import os
from orvienm.parser import load_file


def test_parser_load_valid_yaml(tmp_path):
    file = tmp_path / "valid.yaml"

    data = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["src"]
        }
    }

    file.write_text(yaml.dump(data))

    result = load_file(str(file))

    assert result["version"] == "1.0"
    assert result["structure"]["name"] == "proj"


def test_parser_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_file("non_existent_file.yaml")


def test_parser_invalid_yaml(tmp_path):
    file = tmp_path / "invalid.yaml"
    file.write_text(":: invalid ::: yaml :::")

    with pytest.raises(ValueError):
        load_file(str(file))