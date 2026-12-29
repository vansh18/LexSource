
import hashlib
import uuid

from pathlib import Path

from fastapi import UploadFile, HTTPException, status

from app.core.config import settings


ALLOWED_EXTENSIONS = {".pdf", ".html", ".htm"}


def validate_file(filename: str, content: bytes) -> tuple[str, str]:
    """
    Validate the uploaded file using its extension
    and actual content signature.

    The client-provided MIME type is not trusted.
    """

    extension = Path(filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF and HTML files are supported."
        )

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty."
        )

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PDF file signature."
            )

        return extension, "application/pdf"

    # Basic HTML content validation.
    try:
        html_content = content.decode("utf-8-sig").lower()
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="HTML file must use a supported text encoding."
        )

    html_indicators = (
        "<html",
        "<!doctype html",
        "<head",
        "<body",
    )

    if not any(
        indicator in html_content[:8192]
        for indicator in html_indicators
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid HTML document."
        )

    return extension, "text/html"


def calculate_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


async def save_uploaded_file(
    file: UploadFile,
) -> tuple[Path, str, str, int]:

    filename = file.filename or ""

    if not filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required."
        )

    if len(filename) > 255:
        raise HTTPException(
            status_code=400,
            detail="Filename is too long."
        )

    # Read one byte beyond the limit to detect oversized files.
    content = await file.read(settings.MAX_UPLOAD_SIZE + 1)

    if len(content) > settings.MAX_UPLOAD_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 25 MB upload limit."
        )

    extension, content_type = validate_file(
        filename,
        content
    )

    sha256_hash = calculate_sha256(content)

    # Never use the original filename as a storage path.
    storage_name = f"{uuid.uuid4().hex}{extension}"

    storage_dir = settings.UPLOAD_DIR
    storage_dir.mkdir(parents=True, exist_ok=True)

    storage_path = storage_dir / storage_name

    try:
        with storage_path.open("xb") as destination:
            destination.write(content)

    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Unable to store uploaded document."
        )

    return (
        storage_path,
        sha256_hash,
        content_type,
        len(content)
    )
