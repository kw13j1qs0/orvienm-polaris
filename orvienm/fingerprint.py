import json
import hashlib
import datetime
import os

from orvienm import __version__


def build_canonical_manifest(data: dict) -> dict:
    """
    Build internal canonical structure for deterministic hashing.
    """

    structure = data["structure"]

    directories = sorted(structure["directories"])

    canonical = {
        "version": data["version"],
        "style": data.get("style", "enterprise"),
        "structure": {
            "name": structure["name"],
            "directories": directories
        }
    }

    return canonical


def generate_sha256_fingerprint(data: dict) -> str:
    """
    Generate deterministic SHA256 hash of canonical manifest.
    """

    canonical = build_canonical_manifest(data)

    canonical_json = json.dumps(
        canonical,
        sort_keys=True,
        separators=(",", ":")
    )

    sha = hashlib.sha256(
        canonical_json.encode("utf-8")
    ).hexdigest()

    return sha


def generate_lock_file(data: dict, engine_version: str = __version__) -> dict:
    """
    Generate .orv.lock content structure.

    ``engine_version`` defaults to the canonical Engine version, so a lock
    file records the Engine that actually wrote it.
    """

    sha = generate_sha256_fingerprint(data)

    lock = {
        "orvienm_version": engine_version,
        "generated_at": datetime.datetime.utcnow().isoformat() + "Z",
        "fingerprint": sha,
        "structure_name": data["structure"]["name"],
        "schema_version": data["version"],
        "style": data.get("style", "enterprise")
    }

    return lock

def check_drift(data: dict, lock_path: str = ".orv.lock") -> bool:
    """
    Returns True if drift detected.
    Returns False if in sync.
    """

    if not os.path.exists(lock_path):
        return False  # No lock = no drift

    with open(lock_path, "r", encoding="utf-8") as f:
        lock_data = json.load(f)

    current_sha = generate_sha256_fingerprint(data)
    saved_sha = lock_data.get("fingerprint")

    return current_sha != saved_sha