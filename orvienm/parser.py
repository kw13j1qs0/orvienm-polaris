import yaml
from pathlib import Path


def load_file(file_path: str) -> dict:
    """
    Load a .orv.yaml file and return raw dictionary structure.
    No validation. No transformation.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML format: {e}")

    if data is None:
        raise ValueError("YAML file is empty.")

    if not isinstance(data, dict):
        raise ValueError("Root YAML structure must be a dictionary.")

    return data