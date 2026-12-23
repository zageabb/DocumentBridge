"""Sequential thumbnail batches with bounded item count and per-item results."""
from dataclasses import asdict, dataclass
from itertools import islice
from pathlib import Path
import re
from typing import Iterable

from .core import DocumentError, MAX_EDGE, Registry

MAX_BATCH_ITEMS = 1000
MAX_SOURCE_CHARS = 4096


@dataclass(frozen=True)
class BatchItem:
    """One requested document; no PNG bytes are retained."""
    index: int
    source: str | None
    output_path: str | None
    state: str
    format: str | None = None
    width: int | None = None
    height: int | None = None
    fidelity: str | None = None
    page: int | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class BatchResult:
    items: tuple[BatchItem, ...]

    @property
    def total(self) -> int:
        return len(self.items)

    @property
    def succeeded(self) -> int:
        return sum(item.state == "passed" for item in self.items)

    @property
    def failed(self) -> int:
        return self.total - self.succeeded

    def as_dict(self) -> dict:
        """Return metadata suitable for JSON serialization."""
        return {"total": self.total, "succeeded": self.succeeded,
                "failed": self.failed, "items": [asdict(item) for item in self.items]}


def source_text(value):
    if not isinstance(value, (str, Path)):
        return None
    source = str(value)
    if not source or len(source) > MAX_SOURCE_CHARS or "\0" in source:
        return None
    return source


def output_name(index, source):
    """Use a portable basename and index. Never copy source directory components."""
    name = Path(source).name
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._-")[:96]
    return f"{index:06d}-{safe or 'document'}.png"


def thumbnail_batch(sources: Iterable[str | Path], *, output_dir: str | Path,
                    width: int = 400, registry: Registry | None = None) -> BatchResult:
    """Render a sequential batch to an existing directory without overwriting.

    Global argument errors stop the batch before rendering. Individual document
    errors become failed items, and the next document is processed.
    """
    # Deferred import keeps the public API independent of this orchestration module.
    from . import default_registry, thumbnail

    if type(width) is not int or not 1 <= width <= MAX_EDGE:
        raise DocumentError("invalid_width")
    if registry is not None and not isinstance(registry, Registry):
        raise DocumentError("invalid_registry")
    if isinstance(sources, (str, bytes, Path)):
        raise DocumentError("invalid_batch")
    try:
        requests = list(islice(iter(sources), MAX_BATCH_ITEMS + 1))
    except MemoryError:
        raise
    except Exception:
        raise DocumentError("invalid_batch") from None
    if len(requests) > MAX_BATCH_ITEMS:
        raise DocumentError("batch_too_large")
    if not isinstance(output_dir, (str, Path)) or not source_text(output_dir):
        raise DocumentError("output_unavailable")
    try:
        root = Path(output_dir).resolve(strict=True)
        if not root.is_dir():
            raise DocumentError("output_unavailable")
    except (OSError, RuntimeError, ValueError) as exc:
        if isinstance(exc, DocumentError):
            raise
        raise DocumentError("output_unavailable") from None

    # Prevent a generated file from becoming another requested source, even
    # when that source does not exist at the beginning of the batch.
    inputs = []
    source_paths = set()
    for raw in requests:
        source = source_text(raw)
        if source is not None:
            try:
                normalized = Path(source).resolve(strict=False)
                source_paths.add(normalized)
            except (OSError, RuntimeError, ValueError):
                source = None
        inputs.append(source)

    active_registry = registry if registry is not None else default_registry()
    items = []
    for index, source in enumerate(inputs, 1):
        if source is None:
            items.append(BatchItem(index, None, None, "failed", error_code="invalid_source"))
            continue
        target = root / output_name(index, source)
        if target in source_paths:
            items.append(BatchItem(index, source, str(target), "failed",
                                   error_code="output_conflicts_source"))
            continue
        try:
            result = thumbnail(source, width=width, output=target, registry=active_registry)
            items.append(BatchItem(index, source, str(target), "passed", result.format,
                                   result.width, result.height, result.fidelity, result.page))
            # A batch result retains metadata only, not all the decoded PNGs.
            del result
        except DocumentError as exc:
            items.append(BatchItem(index, source, str(target), "failed", error_code=exc.code))
        except MemoryError:
            # A process resource failure is not an ordinary document failure.
            raise
        except Exception:
            # Third-party adapters can raise unexpected exceptions. Keep source
            # data and exception messages out of a batch report.
            items.append(BatchItem(index, source, str(target), "failed",
                                   error_code="render_failed"))
    return BatchResult(tuple(items))
