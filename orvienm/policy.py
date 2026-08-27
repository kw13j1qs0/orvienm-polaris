import os

import yaml

from orvienm.engine import _collect_actual_directories


def run_policy(config_path) -> bool:
    """Check declared policy rules against the structure the config governs.

    Only one rule is implemented: ``policy.forbid``, a list of directory names
    that must not appear inside the declared structure.

    The scan walks the directory named by ``structure.name``, which is the same
    workspace model plan, apply, verify and doctor use. It previously listed the
    current working directory instead, so it reported on whatever happened to
    sit beside the configuration file rather than on the governed structure.

    Args:
        config_path: Path to the Orvienm configuration file.

    Returns:
        True when no violation was found (including when no rules are declared
        or the structure does not exist yet), False when a forbidden directory
        is present. Reporting only - the caller decides what the result means
        for an exit status.
    """
    if not os.path.exists(config_path):
        print("Configuration file not found.")
        return True

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    if not isinstance(config, dict):
        print("Configuration file is empty or malformed.")
        return True

    policy = config.get("policy") or {}
    forbidden = policy.get("forbid") or []

    if not forbidden:
        print("No policy rules defined.")
        return True

    print("Orvienm Policy Check")
    print("--------------------")

    structure = config.get("structure") or {}
    project_name = structure.get("name")

    if not project_name:
        print("No structure declared; nothing to check.")
        return True

    if not os.path.isdir(project_name):
        print(f"Structure root '{project_name}' not found; nothing to check.")
        return True

    forbidden_names = set(forbidden)

    violations = sorted(
        {
            directory
            for directory in _collect_actual_directories(project_name)
            if os.path.basename(directory) in forbidden_names
        }
    )

    if violations:
        print("Policy violation detected:")
        for v in violations:
            print(f" - forbidden directory: {v.replace(os.sep, '/')}")
        return False

    print("Policy status: OK")
    return True
