"""Versioned API for first-page PNG thumbnails."""
from pathlib import Path

from .core import Adapter, Detection, DocumentError, Registry, Thumbnail, MAX_EDGE
from .core import detect, identify, read_source
from .adapters import PDFAdapter, ImageAdapter
from .office import OfficeAdapter
from .diagrams import DiagramAdapter
from .extended import ExtendedAdapter
from .textpreview import TextAdapter, FORMATS as TEXT_FORMATS
from .batch import BatchItem, BatchResult, thumbnail_batch

__version__ = "0.1.0"


def default_registry() -> Registry:
    registry = Registry()
    registry.register("pdf", PDFAdapter())
    for format in ("png", "jpeg", "gif", "bmp", "tiff", "webp"):
        registry.register(format, ImageAdapter())
    for format in ("docx", "xlsx", "pptx"):
        registry.register(format, OfficeAdapter())
    for format in TEXT_FORMATS:
        registry.register(format, TextAdapter())
    for format in ("svg", "mmd", "dot"):
        registry.register(format, DiagramAdapter())
    for format in ("odt", "ods", "odp", "rtf", "eml", "msg", "xls", "doc", "ppt"):
        registry.register(format, ExtendedAdapter())
    return registry


def thumbnail(source: str | Path, *, width: int = 400,
              output: str | Path | None = None,
              registry: Registry | None = None) -> Thumbnail:
    """Render the first page or frame. Return PNG bytes and optionally save them."""
    if type(width) is not int or not 1 <= width <= MAX_EDGE:
        raise DocumentError("invalid_width")
    data = read_source(source)
    detection = identify(data, str(source))
    adapter = (registry if registry is not None else default_registry()).get(detection.format)
    result = adapter.thumbnail(data, detection.format, width)
    if output is not None:
        # Exclusive creation prevents overwriting the input or an existing image.
        try:
            handle = Path(output).open("xb")
        except FileExistsError:
            raise DocumentError("output_exists") from None
        except OSError:
            raise DocumentError("output_unavailable") from None
        try:
            with handle:
                handle.write(result.png)
        except OSError:
            # The new file may be incomplete. Do not delete an unrelated path.
            raise DocumentError("output_write_failed") from None
    return result


__all__ = ["Adapter", "Detection", "DocumentError", "Registry", "Thumbnail",
           "default_registry", "detect", "identify", "thumbnail",
           "BatchItem", "BatchResult", "thumbnail_batch"]
