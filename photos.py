"""Photo clean-up: every upload is decoded and saved again as a plain JPEG.

That rejects files that only pretend to be images and drops hidden metadata,
including the GPS position phones store inside photos.
"""
import hashlib
import io

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 50_000_000
MAX_SIDE = 1600
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")


class InvalidPhoto(ValueError):
    pass


def clean_photo(data: bytes) -> tuple[bytes, str]:
    """Returns (jpeg_bytes, sha256) or raises InvalidPhoto."""
    try:
        with Image.open(io.BytesIO(data), formats=ALLOWED_FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise InvalidPhoto("La foto tiene demasiada resolución.")
            image = ImageOps.exif_transpose(image).convert("RGB")
    except InvalidPhoto:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise InvalidPhoto("El archivo no es una foto válida.") from exc
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    output = io.BytesIO()
    image.save(output, "JPEG", quality=82)
    cleaned = output.getvalue()
    return cleaned, hashlib.sha256(cleaned).hexdigest()
