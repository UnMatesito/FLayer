"""Private, bounded storage for customer supplied order references."""

import re
import zipfile
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

MAX_FILES = 10
MAX_IMAGE_BYTES = 10 * 1024 * 1024
# Cap decoded dimensions independently of compressed size (RGBA: about 80 MB).
MAX_IMAGE_PIXELS = 20_000_000
MAX_TOTAL_BYTES = 200 * 1024 * 1024
CHUNK_BYTES = 1024 * 1024
PRIVATE_ROOT = Path("uploads/order_attachments")
LEGACY_PRIVATE_ROOT = Path("private_uploads/order_attachments")
MODEL_TYPES = {
    ".stl": {"application/octet-stream", "application/sla", "model/stl"},
    ".3mf": {"application/octet-stream", "model/3mf", "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"},
    ".obj": {"application/octet-stream", "model/obj", "text/plain"},
}
IMAGE_TYPES = {
    ".jpg": ({"image/jpeg"}, "JPEG"),
    ".jpeg": ({"image/jpeg"}, "JPEG"),
    ".png": ({"image/png"}, "PNG"),
    ".webp": ({"image/webp"}, "WEBP"),
}


class OrderAttachmentService:
    def _validate_model(self, path: Path, suffix: str, name: str) -> None:
        valid = False
        if suffix == ".3mf":
            if zipfile.is_zipfile(path):
                with zipfile.ZipFile(path) as archive:
                    names = set(archive.namelist())
                    valid = "[Content_Types].xml" in names and any(
                        member.startswith("3D/") and member.endswith(".model") for member in names
                    )
        elif suffix == ".obj":
            with path.open("rb") as source:
                header = source.read(8192)
            valid = b"\x00" not in header and any(
                line.lstrip().startswith((b"v ", b"f ", b"o ", b"g "))
                for line in header.splitlines()
            )
        else:
            with path.open("rb") as source:
                header = source.read(84)
            if header.startswith(b"solid"):
                with path.open("rb") as source:
                    sample = source.read(8192)
                valid = b"facet" in sample or b"endsolid" in sample
            elif len(header) == 84:
                facets = int.from_bytes(header[80:84], "little")
                valid = path.stat().st_size == 84 + facets * 50
        if not valid:
            raise HTTPException(status_code=422, detail=f"Modelo inválido: {name}")

    def safe_path(self, key: str) -> Path | None:
        if not re.fullmatch(r"[0-9a-f]{32}\.(stl|3mf|obj|jpg|jpeg|png|webp)", key):
            return None
        root = PRIVATE_ROOT.resolve()
        path = (root / key).resolve()
        if path.parent != root:
            return None
        if path.exists():
            return path

        legacy_root = LEGACY_PRIVATE_ROOT.resolve()
        legacy_path = (legacy_root / key).resolve()
        if legacy_path.parent == legacy_root and legacy_path.exists():
            root.mkdir(parents=True, exist_ok=True)
            legacy_path.replace(path)
            return path
        return path

    def delete(self, entries: list[dict]) -> None:
        for entry in entries:
            path = self.safe_path(entry.get("storage_key", ""))
            if path is not None:
                path.unlink(missing_ok=True)

    async def store(
        self, model_files: list[UploadFile], reference_images: list[UploadFile]
    ) -> list[dict]:
        files = [(file, "model") for file in model_files] + [
            (file, "reference_image") for file in reference_images
        ]
        if len(files) > MAX_FILES:
            raise HTTPException(status_code=422, detail="Máximo 10 archivos por pedido")
        if not files:
            return []
        PRIVATE_ROOT.mkdir(parents=True, exist_ok=True)
        entries: list[dict] = []
        total = 0
        try:
            for file, kind in files:
                name = Path(file.filename or "").name
                suffix = Path(name).suffix.lower()
                allowed = MODEL_TYPES if kind == "model" else IMAGE_TYPES
                if suffix not in allowed:
                    raise HTTPException(status_code=422, detail=f"Formato no admitido: {name}")
                content_types = allowed[suffix] if kind == "model" else allowed[suffix][0]
                if file.content_type not in content_types:
                    raise HTTPException(status_code=422, detail=f"Tipo de archivo no admitido: {name}")
                key = f"{uuid4().hex}{suffix}"
                path = PRIVATE_ROOT / key
                count = 0
                with path.open("xb") as target:
                    entries.append({"kind": kind, "filename": name, "size_bytes": 0, "storage_key": key})
                    while chunk := await file.read(CHUNK_BYTES):
                        count += len(chunk)
                        total += len(chunk)
                        if total > MAX_TOTAL_BYTES or (kind == "reference_image" and count > MAX_IMAGE_BYTES):
                            raise HTTPException(status_code=413, detail=f"Archivo demasiado grande: {name}")
                        target.write(chunk)
                if count == 0:
                    raise HTTPException(status_code=422, detail=f"Archivo vacío: {name}")
                if kind == "reference_image":
                    try:
                        with Image.open(path) as image:
                            if image.width * image.height > MAX_IMAGE_PIXELS:
                                raise HTTPException(
                                    status_code=422,
                                    detail=f"Imagen demasiado grande en píxeles: {name}",
                                )
                            image.verify()
                        with Image.open(path) as image:
                            image.load()
                            if image.format != allowed[suffix][1]:
                                raise ValueError("format mismatch")
                    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
                        raise HTTPException(status_code=422, detail=f"Imagen inválida: {name}") from exc
                else:
                    self._validate_model(path, suffix, name)
                entries[-1]["size_bytes"] = count
            return entries
        except Exception:
            self.delete(entries)
            raise


attachment_service = OrderAttachmentService()
