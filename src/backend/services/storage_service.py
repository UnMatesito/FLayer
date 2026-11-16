import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

UPLOAD_DIR = Path("uploads")
MAX_FILE_SIZE = 10 * 1024 * 1024


@dataclass(frozen=True)
class ContentTypeSpec:
    extension: str
    favicon_only: bool = False


ALLOWED_CONTENT_TYPES: dict[str, ContentTypeSpec] = {
    "image/jpeg": ContentTypeSpec(".jpg"),
    "image/png": ContentTypeSpec(".png"),
    "image/webp": ContentTypeSpec(".webp"),
    "image/svg+xml": ContentTypeSpec(".svg", favicon_only=True),
    "image/x-icon": ContentTypeSpec(".ico", favicon_only=True),
    "image/vnd.microsoft.icon": ContentTypeSpec(".ico", favicon_only=True),
    "image/gif": ContentTypeSpec(".gif", favicon_only=True),
    "image/avif": ContentTypeSpec(".avif", favicon_only=True),
}


def _allowed_content_types(*, favicon: bool) -> set[str]:
    return {
        content_type
        for content_type, spec in ALLOWED_CONTENT_TYPES.items()
        if favicon or not spec.favicon_only
    }


def validate_image(file: UploadFile) -> None:
    _validate_upload(file, _allowed_content_types(favicon=False))


def validate_favicon(file: UploadFile) -> None:
    _validate_upload(file, _allowed_content_types(favicon=True))


def _validate_upload(file: UploadFile, allowed: set[str]) -> None:
    if file.content_type not in allowed:
        raise ValueError(
            f"Invalid file type '{file.content_type}'. "
            f"Allowed: {', '.join(sorted(allowed))}"
        )
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)
    if size > MAX_FILE_SIZE:
        raise ValueError(f"File too large. Maximum size is {MAX_FILE_SIZE // (1024*1024)}MB")


async def save_file(file: UploadFile, product_id: uuid.UUID) -> str:
    validate_image(file)
    ext = _ext_from_content_type(file.content_type)
    filename = f"{product_id}{ext}"
    upload_path = UPLOAD_DIR / filename
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    upload_path.write_bytes(content)
    return str(upload_path)


async def save_logo(file: UploadFile, user_id: uuid.UUID) -> str:
    """Validate and persist a business logotype as uploads/logo_<user_id><ext>."""
    validate_image(file)
    ext = _ext_from_content_type(file.content_type)
    filename = f"logo_{user_id}{ext}"
    upload_path = UPLOAD_DIR / filename
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    upload_path.write_bytes(content)
    return str(upload_path)


async def save_favicon(file: UploadFile, user_id: uuid.UUID) -> str:
    """Validate and persist a browser favicon separate from the business logo."""
    validate_favicon(file)
    ext = _ext_from_content_type(file.content_type)
    filename = f"favicon_{user_id}{ext}"
    upload_path = UPLOAD_DIR / filename
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    content = await file.read()
    upload_path.write_bytes(content)
    return str(upload_path)


def delete_file(path: str) -> None:
    """Remove a previously stored upload file from disk (best-effort)."""
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        pass


def get_file_url(path: str, *, cache_bust: bool = False) -> str | None:
    """Build the public URL for a stored upload.

    Returns None when the file is gone from disk (wiped volume, manual cleanup,
    failed copy) so a stale DB path can never make `/api/auth/me` explode.
    """
    if not path:
        return None
    file_path = Path(path)
    if not file_path.is_file():
        return None
    url = f"/{path}"
    if cache_bust:
        url = f"{url}?v={int(file_path.stat().st_mtime)}"
    return url


def _ext_from_content_type(content_type: str | None) -> str:
    spec = ALLOWED_CONTENT_TYPES.get(content_type or "")
    return spec.extension if spec else ".bin"
