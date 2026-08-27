import os
from orvienm.engine import diagnose_structure
from orvienm.fingerprint import generate_lock_file


def create_valid_data():
    return {
        "version": "1.0",
        "structure": {
            "name": "test_project",
            "directories": ["src", "docs"]
        }
    }


def test_doctor_healthy(tmp_path):
    data = create_valid_data()

    # Move to temporary directory
    os.chdir(tmp_path)

    # Create expected structure
    os.makedirs("test_project/src")
    os.makedirs("test_project/docs")

    # Create lock file
    lock_data = generate_lock_file(data)
    with open(".orv.lock", "w", encoding="utf-8") as f:
        import json
        json.dump(lock_data, f)

    diagnosis = diagnose_structure(data)

    assert diagnosis["diagnosis"] == "HEALTHY"
    assert diagnosis["missing_directories"] == []
    assert diagnosis["orphan_directories"] == []


def test_doctor_missing_directory(tmp_path):
    data = create_valid_data()

    os.chdir(tmp_path)

    # Create only one directory
    os.makedirs("test_project/src")

    diagnosis = diagnose_structure(data)

    assert diagnosis["diagnosis"] == "CRITICAL"
    assert "docs" in diagnosis["missing_directories"]


def test_doctor_root_missing(tmp_path):
    data = create_valid_data()

    os.chdir(tmp_path)

    diagnosis = diagnose_structure(data)

    assert diagnosis["diagnosis"] == "CRITICAL"
    assert diagnosis["root_exists"] is False