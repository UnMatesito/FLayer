"""Isolated exact-key unlink helper for the order retention worker."""

import os
import stat
import sys
from pathlib import Path

from backend.services.order_retention_service import KEY_PATTERN

MARKER = ".order-attachments-volume-id"


def verify_root(root: Path, expected_marker: str, *, writable: bool = False) -> None:
    handle = _open_verified_root(root, expected_marker)
    try:
        if writable and not os.access(root, os.W_OK):
            raise RuntimeError("volume_not_writable")
    finally:
        os.close(handle)


def _open_verified_root(root: Path, expected_marker: str) -> int:
    if not expected_marker or root.is_symlink() or not root.is_dir():
        raise RuntimeError("invalid_volume")
    handle = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        marker_handle = os.open(MARKER, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=handle)
        try:
            if not stat.S_ISREG(os.fstat(marker_handle).st_mode):
                raise RuntimeError("invalid_volume")
            if os.read(marker_handle, 512).decode().strip() != expected_marker:
                raise RuntimeError("invalid_volume")
        finally:
            os.close(marker_handle)
        return handle
    except Exception:
        os.close(handle)
        raise


def unlink_exact(root: Path, key: str, expected_marker: str) -> bool:
    """Return whether the exact regular file existed; reject symlinks and devices."""
    if not KEY_PATTERN.fullmatch(key):
        raise RuntimeError("invalid_key")
    handle = _open_verified_root(root, expected_marker)
    try:
        try:
            item = os.stat(key, dir_fd=handle, follow_symlinks=False)
        except FileNotFoundError:
            return False
        if not stat.S_ISREG(item.st_mode):
            raise RuntimeError("unsafe_entry")
        os.unlink(key, dir_fd=handle)
        return True
    finally:
        os.close(handle)


def main() -> int:
    if len(sys.argv) != 5:
        return 2
    _, root, key, marker, legacy = sys.argv
    try:
        found = unlink_exact(Path(root), key, marker)
        # The legacy root must be verified even if the current file existed:
        # both namespaces may contain the same key.
        unlink_exact(Path(legacy), key, marker)
        print("removed" if found else "absent")
        return 0
    except (OSError, RuntimeError, UnicodeError) as exc:
        code = str(exc) if isinstance(exc, RuntimeError) else "filesystem_error"
        print(code, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
