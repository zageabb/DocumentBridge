"""Local document detection and PNG thumbnail contracts."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import os
import stat
from typing import Protocol
import zipfile

MAX_INPUT = 32 * 1024 * 1024
MAX_EDGE = 2048
MAX_PIXELS = 16_000_000
OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ODF_MIMES = {b"application/vnd.oasis.opendocument.text":"odt",
             b"application/vnd.oasis.opendocument.spreadsheet":"ods",
             b"application/vnd.oasis.opendocument.presentation":"odp"}


class DocumentError(ValueError):
    """A stable error code for a document operation."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Detection:
    format: str
    evidence: str  # signature, container, extension, unknown


@dataclass(frozen=True)
class Thumbnail:
    png: bytes
    width: int
    height: int
    format: str
    fidelity: str
    page: int = 1


class Adapter(Protocol):
    def thumbnail(self, data: bytes, format: str, width: int) -> Thumbnail: ...


class Registry:
    def __init__(self):
        self._adapters: dict[str, Adapter] = {}

    def register(self, format: str, adapter: Adapter) -> None:
        if not format or format in self._adapters:
            raise DocumentError("duplicate_or_invalid_format")
        self._adapters[format] = adapter

    def formats(self) -> tuple[str, ...]:
        return tuple(sorted(self._adapters))

    def get(self, format: str) -> Adapter:
        if format not in self._adapters:
            raise DocumentError("unsupported_format")
        return self._adapters[format]


def read_source(path: str | Path) -> bytes:
    """Read a bounded regular file; never open it for writing."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)
                     | getattr(os, "O_BINARY", 0))
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode):
                raise DocumentError("not_regular_file")
            if info.st_size > MAX_INPUT:
                raise DocumentError("input_too_large")
            with os.fdopen(fd, "rb", closefd=False) as handle:
                data = handle.read(MAX_INPUT + 1)
        finally:
            os.close(fd)
    except OSError:
        raise DocumentError("input_unavailable") from None
    if len(data) > MAX_INPUT:
        raise DocumentError("input_too_large")
    if not data:
        raise DocumentError("empty_input")
    return data


_HINTS = {
    "doc", "docx", "xlsx", "xlsm", "xls", "ppt", "pptx",
    "odt", "ods", "odp", "rtf", "eml", "msg", "md", "html",
    "txt", "log", "csv", "tsv", "json", "xml", "yaml", "svg",
    "mmd", "dot", "tex", "py", "js", "sql", "sh"
}
_ALIASES = {"markdown": "md", "htm": "html", "mermaid": "mmd", "yml": "yaml", "gv": "dot", "graphviz": "dot"}


def identify(data: bytes, name: str = "") -> Detection:
    """Use binary signatures first. Extension hints are not verification."""
    if not data:
        raise DocumentError("empty_input")
    if len(data) > MAX_INPUT:
        raise DocumentError("input_too_large")
    if b"%PDF-" in data[:1024] and data[:1024].lstrip().startswith(b"%PDF-"):
        return Detection("pdf", "signature")
    signatures = (
        (b"\x89PNG\r\n\x1a\n", "png"), (b"\xff\xd8\xff", "jpeg"),
        (b"GIF87a", "gif"), (b"GIF89a", "gif"), (b"BM", "bmp"),
        (b"II*\x00", "tiff"), (b"MM\x00*", "tiff"),
        (b"II+\x00", "tiff"), (b"MM\x00+", "tiff"),
    )
    for signature, format in signatures:
        if data.startswith(signature):
            return Detection(format, "signature")
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return Detection("webp", "signature")
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(BytesIO(data)) as archive:
                # Inspect directory names only. Do not extract or expand members.
                entries = archive.infolist()
                if len(entries) > 4096:
                    raise DocumentError("container_too_large")
                names = {entry.filename for entry in entries}
                if "mimetype" in names and "content.xml" in names:
                    entry = archive.getinfo("mimetype")
                    if entry.file_size <= 128 and not entry.flag_bits & 1:
                        kind = ODF_MIMES.get(archive.read(entry))
                        if kind:
                            return Detection(kind, "container")
                if "[Content_Types].xml" in names:
                    kinds = [kind for member, kind in (
                        ("word/document.xml", "docx"),
                        ("xl/workbook.xml", "xlsx"),
                        ("ppt/presentation.xml", "pptx"),
                    ) if member in names]
                    if len(kinds) == 1:
                        # Macro status cannot be verified from filenames alone.
                        return Detection(kinds[0], "container")
        except (zipfile.BadZipFile, UnicodeError, ValueError, RuntimeError, NotImplementedError) as exc:
            if isinstance(exc, DocumentError):
                raise
            raise DocumentError("invalid_document") from None
        return Detection("zip", "signature")
    suffix = Path(name).suffix.lower().lstrip(".")
    if data.startswith(OLE_SIGNATURE):
        return Detection(suffix, "extension") if suffix in {"doc","xls","ppt","msg"} else Detection("ole", "signature")
    if data.startswith(b"{\\rtf"):
        return Detection("rtf", "signature")
    suffix = _ALIASES.get(suffix, suffix)
    return Detection(suffix, "extension") if suffix in _HINTS else Detection("unknown", "unknown")


def detect(path: str | Path) -> Detection:
    return identify(read_source(path), str(path))
