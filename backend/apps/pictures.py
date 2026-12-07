"""Small copies of uploaded pictures, so a phone never downloads the full file."""

import logging
from io import BytesIO
from typing import IO, TYPE_CHECKING

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

if TYPE_CHECKING:
    from django.db.models.fields.files import FieldFile

logger = logging.getLogger(__name__)

# Longest edge in pixels, at three device pixels to each CSS pixel of a phone.
CARD_EDGE = 480
PAGE_EDGE = 1080
LOGO_EDGE = 512

UNREADABLE = (OSError, ValueError, Image.DecompressionBombError)


def shrink(source: IO[bytes], edge: int) -> ContentFile[bytes]:
    """Return a WebP copy of the picture no longer than `edge` on either side.

    Raises one of `UNREADABLE` when the file cannot be read as a picture.
    """
    with Image.open(source) as original:
        # Phones record which way up a photo is instead of turning its pixels,
        # and the copy keeps no such record.
        picture = ImageOps.exif_transpose(original)
        picture.thumbnail((edge, edge))
        if picture.mode not in {"RGB", "RGBA"}:
            picture = picture.convert("RGBA" if picture.has_transparency_data else "RGB")
        content = BytesIO()
        picture.save(content, format="WEBP", quality=80)
    return ContentFile(content.getvalue())


def small_copy_url(picture: FieldFile, edge: int) -> str | None:
    """Return the address of the picture's small copy, making the copy the first time.

    None when there is no picture, or its file cannot be read: one bad upload
    must not take down the whole shelf.
    """
    if not picture.name:
        return None
    storage = picture.storage
    copy = f"small/{edge}/{picture.name}.webp"
    if not storage.exists(copy):
        try:
            with storage.open(picture.name) as source:
                content = shrink(source, edge)
        except UNREADABLE:
            logger.warning("No small copy could be made of %s", picture.name, exc_info=True)
            return None
        copy = storage.save(copy, content)
    return storage.url(copy)
