"""Source-native inventory for raster formats accepted by MinerU."""

from io import BytesIO

from PIL import Image

from src.modules.knowledge.artifacts.manifest import SourceInventory, SourceObject
from src.modules.knowledge.retrieval.contracts import ImageLocation

RASTER_DECODERS = ("PNG", "JPEG", "WEBP", "GIF", "BMP", "JPEG2000")


def read_image_inventory(data: bytes) -> SourceInventory:
    with Image.open(BytesIO(data), formats=RASTER_DECODERS) as image:
        image.verify()
    with Image.open(BytesIO(data), formats=RASTER_DECODERS) as image:
        animated = bool(getattr(image, "is_animated", False))
    return SourceInventory(
        objects=(SourceObject(object_key="image", location=ImageLocation(kind="image")),),
        status="partial" if animated else "verified",
        gaps=("animated_image_frames_unmapped",) if animated else (),
    )
