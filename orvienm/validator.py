import os


class ValidationError(Exception):
    """Custom exception for validation errors."""
    pass


def validate(data: dict) -> None:
    """
    Validate Orvienm v1 structure.

    Raises:
        ValidationError: If structure is invalid.
    """

    errors = []

    # -------------------------
    # ROOT TYPE CHECK
    # -------------------------
    if not isinstance(data, dict):
        raise ValidationError("Root structure must be a dictionary.")

    # -------------------------
    # STYLE (optional)
    # -------------------------
    allowed_styles = {"enterprise", "technical", "hybrid"}

    style = data.get("style", "enterprise")

    if "style" in data:
        if not isinstance(style, str):
            errors.append("'style' must be a string.")
        elif style not in allowed_styles:
            errors.append(
                f"Invalid style '{style}'. "
                "Allowed values: enterprise, technical, hybrid."
            )

    # -------------------------
    # REQUIRED ROOT FIELDS
    # -------------------------
    if "version" not in data:
        errors.append("Missing required field 'version'.")

    if "structure" not in data:
        errors.append("Missing required field 'structure'.")

    # Unknown root keys
    allowed_root_fields = [
        "version",
        "structure",
        "style",
        "policy",
    ]

    for key in data.keys():
        if key not in allowed_root_fields:
            errors.append(f"Unknown field at root level: '{key}'.")

    # -------------------------
    # STRUCTURE BLOCK
    # -------------------------
    if "structure" in data:
        structure = data["structure"]

        if not isinstance(structure, dict):
            errors.append("'structure' must be a dictionary.")
        else:

            # Name
            if "name" not in structure:
                errors.append("Missing required field 'structure.name'.")

            # Directories
            if "directories" not in structure:
                errors.append("Missing required field 'structure.directories'.")
            else:
                directories = structure["directories"]

                if not isinstance(directories, list):
                    errors.append("'structure.directories' must be a list.")
                elif len(directories) == 0:
                    errors.append("'structure.directories' cannot be empty.")
                else:
                    normalized_dirs = []
                    invalid_chars = r'<>:"\\|?*'  # "/" now allowed

                    for i, item in enumerate(directories):

                        # Type check
                        if not isinstance(item, str):
                            errors.append(
                                f"'structure.directories[{i}]' must be a string."
                            )
                            continue

                        if item.strip() == "":
                            errors.append(
                                "'structure.directories' cannot contain empty strings."
                            )
                            continue

                        # Normalize path
                        normalized = os.path.normpath(item)

                        # Block absolute paths
                        if os.path.isabs(normalized):
                            errors.append(
                                f"Directory '{item}' cannot be an absolute path."
                            )
                            continue

                        # Block path traversal
                        if ".." in normalized.split(os.sep):
                            errors.append(
                                f"Directory '{item}' cannot contain path traversal ('..')."
                            )
                            continue

                        # Block invalid characters (excluding "/")
                        for char in invalid_chars:
                            if char in item:
                                errors.append(
                                    f"Directory name '{item}' "
                                    f"contains invalid character '{char}'."
                                )
                                break

                        normalized_dirs.append(normalized)

                    # Duplicate detection (after normalization)
                    if len(set(normalized_dirs)) != len(normalized_dirs):
                        errors.append(
                            "Duplicate directory paths are not allowed."
                        )

    # -------------------------
    # FINAL ERROR CHECK
    # -------------------------
    if errors:
        raise ValidationError("\n".join(errors))