import json

from pathlib import Path

from app.core.config import settings
from app.schemas.extraction import ExtractionResult


def save_extraction(
    version_id: str,
    result: ExtractionResult
) -> Path:

    processed_dir = (
        settings.UPLOAD_DIR.parent / "processed"
    )

    processed_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = (
        processed_dir / f"{version_id}.json"
    )

    temporary_path = output_path.with_suffix(
        ".json.tmp"
    )

    with temporary_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            result.model_dump(mode="json"),
            file,
            ensure_ascii=False,
            indent=2
        )

    temporary_path.replace(output_path)

    return output_path
