from orvienm.fingerprint import generate_sha256_fingerprint


def test_fingerprint_consistency():
    data = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["src", "docs"]
        }
    }

    fp1 = generate_sha256_fingerprint(data)
    fp2 = generate_sha256_fingerprint(data)

    assert fp1 == fp2


def test_fingerprint_changes_when_data_changes():
    data1 = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["src"]
        }
    }

    data2 = {
        "version": "1.0",
        "structure": {
            "name": "proj",
            "directories": ["src", "docs"]
        }
    }

    fp1 = generate_sha256_fingerprint(data1)
    fp2 = generate_sha256_fingerprint(data2)

    assert fp1 != fp2