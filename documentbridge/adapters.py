"""Built-in PDF and raster image adapters."""
from io import BytesIO
import math
import warnings

from .core import DocumentError, MAX_EDGE, MAX_PIXELS, Thumbnail


def pdf_thumbnail(data: bytes, format: str, width: int) -> Thumbnail:
    import pymupdf

    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise DocumentError("password_required")
            if doc.page_count < 1:
                raise DocumentError("empty_document")
            page = doc[0]
            rect = page.rect
            if not all(math.isfinite(v) and 0 < v <= 200_000
                       for v in (rect.width, rect.height)):
                raise DocumentError("invalid_dimensions")
            scale = min(width / rect.width, MAX_EDGE / rect.height)
            # Reject sub-pixel extreme aspect ratios rather than render a zero edge.
            if min(rect.width, rect.height) * scale < 1:
                raise DocumentError("invalid_dimensions")
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale),
                                  colorspace=pymupdf.csRGB, alpha=False)
            if pix.width > width or pix.height > MAX_EDGE:
                # Native integer rounding can exceed the target by one pixel.
                from PIL import Image
                with Image.open(BytesIO(pix.tobytes("png"))) as image:
                    image.thumbnail((width, MAX_EDGE))
                    out = BytesIO()
                    image.save(out, format="PNG")
                    return Thumbnail(out.getvalue(), *image.size, format, "page_render")
            return Thumbnail(pix.tobytes("png"), pix.width, pix.height, format, "page_render")
    except DocumentError:
        raise
    except (ValueError, RuntimeError, OSError, OverflowError):
        raise DocumentError("invalid_document") from None


class PDFAdapter:
    def thumbnail(self, data: bytes, format: str, width: int) -> Thumbnail:
        return pdf_thumbnail(data, format, width)


class ImageAdapter:
    def thumbnail(self, data: bytes, format: str, width: int) -> Thumbnail:
        from PIL import Image, ImageOps

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(data), formats=[format.upper()]) as image:
                    if image.width * image.height > MAX_PIXELS:
                        raise DocumentError("image_too_large")
                    image.seek(0)
                    # Apply camera orientation before scaling. Do not upscale.
                    oriented = ImageOps.exif_transpose(image)
                    oriented.thumbnail((width, MAX_EDGE), Image.Resampling.LANCZOS)
                    # Keep transparency; remove source metadata from the PNG.
                    rgba = oriented.convert("RGBA")
                    out = BytesIO()
                    rgba.info.clear()
                    rgba.save(out, format="PNG")
                    return Thumbnail(out.getvalue(), *rgba.size, format, "image_render")
        except DocumentError:
            raise
        except (Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise DocumentError("image_too_large") from None
        except (OSError, ValueError, SyntaxError, OverflowError):
            raise DocumentError("invalid_document") from None
