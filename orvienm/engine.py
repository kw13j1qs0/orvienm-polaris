import os
import json
import yaml
from typing import Dict, List

from orvienm.fingerprint import generate_sha256_fingerprint
from orvienm.ui import glyph

LOCK_FILE = ".orv.lock"

IGNORED_DIRS = {
    ".git",
    ".vscode",
    "__pycache__",
    ".pytest_cache",
}


# ==========================================================
# INIT
# ==========================================================

def init_project(name: str) -> bool:
    """Write a specification in the current directory for a managed root.

    ``structure.name`` names a directory beneath the directory a command runs
    in - the same rule plan, apply, verify, doctor, status and policy already
    follow. Init writes the specification that declares ``name`` as that root
    and stops there; materialising it is Apply's job and Apply's alone.

    That division is what makes the first run coherent. Init previously named
    the structure after the current directory and then created the declared
    directories *in* the current directory, so the specification pointed at a
    child root that did not exist while its contents sat one level above it.
    Applying that specification produced a second, nested root beside the
    directories init had already made.

    Args:
        name: Name of the managed root to declare, relative to the current
              directory.

    Returns:
        True when a specification was written, False when one was already
        present and nothing was changed.
    """
    config_file = ".orvienm.yaml"

    if os.path.exists(config_file):
        print("Orvienm already initialized.")
        return False

    config = {
        "version": 1,
        "structure": {
            "name": name,
            "directories": [
                "core",
                "governance",
                "products",
            ],
        }
    }

    with open(config_file, "w", encoding="utf-8") as f:
        yaml.dump(config, f, sort_keys=False)

    print(f"Orvienm project '{name}' initialized.")
    print(f"Declared root: {name}/")
    print("Run 'orvienm plan' to preview it, then 'orvienm apply' to create it.")
    return True


# ==========================================================
# PLAN
# ==========================================================

def plan_structure(data: dict) -> None:
    """Print the difference between the declared structure and what exists.

    Compares the full set of directories the declaration implies — declared
    paths plus the ancestors Apply creates for them — against the directories
    actually present under the project root.

    Each directory is reported as one of:
        create      declared, missing on disk. Apply will create it.
        keep        declared and already present. Apply leaves it alone.
        undeclared  present on disk, not declared. Apply does NOT remove it.

    Nothing is printed as a removal, because Apply performs no deletions.

    Args:
        data: Parsed YAML data dictionary.
    """
    structure = data["structure"]
    project_name = structure["name"]

    expected_dirs = set(expand_expected_directories(structure["directories"]))

    root_exists = os.path.isdir(project_name)

    if root_exists:
        actual_dirs = set(_collect_actual_directories(project_name))
    else:
        actual_dirs = set()

    creates = expected_dirs - actual_dirs
    keeps = expected_dirs & actual_dirs
    undeclared = actual_dirs - expected_dirs

    print("Orvienm Plan")
    print(glyph("─", "-") * 20)
    print()

    if not root_exists:
        print(f"+ create {project_name}/")

    for d in sorted(creates):
        prefix = "  " if not root_exists else ""
        print(f"{prefix}+ create {_as_posix(d)}/")

    for d in sorted(keeps):
        print(f"= keep {_as_posix(d)}/")

    for d in sorted(undeclared):
        print(f"? undeclared {_as_posix(d)}/")

    create_count = len(creates) + (0 if root_exists else 1)

    print()
    print("Plan Summary")
    print(glyph("─", "-") * 20)
    print(f"Create:     {create_count}")
    print(f"Keep:       {len(keeps)}")
    print(f"Undeclared: {len(undeclared)}")


# ==========================================================
# APPLY
# ==========================================================

def apply_structure(data: dict, dry_run: bool = False) -> str:
    """Create the directories the declaration requires, without removing anything.

    Apply is additive and conservative. It reasons over the full set of
    directories the declaration implies - declared paths plus the ancestors
    they need - so a nested path and its parents are created as one set
    regardless of the order they were declared in.

    Whatever already exists is left untouched, and nothing outside the
    declaration is ever removed or overwritten. Undeclared files and
    directories under the root survive an apply unchanged; reporting them is
    Plan's and Doctor's job, not Apply's.

    Args:
        data:    Parsed YAML data dictionary.
        dry_run: When True, only print what would happen without touching disk.

    Returns:
        "created"   - the root was missing and the structure was created.
        "grown"     - the root existed and missing declared directories were
                      added inside it.
        "compliant" - every declared directory was already present.
        "error"     - an unexpected error occurred while creating directories.
    """
    structure = data["structure"]
    project_name = structure["name"]

    # The expanded set is what Plan, Verify and Doctor already reason over.
    # Apply must use it too, or the four commands disagree about the same
    # specification.
    expected_dirs = expand_expected_directories(structure["directories"])

    root_exists = os.path.isdir(project_name)
    missing = _find_missing_directories(project_name, expected_dirs) if root_exists else list(expected_dirs)

    print("Applying structure...")

    # -----------------------------
    # DRY RUN
    # -----------------------------
    if dry_run:
        print("Dry-run mode enabled. No changes will be made.")

        if not root_exists:
            print(f"Would create: {project_name}/")

        for directory in missing:
            print(f"  - {project_name}/{_as_posix(directory)}")

        if root_exists and not missing:
            print("Nothing to create. Structure already compliant.")

        return "created"

    # -----------------------------
    # CREATE WHAT IS MISSING
    # -----------------------------
    # exist_ok=True throughout: a declared parent and a declared child both
    # resolve to directories that may already have been created as an
    # ancestor of something else, and that is not an error.
    collisions = _find_file_collisions(project_name, expected_dirs)
    if collisions:
        print("Error while creating structure:")
        print("A file already occupies a path the specification declares as a")
        print("directory. Nothing was created, moved or removed:")
        for path in collisions:
            print(f"  - {_as_posix(path)}")
        return "error"

    try:
        os.makedirs(project_name, exist_ok=True)

        for directory in missing:
            os.makedirs(os.path.join(project_name, directory), exist_ok=True)

    except Exception as e:
        print("Error while creating structure:")
        print(e)
        return "error"

    if not root_exists:
        print("Structure created successfully.")
        return "created"

    if missing:
        print("Structure already exists. Added missing directories:")
        for directory in missing:
            print(f"  + {_as_posix(directory)}/")
        return "grown"

    print("Structure already compliant.")
    return "compliant"


# ==========================================================
# VERIFY
# ==========================================================

def verify_structure(data: dict) -> bool:
    """Check whether the declared structure exists on disk and report the result.

    Verification covers the full set of directories the declaration implies,
    so a nested path is checked together with the ancestors Apply creates for
    it. Undeclared directories are not considered here - that is Doctor's job.

    Args:
        data: Parsed YAML data dictionary.

    Returns:
        True when every expected directory exists, False otherwise. Callers
        are expected to translate False into a non-zero exit status; the
        printed Status line and this return value always agree.
    """
    structure = data["structure"]
    project_name = structure["name"]
    expected_dirs = expand_expected_directories(structure["directories"])

    print("Verifying structure...")
    print("------------------------")

    if not os.path.isdir(project_name):
        if os.path.exists(project_name):
            print(f"Root '{project_name}' exists but is not a directory.")
        else:
            print(f"Root directory '{project_name}' not found.")
        print("Status: INVALID")
        return False

    missing = _find_missing_directories(project_name, expected_dirs)

    if missing:
        print("Missing directories:")
        for m in missing:
            print(f"  - {_as_posix(m)}")
        print("Status: INVALID")
        return False

    print("All declared directories exist.")
    print("Status: VALID")
    return True

# ==========================================================
# DOCTOR
# ==========================================================

def diagnose_structure(data: dict) -> Dict:
    """Run a full diagnostic on the project structure.

    Checks for missing directories, orphan directories (present on disk but
    not declared in the YAML), lock file existence, and fingerprint drift.

    Args:
        data: Parsed YAML data dictionary.

    Returns:
        A dictionary with the following keys:
            root_exists         (bool)
            missing_directories (list[str])
            orphan_directories  (list[str])
            lock_exists         (bool)
            fingerprint_status  (str): MATCH | DRIFT_DETECTED | LOCK_MISSING | UNKNOWN
            diagnosis           (str): HEALTHY | CRITICAL
    """
    structure = data["structure"]
    project_name = structure["name"]
    expected_dirs = structure["directories"]

    diagnosis = {
        "root_exists": False,
        "missing_directories": [],
        "orphan_directories": [],
        "lock_exists": False,
        "fingerprint_status": "UNKNOWN",
        "diagnosis": "HEALTHY",
    }

    # -----------------------------
    # ROOT CHECK
    # -----------------------------
    if not os.path.isdir(project_name):
        diagnosis["diagnosis"] = "CRITICAL"
        return diagnosis

    diagnosis["root_exists"] = True

    # -----------------------------
    # MISSING DIRECTORIES
    # -----------------------------
    # Reported against the declared paths, so the user sees what they asked
    # for rather than the ancestors those paths imply.
    missing = _find_missing_directories(project_name, expected_dirs)
    diagnosis["missing_directories"] = missing

    # -----------------------------
    # ORPHAN DIRECTORIES
    # -----------------------------
    # Compared against the expanded set. A directory Apply created because a
    # nested path required it belongs to the declared structure, not to the
    # user's own unmanaged files.
    actual_dirs = _collect_actual_directories(project_name)
    normalized_expected = set(expand_expected_directories(expected_dirs))

    orphans = [d for d in actual_dirs if d not in normalized_expected]
    diagnosis["orphan_directories"] = orphans

    # -----------------------------
    # LOCK + FINGERPRINT
    # -----------------------------
    if os.path.exists(LOCK_FILE):
        diagnosis["lock_exists"] = True

        with open(LOCK_FILE, "r", encoding="utf-8") as f:
            lock_data = json.load(f)

        current_fp = generate_sha256_fingerprint(data)
        saved_fp = lock_data.get("fingerprint")

        diagnosis["fingerprint_status"] = (
            "DRIFT_DETECTED" if current_fp != saved_fp else "MATCH"
        )
    else:
        diagnosis["fingerprint_status"] = "LOCK_MISSING"

    # -----------------------------
    # FINAL SEVERITY
    # -----------------------------
    if missing or orphans or diagnosis["fingerprint_status"] == "DRIFT_DETECTED":
        diagnosis["diagnosis"] = "CRITICAL"

    return diagnosis


# ==========================================================
# GRAPH
# ==========================================================

def graph_structure(data: dict, show_edges: bool = False) -> None:
    """Print a tree representation of the declared structure.

    Renders the full set of directories the declaration implies, so a nested
    path appears as the hierarchy Apply actually creates rather than as a flat
    string.

    Args:
        data:       Parsed YAML data dictionary.
        show_edges: Request relationships between nodes. The current
                    specification format declares none - the validator rejects
                    any relationship key - so this reports the capability as
                    unavailable rather than printing nothing.
    """
    structure = data["structure"]
    project_name = structure["name"]

    expanded = expand_expected_directories(structure["directories"])

    print(project_name)

    for d in expanded:
        depth = d.count(os.sep)
        leaf = _as_posix(d).rsplit("/", 1)[-1]
        print(" " + ("  " * depth) + glyph("├", "-") + " " + leaf)

    if show_edges:
        print()
        print("Edges")
        print("  none - the current specification format declares no relationships.")

# ==========================================================
# INTERNAL HELPERS
# ==========================================================

def _as_posix(path: str) -> str:
    """Render a normalised path with forward slashes for display.

    Paths are normalised with the host separator internally; output stays
    consistent with how directories are written in the specification.
    """
    return path.replace(os.sep, "/")


def expand_expected_directories(directories: List[str]) -> List[str]:
    """Expand declared directory paths into every directory they imply.

    A declaration of ``services/api`` requires both ``services`` and
    ``services/api`` to exist on disk, because Apply creates the intermediate
    directories. Plan, Doctor and Verify must reason over that full set or they
    disagree with what Apply actually produced.

    Ancestors shared by siblings collapse naturally, the result is independent
    of declaration order, and every entry is normalised for the host platform.

    Args:
        directories: Declared relative directory paths.

    Returns:
        Sorted list of normalised paths, each declared path plus its ancestors.
    """
    expanded = set()

    for directory in directories:
        normalized = os.path.normpath(directory)

        if normalized in (".", ""):
            continue

        parts = [part for part in normalized.split(os.sep) if part not in ("", ".")]

        for depth in range(1, len(parts) + 1):
            expanded.add(os.path.join(*parts[:depth]))

    return sorted(expanded)


def _find_missing_directories(project_name: str, directories: List[str]) -> List[str]:
    """Return a list of declared directories that do not exist on disk.

    A declared directory is satisfied only by a directory. A regular file
    sitting at that path is not the declared structure, so it counts as
    missing - `os.path.exists` used to accept it and every command that
    builds on this reported a workspace as compliant when it was not.

    Args:
        project_name: Root directory of the project.
        directories:  List of relative directory paths declared in the YAML.

    Returns:
        List of missing directory paths (relative, as declared).
    """
    return [
        directory
        for directory in directories
        if not os.path.isdir(os.path.join(project_name, os.path.normpath(directory)))
    ]


def _find_file_collisions(project_name: str, directories: List[str]) -> List[str]:
    """Return declared paths occupied by something that is not a directory.

    Apply creates directories and never removes anything, so a regular file
    standing where a directory is declared is a conflict it cannot resolve.
    Finding them all up front means Apply reports the conflict and stops
    rather than creating part of the tree and then failing on the collision.
    The file itself is never opened, moved or deleted.

    Args:
        project_name: Root directory of the project.
        directories:  Expanded relative directory paths.

    Returns:
        Sorted list of colliding paths, relative to the working directory.
    """
    collisions = []

    if os.path.exists(project_name) and not os.path.isdir(project_name):
        collisions.append(project_name)
        return collisions

    for directory in directories:
        full_path = os.path.join(project_name, os.path.normpath(directory))
        if os.path.exists(full_path) and not os.path.isdir(full_path):
            collisions.append(full_path)

    return sorted(collisions)


def _collect_actual_directories(project_name: str) -> List[str]:
    """Recursively collect all sub-directories under the project root.

    Ignores entries listed in IGNORED_DIRS at any depth.

    Args:
        project_name: Root directory of the project.

    Returns:
        List of normalised relative paths for every sub-directory found.
    """
    actual_dirs = []

    for root, dirs, _ in os.walk(project_name):
        # Prune ignored directories in-place so os.walk won't descend into them
        dirs[:] = [d for d in dirs if d not in IGNORED_DIRS]

        for d in dirs:
            rel_path = os.path.relpath(os.path.join(root, d), project_name)
            actual_dirs.append(os.path.normpath(rel_path))

    return actual_dirs