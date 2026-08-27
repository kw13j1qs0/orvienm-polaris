"""Orvienm - deterministic structural engine.

`__version__` is the canonical release identity for the Engine. The CLI
banner, the `orvienm_version` recorded in `.orv.lock` and the version in
`pyproject.toml` all resolve to this string, so a lock file always names the
Engine that wrote it. `tests/test_version_identity.py` holds them together.
"""

__version__ = "0.3.0"
