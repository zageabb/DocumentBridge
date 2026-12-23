"""Render bounded text and semantic document previews without executing content."""
from dataclasses import dataclass
from html.parser import HTMLParser
from io import BytesIO, StringIO
import codecs
import csv
import json
import re
import textwrap

from PIL import Image, ImageDraw, ImageFont

from .core import DocumentError, MAX_EDGE, Thumbnail

MAX_PREFIX = 128 * 1024
MAX_LINES = 512
MAX_LINE = 1024
FORMATS = ("md", "html", "txt", "log", "csv", "tsv", "json", "xml",
           "yaml", "py", "js", "sql", "sh", "tex")


@dataclass(frozen=True)
class Block:
    kind: str
    text: str


def decode_prefix(data):
    """Decode UTF-8 or BOM-marked UTF-16, including a truncated last character."""
    encoding = "utf-16" if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) else "utf-8-sig"
    try:
        value = codecs.getincrementaldecoder(encoding)(errors="strict").decode(
            data[:MAX_PREFIX], final=len(data) <= MAX_PREFIX)
    except UnicodeError:
        raise DocumentError("invalid_document") from None
    if any(ord(c) < 32 and c not in "\n\r\t" for c in value):
        raise DocumentError("invalid_document")
    return value.replace("\r\n", "\n").replace("\r", "\n")


def bounded_lines(value):
    return (line[:MAX_LINE] for line in value.splitlines()[:MAX_LINES])


def markdown_blocks(value):
    """Recognise a limited Markdown subset; raw HTML stays literal."""
    fenced = None
    for line in bounded_lines(value):
        stripped = line.lstrip()
        fence = re.match(r"^(`{3,}|~{3,})", stripped)
        if fence:
            token = fence.group(1)
            if fenced is None:
                fenced = token
                continue
            if token[0] == fenced[0] and len(token) >= len(fenced) and not stripped[len(token):].strip():
                fenced = None
                continue
        if fenced:
            yield Block("code", line)
            continue
        h = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if h:
            yield Block("h1" if len(h[1]) == 1 else "h2", h[2])
            continue
        # Preserve link labels; never fetch link or image destinations.
        line = re.sub(r"!?\[([^\]\n]*)\]\([^\)\n]*\)", r"\1", line)
        line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line)
        if re.match(r"^\s*[-+*]\s+", line):
            yield Block("body", re.sub(r"^\s*[-+*]\s+", "• ", line))
        elif stripped.startswith(">"):
            yield Block("quote", line.lstrip()[1:].lstrip())
        elif "|" in line:
            yield Block("code", line)
        else:
            yield Block("body", line)


class SemanticHTML(HTMLParser):
    """Extract text and selected block structure; ignore attributes and active content."""

    suppressed = {"head", "script", "style", "iframe", "object", "embed", "svg",
                  "math", "template", "noscript", "audio", "video", "canvas"}
    blocks = {"p", "div", "section", "article", "header", "footer", "main",
              "li", "blockquote", "pre", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br", "hr"}
    void = {"area", "base", "br", "col", "embed", "hr", "img", "input",
            "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = []
        self.result = []
        self.pending = []
        self.kind = "body"

    def flush(self):
        raw = "".join(self.pending)
        text = raw.strip() if self.kind == "code" else " ".join(raw.split())
        if text and len(self.result) < MAX_LINES:
            self.result.extend(Block(self.kind, line[:MAX_LINE])
                               for line in text.splitlines()[:MAX_LINES-len(self.result)])
        self.pending.clear()

    def handle_starttag(self, tag, attrs):
        if self.hidden:
            if tag in self.suppressed and tag not in self.void:
                self.hidden.append(tag)
            return
        if tag in self.suppressed:
            self.flush()
            if tag not in self.void:
                self.hidden.append(tag)
            return
        if tag in self.blocks:
            self.flush()
            self.kind = ("h1" if tag == "h1" else "h2" if tag in {"h2","h3","h4","h5","h6"}
                         else "code" if tag == "pre" else "quote" if tag == "blockquote" else "body")
            if tag == "li":
                self.pending.append("• ")
        elif tag in {"td", "th"} and self.pending:
            self.pending.append(" | ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.void:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag in self.blocks:
            self.flush()
            self.kind = "body"

    def handle_data(self, data):
        if not self.hidden and len(self.result) < MAX_LINES:
            self.pending.append(data)


def html_blocks(value):
    parser = SemanticHTML()
    try:
        parser.feed(value)
        parser.close()
    except (AssertionError, ValueError):
        raise DocumentError("invalid_document") from None
    parser.flush()
    return parser.result


def delimited_blocks(value, delimiter):
    # Use a bounded prefix. Do not evaluate spreadsheet formulas.
    # A truncated final quoted field is treated as text by the CSV reader.
    for index, row in enumerate(csv.reader(StringIO(value), delimiter=delimiter)):
        if index == 18:
            break
        yield Block("cells", " | ".join(c.replace("\n", " ")[:120] for c in row[:8]))


def blocks_for(value, format, truncated=False):
    if format == "md":
        return markdown_blocks(value)
    if format == "html":
        return html_blocks(value)
    if format in {"csv", "tsv"}:
        return delimited_blocks(value, "," if format == "csv" else "\t")
    if format == "json" and not truncated and len(value) <= 8192:
        try:
            value = json.dumps(json.loads(value), indent=2, ensure_ascii=True)
        except (ValueError, RecursionError):
            # A source preview is useful even if JSON is incomplete or invalid.
            pass
    kind = "body" if format in {"txt", "log"} else "code"
    return (Block(kind, line) for line in bounded_lines(value))


def render(blocks, width):
    """Draw only the first fixed-size page using a controlled style."""
    image = Image.new("RGB", (850, 1100), "white")
    draw = ImageDraw.Draw(image)
    fonts = {key: ImageFont.load_default(size=size) for key, size in
             {"body": 21, "h1": 38, "h2": 29, "quote": 20, "code": 17, "cells": 17}.items()}
    colors = {"body": "#263341", "h1": "#14263a", "h2": "#14263a",
              "quote": "#526477", "code": "#264b63", "cells": "#263341"}
    y = 54
    for block in blocks:
        f = fonts[block.kind]
        step = f.size + 9
        x = 64 if block.kind == "quote" else 54
        available = 850 - x - 54
        text = block.text[:MAX_LINE].expandtabs(4)
        # Bound and split long lines with a measured character limit.
        lines = textwrap.wrap(text, width=65, replace_whitespace=False,
                              drop_whitespace=False, break_long_words=True,
                              break_on_hyphens=False) or [""]
        for line in lines:
            while line:
                low, high = 0, len(line)
                while low < high:
                    mid = (low + high + 1) // 2
                    if draw.textlength(line[:mid], font=f) <= available:
                        low = mid
                    else:
                        high = mid - 1
                end = low
                if not end:
                    break
                if y + step > 1046:
                    break
                draw.text((x, y), line[:end], font=f, fill=colors[block.kind])
                line = line[end:]
                y += step
            if y + step > 1046:
                break
            if not text:
                y += step
        y += 8
        if y + step > 1046:
            break
    image.thumbnail((width, MAX_EDGE), Image.Resampling.LANCZOS)
    out = BytesIO()
    image.save(out, format="PNG")
    return out.getvalue(), *image.size


class TextAdapter:
    def thumbnail(self, data, format, width):
        value = decode_prefix(data)
        try:
            png, w, h = render(blocks_for(value, format, len(data) > MAX_PREFIX), width)
        except (ValueError, UnicodeError, csv.Error) as exc:
            if isinstance(exc, DocumentError):
                raise
            raise DocumentError("invalid_document") from None
        return Thumbnail(png, w, h, format, "content_preview")
