"""ZIP creation and upload helpers for remote job submission."""

from __future__ import annotations

import fnmatch
import io
import zipfile
from pathlib import Path

from nerdit.config.defaults import (
    DEFAULT_MAX_UPLOAD_BYTES,
    UPLOAD_WARNING_BYTES,
    ZIP_EXCLUDE_PATTERNS,
)


def should_exclude(rel_path: str) -> bool:
    """Check if a relative path matches any exclusion pattern."""
    parts = Path(rel_path).parts
    for pattern in ZIP_EXCLUDE_PATTERNS:
        # Directory pattern (ends with /)
        if pattern.endswith("/"):
            dir_name = pattern.rstrip("/")
            if dir_name in parts:
                return True
        # Glob pattern
        elif any(fnmatch.fnmatch(part, pattern) for part in parts):
            return True
    return False


def create_script_zip(script_path: str) -> tuple[bytes, str]:
    """Create a ZIP archive of the script's parent directory.

    Returns (zip_bytes, script_name) where script_name is the relative
    path of the script inside the archive.
    """
    script = Path(script_path).resolve()
    base_dir = script.parent

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in sorted(base_dir.rglob("*")):
            if not file.is_file():
                continue
            rel = str(file.relative_to(base_dir))
            if should_exclude(rel):
                continue
            zf.write(file, rel)

    return buf.getvalue(), script.name


def check_upload_size(
    zip_bytes: bytes,
    max_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
) -> None:
    """Raise ValueError if zip_bytes exceed the maximum upload size."""
    if len(zip_bytes) > max_bytes:
        size_mb = len(zip_bytes) / (1024 * 1024)
        limit_mb = max_bytes / (1024 * 1024)
        raise ValueError(f"Archive is {size_mb:.0f} MB, limit is {limit_mb:.0f} MB.")


def warn_large_upload(zip_bytes: bytes) -> str | None:
    """Return a warning message if zip_bytes exceed the warning threshold."""
    if len(zip_bytes) > UPLOAD_WARNING_BYTES:
        size_mb = len(zip_bytes) / (1024 * 1024)
        return f"Archive is {size_mb:.0f} MB — upload may take a while."
    return None
