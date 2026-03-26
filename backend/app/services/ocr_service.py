import io
import os
from typing import Optional

from PIL import Image
from PIL import UnidentifiedImageError
import pytesseract
from pytesseract import TesseractNotFoundError


def extract_text_from_image(image_bytes: bytes) -> str:
    try:
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    except UnidentifiedImageError as exc:
        raise RuntimeError("Uploaded file is not a valid image") from exc

    tesseract_cmd: Optional[str] = os.getenv("TESSERACT_CMD")
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    try:
        text = pytesseract.image_to_string(image)
    except TesseractNotFoundError as exc:
        raise RuntimeError(
            "Tesseract is not installed or not in PATH. Install Tesseract or set TESSERACT_CMD in .env"
        ) from exc
    return text.strip()
