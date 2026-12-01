import hashlib
import logging
import time

import requests
from flask import current_app
from werkzeug.datastructures import FileStorage

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
ALLOWED_ASSIGNMENT_EXTENSIONS = {"pdf", "doc", "docx", "txt", "zip", "png", "jpg", "jpeg"}


def is_cloud_storage_configured() -> bool:
    """Return True when Cloudinary environment variables are configured."""
    return all(
        [
            current_app.config.get("CLOUDINARY_CLOUD_NAME"),
            current_app.config.get("CLOUDINARY_API_KEY"),
            current_app.config.get("CLOUDINARY_API_SECRET"),
        ]
    )


def upload_to_cloud(
    file_storage: FileStorage | None,
    folder: str = "smart_campus",
    allowed_extensions: set[str] | None = None,
) -> tuple[str | None, str | None]:
    """Upload a file directly from memory to Cloudinary without local disk persistence.

    Returns (secure_url, status_note).
    """
    if not file_storage or not file_storage.filename:
        return (None, None)

    filename = file_storage.filename.strip()
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    valid_exts = allowed_extensions or ALLOWED_IMAGE_EXTENSIONS
    if ext not in valid_exts:
        return (None, f"Unsupported file format '.{ext}'. Allowed: {', '.join(sorted(valid_exts))}.")

    if not is_cloud_storage_configured():
        return (
            None,
            "Cloud file storage (Cloudinary) is not configured; item saved without uploaded file.",
        )

    cloud_name = current_app.config["CLOUDINARY_CLOUD_NAME"]
    api_key = current_app.config["CLOUDINARY_API_KEY"]
    api_secret = current_app.config["CLOUDINARY_API_SECRET"]
    timestamp = str(int(time.time()))

    params_to_sign = f"folder={folder}&timestamp={timestamp}{api_secret}"
    signature = hashlib.sha1(params_to_sign.encode("utf-8")).hexdigest()

    endpoint = f"https://api.cloudinary.com/v1_1/{cloud_name}/auto/upload"
    try:
        file_storage.stream.seek(0)
        response = requests.post(
            endpoint,
            data={
                "api_key": api_key,
                "timestamp": timestamp,
                "folder": folder,
                "signature": signature,
            },
            files={"file": (filename, file_storage.stream, file_storage.mimetype or "application/octet-stream")},
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        secure_url = payload.get("secure_url")
        if secure_url:
            return (secure_url, None)
        return (None, "Cloud upload did not return a URL.")
    except Exception as exc:
        logger.warning("Cloudinary upload failed: %s", exc)
        return (None, "Cloud upload failed; item was saved without the file attachment.")
