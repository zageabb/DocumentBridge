"""Bounded content previews of modern Office documents, not Office pagination."""
from io import BytesIO
from itertools import islice
from pathlib import PurePosixPath
import math
import zipfile

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .core import DocumentError, MAX_EDGE, MAX_PIXELS, Thumbnail

MAX_EXPANDED = 48 * 1024 * 1024
MAX_MEMBER = 16 * 1024 * 1024
MAX_TEXT = 2000
INK = "#243142"


def check_package(data: bytes) -> None:
    """Refuse excessive or unsafe ZIP members before invoking Office parsers."""
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 4096 or sum(e.file_size for e in entries) > MAX_EXPANDED:
                raise DocumentError("container_too_large")
            seen = set()
            for entry in entries:
                name = entry.filename
                path = PurePosixPath(name)
                if (name in seen or path.is_absolute() or ".." in path.parts
                        or "\\" in name or entry.flag_bits & 1):
                    raise DocumentError("invalid_document")
                seen.add(name)
                if entry.file_size > MAX_MEMBER:
                    raise DocumentError("container_too_large")
                if name.lower().endswith((".xml", ".rels")):
                    # Reject declarations before any XML parser sees the input.
                    raw = archive.read(entry).replace(b"\0", b"").upper()
                    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
                        raise DocumentError("invalid_document")
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError):
        raise DocumentError("invalid_document") from None


def font(size):
    return ImageFont.load_default(size=max(8, min(90, int(size))))


def printable(value):
    # Bound layout work; retain line breaks but omit control characters.
    return "".join(c for c in str(value)[:MAX_TEXT] if c.isprintable() or c in "\n\t")


def wrap(draw, text, f, width):
    """Break long words as well as ordinary lines."""
    if width < 1:
        return []
    lines = []
    for paragraph in printable(text).expandtabs(4).split("\n"):
        line = ""
        for word in paragraph.split():
            new = (line + " " + word).strip()
            if draw.textlength(new, font=f) <= width:
                line = new
                continue
            if line:
                lines.append(line)
                line = ""
            for c in word:
                if line and draw.textlength(line + c, font=f) > width:
                    lines.append(line)
                    line = ""
                line += c
        lines.append(line)
    return lines


def text_block(draw, text, box, *, size=18, color=INK, align="left"):
    x, y, right, bottom = box
    f = font(size)
    step = max(12, int(size * 1.35))
    for line in wrap(draw, text, f, right - x):
        if y + step > bottom:
            return bottom
        if draw.textlength(line, font=f) > right - x:
            y += step
            continue
        shift = 0
        if align == "center":
            shift = (right - x - draw.textlength(line, font=f)) / 2
        elif align == "right":
            shift = right - x - draw.textlength(line, font=f)
        draw.text((x + max(0, shift), y), line, font=f, fill=color)
        y += step
    return y


def fit_text(draw, text, box, *, size=15, color=INK):
    """Draw one cell value, with an ellipsis when it cannot fit."""
    x, y, right, bottom = box
    f = font(size)
    value = printable(text).replace("\n", " ")
    if right <= x or bottom - y < size:
        return
    if draw.textlength(value, font=f) > right - x:
        lo, hi = 0, len(value)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if draw.textlength(value[:mid] + "…", font=f) <= right - x:
                lo = mid
            else:
                hi = mid - 1
        value = value[:lo] + "…" if lo else ""
    draw.text((x, y), value, font=f, fill=color)


def canvas(w, h):
    if w is None or h is None or not all(math.isfinite(v) and 0 < v <= 100_000_000 for v in (w, h)):
        raise DocumentError("invalid_dimensions")
    scale = min(1100 / w, 1400 / h)
    if min(w, h) * scale < 1:
        raise DocumentError("invalid_dimensions")
    return Image.new("RGB", (round(w * scale), round(h * scale)), "white")


def png_result(image, format, width):
    image.thumbnail((width, MAX_EDGE), Image.Resampling.LANCZOS)
    out = BytesIO()
    image.save(out, format="PNG")
    return Thumbnail(out.getvalue(), *image.size, format, "content_preview")


def picture(image, blob, box):
    """Fit a supported embedded raster image within its display box."""
    x, y, right, bottom = map(int, box)
    if right <= x or bottom <= y:
        return
    try:
        with Image.open(BytesIO(blob)) as source:
            if source.width * source.height > MAX_PIXELS:
                return
            oriented = ImageOps.exif_transpose(source).convert("RGBA")
            oriented.thumbnail((right - x, bottom - y), Image.Resampling.LANCZOS)
            image.paste(oriented, (x, y), oriented)
    except (OSError, ValueError, Image.DecompressionBombError):
        return


def word_preview(data):
    from docx import Document
    from docx.oxml.ns import qn
    from docx.text.paragraph import Paragraph
    from docx.table import Table

    doc = Document(BytesIO(data))
    section = doc.sections[0]
    image = canvas(section.page_width, section.page_height)
    draw = ImageDraw.Draw(image)
    w, h = image.size
    scale = w / section.page_width
    def margin(value, fallback, limit):
        return min(limit, max(12, round(value * scale) if value is not None else fallback))
    left = margin(section.left_margin, 60, w // 3)
    right = w - margin(section.right_margin, 60, w // 3)
    y = margin(section.top_margin, 60, h // 3)
    bottom = h - margin(section.bottom_margin, 60, h // 3)
    if right <= left or bottom <= y:
        raise DocumentError("invalid_dimensions")
    start_y = y
    for block in islice(doc.element.body, 200):
        if y >= bottom - 16:
            break
        if block.tag == qn("w:p"):
            p = Paragraph(block, doc)
            if p.paragraph_format.page_break_before and y > start_y:
                break
            # Retain only text before the first explicit page break.
            parts = []
            stop = False
            for node in block.iter():
                if node.tag == qn("w:br"):
                    if node.get(qn("w:type")) == "page":
                        stop = True
                        break
                    parts.append("\n")
                elif node.tag == qn("w:t"):
                    parts.append(node.text or "")
                elif node.tag == qn("w:tab"):
                    parts.append(" ")
            style = (p.style.name or "") if p.style else ""
            size = 30 if style.startswith(("Title", "Heading")) else 19
            first_run = next((r for r in p.runs if r.text.strip()), None)
            if first_run is not None and first_run.font.size:
                size = max(12, min(48, int(first_run.font.size.pt * 1.6)))
            y = text_block(draw, "".join(parts), (left, y, right, bottom), size=size) + 8
            if stop:
                break
            for blip in islice(block.xpath('.//a:blip'), 4):
                rid = blip.get(qn("r:embed"))
                part = doc.part.related_parts.get(rid)
                if part is None or not part.content_type.startswith("image/"):
                    continue
                end = min(bottom, y + 230)
                picture(image, part.blob, (left, y, right, end))
                y = end + 8
        elif block.tag == qn("w:tbl"):
            table = Table(block, doc)
            for row in islice(table.rows, 25):
                if y + 35 > bottom:
                    break
                cells = list(islice(row.cells, 8))
                for index, cell in enumerate(cells):
                    x = left + index * (right - left) // len(cells)
                    end = left + (index + 1) * (right - left) // len(cells)
                    draw.rectangle((x, y, end, y + 34), outline="#adb6c0")
                    fit_text(draw, cell.text, (x+5, y+7, end-5, y+34))
                y += 35
            y += 12
    return image


def xlsx_preview(data):
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    book = load_workbook(BytesIO(data), read_only=True, data_only=True, keep_links=False)
    try:
        sheet = next((s for s in book.worksheets if s.sheet_state == "visible"), None)
        if sheet is None:
            raise DocumentError("empty_document")
        image = Image.new("RGB", (1100, 650), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 1099, 44), fill="#216047")
        fit_text(draw, sheet.title, (16, 9, 1080, 41), size=24, color="white")
        cols, rows = 8, 18
        x0, y0, cw, rh = 50, 74, 129, 31
        for c in range(cols):
            x = x0 + c*cw
            draw.rectangle((x, 46, x+cw, y0), fill="#edf0f3", outline="#c7cfd8")
            fit_text(draw, get_column_letter(c+1), (x+8, 52, x+cw-4, y0))
        # The requested bounds, not worksheet dimensions, control iteration.
        for r, cells in enumerate(sheet.iter_rows(min_row=1, max_row=rows,
                                                  min_col=1, max_col=cols)):
            y = y0 + r*rh
            draw.rectangle((0, y, x0, y+rh), fill="#edf0f3", outline="#c7cfd8")
            fit_text(draw, r+1, (8, y+6, x0-4, y+rh))
            for c, cell in enumerate(cells):
                x = x0 + c*cw
                color = "white"
                fill = getattr(cell, "fill", None)
                if fill is not None and fill.patternType == "solid" and fill.fgColor.type == "rgb":
                    rgb = fill.fgColor.rgb
                    if isinstance(rgb, str) and len(rgb) == 8:
                        color = "#" + rgb[-6:]
                draw.rectangle((x, y, x+cw, y+rh), fill=color, outline="#c7cfd8")
                if cell.value is not None:
                    fit_text(draw, cell.value, (x+4, y+6, x+cw-4, y+rh))
        return image
    finally:
        book.close()


def rgb(color, default):
    try:
        return "#" + str(color.rgb) if color.rgb is not None else default
    except (AttributeError, ValueError, TypeError):
        return default


def pptx_preview(data):
    from pptx import Presentation
    from pptx.enum.dml import MSO_FILL
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    deck = Presentation(BytesIO(data))
    if not len(deck.slides):
        raise DocumentError("empty_document")
    slide = deck.slides[0]
    image = canvas(deck.slide_width, deck.slide_height)
    draw = ImageDraw.Draw(image)
    w, h = image.size
    scale = w / deck.slide_width
    background = slide.background.fill
    if background.type == MSO_FILL.SOLID:
        draw.rectangle((0, 0, w, h), fill=rgb(background.fore_color, "white"))
    for shape in islice(slide.shapes, 200):
        raw_x = round(shape.left * scale)
        raw_y = round(shape.top * scale)
        raw_right = raw_x + round(shape.width * scale)
        raw_bottom = raw_y + round(shape.height * scale)
        x, y = max(0, raw_x), max(0, raw_y)
        right, bottom = min(w, raw_right), min(h, raw_bottom)
        if right <= x or bottom <= y:
            continue
        if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
            picture(image, shape.image.blob, (x, y, right, bottom))
            continue
        fill = getattr(shape, "fill", None)
        if fill is not None and fill.type == MSO_FILL.SOLID:
            draw.rectangle((x, y, right-1, bottom-1), fill=rgb(fill.fore_color, "white"))
        if shape.has_text_frame:
            cursor = y + 5
            for paragraph in islice(shape.text_frame.paragraphs, 80):
                size, color = 23, INK
                first = next(iter(paragraph.runs), None)
                if first is not None:
                    if first.font.size:
                        size = max(10, min(90, round(first.font.size * scale)))
                    color = rgb(first.font.color, INK)
                align = str(paragraph.alignment or "").lower()
                mode = "center" if "center" in align else "right" if "right" in align else "left"
                cursor = text_block(draw, paragraph.text,
                                    (x+6, cursor, right-6, bottom),
                                    size=size, color=color, align=mode)
                if cursor >= bottom:
                    break
    return image


class OfficeAdapter:
    def thumbnail(self, data, format, width):
        check_package(data)
        render = {"docx": word_preview, "xlsx": xlsx_preview, "pptx": pptx_preview}[format]
        try:
            return png_result(render(data), format, width)
        except DocumentError:
            raise
        except ImportError:
            raise DocumentError("dependency_unavailable") from None
        except Exception:
            # Office parsers raise several format-specific exception classes.
            # Do not return source XML or private file details to the caller.
            raise DocumentError("invalid_document") from None
