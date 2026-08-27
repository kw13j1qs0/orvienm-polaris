import pytest
from orvienm.validator import validate, ValidationError


def test_validate_success():
    data = {
        "version": "1.0",
        "structure": {
            "name": "my_project",
            "directories": ["src", "docs"]
        }
    }

    validate(data)


def test_validate_failure_missing_name():
    data = {
        "version": "1.0",
        "structure": {
            "directories": ["src"]
        }
    }

    with pytest.raises(ValidationError):
        validate(data)

def test_validate_missing_version():
    data = {
        "structure": {
            "name": "proj",
            "directories": ["src"]
        }
    }

    with pytest.raises(ValidationError):
        validate(data)


def test_validate_invalid_style():
    data = {
        "version": "1.0",
        "style": "random",
        "structure": {
            "name": "proj",
            "directories": ["src"]
        }
    }

    with pytest.raises(ValidationError):
        validate(data)


def test_validate_absolute_path():
    data = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["/absolute/path"]
        }
    }

    with pytest.raises(ValidationError):
        validate(data)


def test_validate_path_traversal():
    data = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["../hack"]
        }
    }

    with pytest.raises(ValidationError):
        validate(data)


def test_validate_duplicate_directories():
    data = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["src", "src"]
        }
    }

    with pytest.raises(ValidationError):
        validate(data)


def test_validate_invalid_character():
    data = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["bad|name"]
        }
    }

    with pytest.raises(ValidationError):
        validate(data)