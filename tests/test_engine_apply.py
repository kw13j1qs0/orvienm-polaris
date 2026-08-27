import os
from orvienm.engine import apply_structure, verify_structure


def create_data():
    return {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["src", "docs"]
        }
    }


def test_apply_creates_structure(tmp_path):
    os.chdir(tmp_path)
    data = create_data()

    result = apply_structure(data)

    assert result == "created"
    assert os.path.exists("proj/src")
    assert os.path.exists("proj/docs")


def test_apply_compliant_structure(tmp_path):
    os.chdir(tmp_path)
    data = create_data()

    apply_structure(data)
    result = apply_structure(data)

    assert result == "compliant"


def test_apply_grows_an_existing_structure(tmp_path):
    """E-16: a declared directory missing under an existing root is created.

    Replaces test_apply_invalid_structure, which pinned the old behaviour of
    reporting the gap instead of closing it.
    """
    os.chdir(tmp_path)
    data = create_data()

    os.makedirs("proj/src")  # missing docs

    result = apply_structure(data)

    assert result == "grown"
    assert os.path.exists("proj/docs")
    assert os.path.exists("proj/src"), "the directory that already existed survives"


def test_apply_dry_run(tmp_path):
    os.chdir(tmp_path)
    data = create_data()

    result = apply_structure(data, dry_run=True)

    assert result == "created"
    assert not os.path.exists("proj")


def test_verify_structure_valid(tmp_path):
    os.chdir(tmp_path)
    data = create_data()

    apply_structure(data)
    verify_structure(data)  # Should not crash