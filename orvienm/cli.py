import argparse
import json
import os
import sys

from orvienm import __version__
from orvienm.ui import success, warning, error
from orvienm.parser import load_file
from orvienm.validator import validate, ValidationError
from orvienm.engine import (
    _find_missing_directories,
    plan_structure,
    apply_structure,
    verify_structure,
    diagnose_structure,
    graph_structure,
    init_project,
)
from orvienm.fingerprint import (
    generate_sha256_fingerprint,
    generate_lock_file,
)
from orvienm.errors import (
    SUCCESS,
    VALIDATION_ERROR,
    STRUCTURE_INVALID,
    DRIFT_DETECTED,
    FILE_ERROR,
    INTERNAL_ERROR,
)
from orvienm.policy import run_policy
# ❌ REMOVIDO: from orvienm.semantic.inspect_stage import inspect_project, export_catalog
# ❌ REMOVIDO: from .semantic.graph_map import generate_graph, export_graph

# Default lock file path used across commands
LOCK_FILE = ".orv.lock"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def doctor():
    """Run a quick sanity check on the current directory (legacy helper)."""
    print("Orvienm Doctor")
    print("────────────────────")

    if not os.path.exists(".orvienm.yaml"):
        print("✖ Missing .orvienm.yaml")
        return

    print("✔ YAML file found")

    if not os.path.exists(".orv.lock"):
        print("⚠ Lock file missing")
    else:
        print("✔ Lock file present")

    print("✔ Basic structure check complete")


def auto_detect_yaml() -> str:
    """Return the first Orvienm config file found in the current directory.

    Candidates are tried in order of preference:
        1. .orvienm.yaml
        2. orvienm.yaml
        3. orvienm.yml

    Raises:
        FileNotFoundError: If none of the candidate files exist.
    """
    candidates = [
        ".orvienm.yaml",
        "orvienm.yaml",
        "orvienm.yml",
    ]

    for file in candidates:
        if os.path.exists(file):
            return file

    raise FileNotFoundError(
        "No Orvienm configuration file found (.orvienm.yaml, orvienm.yaml, orvienm.yml)"
    )


def check_drift(data: dict) -> bool:
    """Compare the current YAML fingerprint against the saved lock file.

    Args:
        data: Parsed YAML data dictionary.

    Returns:
        True if a drift is detected (fingerprints differ), False otherwise.
        Also returns False when no lock file exists yet.
    """
    if not os.path.exists(LOCK_FILE):
        return False

    with open(LOCK_FILE, "r", encoding="utf-8") as f:
        lock_data = json.load(f)

    current_fingerprint = generate_sha256_fingerprint(data)
    saved_fingerprint = lock_data.get("fingerprint")

    return current_fingerprint != saved_fingerprint


def show_status(data: dict, json_mode: bool = False) -> int:
    """Print the current status of the declared structure.

    Checks whether the root directory and all declared sub-directories exist,
    whether the lock file is present, and whether the fingerprint matches.

    Args:
        data:      Parsed YAML data dictionary.
        json_mode: When True, output is serialised as JSON instead of plain text.

    Returns:
        SUCCESS exit code if everything is clean, STRUCTURE_INVALID otherwise.
    """
    structure = data["structure"]
    project_name = structure["name"]
    expected_dirs = structure["directories"]

    # --- Root directory ---
    # A file standing where the root is declared is not the root.
    root_exists = os.path.isdir(project_name)

    # --- Sub-directory compliance ---
    # Shares the engine's check so status, verify and doctor cannot disagree
    # about the same workspace - including on what satisfies a declared
    # directory, which a regular file does not.
    if root_exists:
        structure_valid = not _find_missing_directories(project_name, expected_dirs)
    else:
        structure_valid = False

    # --- Lock file & fingerprint ---
    lock_exists = os.path.exists(LOCK_FILE)

    fingerprint_status = "UNKNOWN"
    fingerprint_ok = False

    if lock_exists:
        if check_drift(data):
            fingerprint_status = "DRIFT_DETECTED"
        else:
            fingerprint_status = "MATCH"
            fingerprint_ok = True

    overall_clean = (
        root_exists
        and structure_valid
        and lock_exists
        and fingerprint_ok
    )

    # --- Output ---
    if json_mode:
        output = {
            "root": root_exists,
            "structure": "COMPLIANT" if structure_valid else "INVALID",
            "lock": lock_exists,
            "fingerprint": fingerprint_status,
            "overall": "CLEAN" if overall_clean else "ATTENTION_REQUIRED",
        }
        print(json.dumps(output, indent=4))
    else:
        print("Orvienm Status")
        print("--------------------")
        print("Root:", "FOUND" if root_exists else "NOT FOUND")
        print("Structure:", "COMPLIANT" if structure_valid else "INVALID")
        print("Lock file:", "FOUND" if lock_exists else "NOT FOUND")
        print("Fingerprint:", fingerprint_status)
        print("Overall:", "CLEAN" if overall_clean else "ATTENTION REQUIRED")

    return SUCCESS if overall_clean else STRUCTURE_INVALID


# ❌ REMOVIDO: handle_semantic_ask
# ❌ REMOVIDO: handle_semantic_scan


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    """Parse CLI arguments and dispatch to the appropriate command handler."""

    parser = argparse.ArgumentParser(
        prog="orvienm",
        description="Orvienm - Deterministic Infrastructure Engine",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"Orvienm v{__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # -------------------------
    # new
    # -------------------------
    new_parser = subparsers.add_parser(
        "new",
        help="Create a new Orvienm project",
    )
    new_parser.add_argument(
        "name",
        help="Project name",
    )

    # -------------------------
    # init
    # -------------------------
    init_parser = subparsers.add_parser(
        "init",
        help="Declare an Orvienm project in the current directory",
    )
    init_parser.add_argument(
        "name",
        help="Name of the managed root to declare beneath the current directory",
    )

    # -------------------------
    # validate
    # -------------------------
    validate_parser = subparsers.add_parser(
        "validate",
        help="Validate structure definition",
    )
    validate_parser.add_argument("file")
    validate_parser.add_argument("--json", action="store_true")

    # -------------------------
    # plan
    # -------------------------
    plan_parser = subparsers.add_parser(
        "plan",
        help="Show execution plan",
    )
    plan_parser.add_argument("file", nargs="?")

    # -------------------------
    # apply
    # -------------------------
    apply_parser = subparsers.add_parser(
        "apply",
        help="Apply declared structure",
    )
    apply_parser.add_argument("file", nargs="?")
    apply_parser.add_argument("--dry-run", action="store_true")
    apply_parser.add_argument("--json", action="store_true")

    # -------------------------
    # fingerprint
    # -------------------------
    fingerprint_parser = subparsers.add_parser(
        "fingerprint",
        help="Generate SHA256 fingerprint",
    )
    fingerprint_parser.add_argument("file")
    fingerprint_parser.add_argument("--json", action="store_true")

    # -------------------------
    # status
    # -------------------------
    status_parser = subparsers.add_parser(
        "status",
        help="Show structure status",
    )
    status_parser.add_argument("file")
    status_parser.add_argument("--json", action="store_true")

    # -------------------------
    # doctor
    # -------------------------
    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Run structural diagnostics",
    )
    doctor_parser.add_argument("file")
    doctor_parser.add_argument("--json", action="store_true")
    doctor_parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when the diagnosis is not HEALTHY",
    )

    # -------------------------
    # verify
    # -------------------------
    verify_parser = subparsers.add_parser(
        "verify",
        help="Verify structure integrity",
    )
    verify_parser.add_argument("file")

    # -------------------------
    # graph
    # -------------------------
    graph_parser = subparsers.add_parser(
        "graph",
        help="Show structure graph",
    )
    graph_parser.add_argument("file", nargs="?")
    graph_parser.add_argument(
        "--edges",
        action="store_true",
        help="Show relationships between nodes",
    )

    # ❌ REMOVIDO: map command
    # ❌ REMOVIDO: inspect command

    # -------------------------
    # policy
    # -------------------------
    parser_policy = subparsers.add_parser(
        "policy",
        help="Run policy checks against the declared structure",
    )
    parser_policy.add_argument("file", nargs="?", default=".orvienm.yaml")
    parser_policy.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when a policy violation is found",
    )

    # ❌ REMOVIDO: semantic command e subparsers

    args = parser.parse_args()

    # -------------------------
    # NEW COMMAND
    # -------------------------
    if args.command == "new":
        project_name = args.name

        if os.path.exists(project_name):
            print(error(f"Directory '{project_name}' already exists"))
            sys.exit(FILE_ERROR)

        os.mkdir(project_name)

        yaml_content = f"""version: 1

structure:
  name: {project_name}
  directories:
    - core
    - governance
    - products
"""

        yaml_path = os.path.join(project_name, ".orvienm.yaml")

        with open(yaml_path, "w", encoding="utf-8") as f:
            f.write(yaml_content)

        os.mkdir(os.path.join(project_name, "core"))
        os.mkdir(os.path.join(project_name, "governance"))
        os.mkdir(os.path.join(project_name, "products"))

        print(success(f"Project '{project_name}' created"))
        sys.exit(SUCCESS)

    # -------------------------
    # INIT COMMAND
    # -------------------------
    elif args.command == "init":
        init_project(args.name)
        sys.exit(SUCCESS)

    # ❌ REMOVIDO: MAP COMMAND
    # ❌ REMOVIDO: INSPECT COMMAND
    # ❌ REMOVIDO: SEMANTIC COMMAND

    # -------------------------
    # Load & validate file
    # (shared by all remaining commands)
    # -------------------------
    try:
        file_path = args.file if args.file else auto_detect_yaml()
        data = load_file(file_path)
    except FileNotFoundError as e:
        print(e)
        sys.exit(FILE_ERROR)
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(FILE_ERROR)

    try:
        validate(data)
    except ValidationError as e:
        print("Validation failed:")
        print(e)
        sys.exit(VALIDATION_ERROR)

    # -------------------------
    # VALIDATE COMMAND
    # -------------------------
    if args.command == "validate":
        if args.json:
            print(json.dumps({"validation": "SUCCESS"}, indent=4))
        else:
            print(success("Validation successful"))
        sys.exit(SUCCESS)

    # -------------------------
    # PLAN COMMAND
    # -------------------------
    elif args.command == "plan":
        plan_structure(data)
        sys.exit(SUCCESS)

    # -------------------------
    # APPLY COMMAND
    # -------------------------
    elif args.command == "apply":
        # Block apply when drift is detected (unless this is a dry-run)
        if not args.dry_run and check_drift(data):
            if args.json:
                print(json.dumps({"error": "DRIFT_DETECTED"}, indent=4))
            else:
                print(warning("Drift detected"))
                print("Current YAML fingerprint differs from .orv.lock.")
                print("Update YAML or remove .orv.lock to proceed.")
            sys.exit(DRIFT_DETECTED)

        result = apply_structure(data, dry_run=args.dry_run)

        if result in ("invalid", "error"):
            sys.exit(STRUCTURE_INVALID)

        # Record the specification this workspace now stands on. Reached
        # only after the drift gate above has passed, so an unacknowledged
        # specification change can never overwrite the drift evidence.
        if not args.dry_run and result in ("created", "grown", "compliant"):
            lock_data = generate_lock_file(data)
            with open(LOCK_FILE, "w", encoding="utf-8") as f:
                json.dump(lock_data, f, indent=4)

            if not args.json:
                print(".orv.lock generated successfully.")

        sys.exit(SUCCESS)

    # -------------------------
    # FINGERPRINT COMMAND
    # -------------------------
    elif args.command == "fingerprint":
        sha = generate_sha256_fingerprint(data)
        if args.json:
            print(json.dumps({"sha256": sha}, indent=4))
        else:
            print("SHA256:", sha)
        sys.exit(SUCCESS)

    # -------------------------
    # STATUS COMMAND
    # -------------------------
    elif args.command == "status":
        exit_code = show_status(data, json_mode=args.json)
        sys.exit(exit_code)

    # -------------------------
    # DOCTOR COMMAND
    # -------------------------
    elif args.command == "doctor":
        diagnosis = diagnose_structure(data)

        if args.json:
            print(json.dumps(diagnosis, indent=4))
        else:
            print("Orvienm Doctor")
            print("--------------------")
            print("Diagnosis:", diagnosis["diagnosis"])
            print("Root exists:", diagnosis["root_exists"])
            print("Missing directories:", len(diagnosis["missing_directories"]))
            print("Orphan directories:", len(diagnosis["orphan_directories"]))
            print("Fingerprint:", diagnosis["fingerprint_status"])

        # STRICT_BEHAVIOR_MATRIX.md is the contract: detection is identical in
        # both modes, and only the consequence differs. Plain doctor reports
        # what it found and exits 0; --strict turns the same finding into a
        # blocking failure, which is the invocation CI_INTEGRATION_GUIDE.md
        # tells pipelines to gate on. Without this split the flag changed
        # nothing, because every non-healthy diagnosis already exited 2.
        if args.strict and diagnosis["diagnosis"] != "HEALTHY":
            sys.exit(STRUCTURE_INVALID)

        sys.exit(SUCCESS)

    # -------------------------
    # VERIFY COMMAND
    # -------------------------
    elif args.command == "verify":
        verified = verify_structure(data)
        sys.exit(SUCCESS if verified else STRUCTURE_INVALID)

    # -------------------------
    # GRAPH COMMAND
    # -------------------------
    elif args.command == "graph":
        graph_structure(data, show_edges=args.edges)
        sys.exit(SUCCESS)

    # -------------------------
    # POLICY COMMAND
    # -------------------------
    elif args.command == "policy":
        # Reporting is the default so that adding a policy block to an existing
        # specification cannot fail a pipeline that was green the day before.
        # --strict is the opt-in that turns the same finding into a gate, which
        # is the shape doctor --strict already uses.
        clean = run_policy(args.file)
        if args.strict and not clean:
            sys.exit(STRUCTURE_INVALID)
        sys.exit(SUCCESS)

    # -------------------------
    # Fallback for unknown commands
    # -------------------------
    else:
        print(error(f"Unknown command: {args.command}"))
        print("Use --help to see available commands")
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(error(f"Internal error: {e}"))
        sys.exit(INTERNAL_ERROR)