import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
import zipfile

import pymupdf
from PIL import Image

from documentbridge import (DocumentError, Registry, default_registry, detect,
                            identify, thumbnail)
from documentbridge.core import MAX_INPUT


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def pdf(self, *, encrypted=False, landscape=False):
        path = self.root / "test.pdf"
        with pymupdf.open() as doc:
            p = doc.new_page(width=300 if landscape else 100, height=100 if landscape else 200)
            p.draw_rect(p.rect, color=None, fill=(1, 0, 0))
            p = doc.new_page()
            p.draw_rect(p.rect, color=None, fill=(0, 0, 1))
            options = dict(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="test", owner_pw="owner") if encrypted else {}
            doc.save(path, **options)
        return path

    def assert_error(self, code, func, *args, **kwargs):
        with self.assertRaises(DocumentError) as caught:
            func(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_first_pdf_page_and_source_unchanged(self):
        path = self.pdf()
        before = hashlib.sha256(path.read_bytes()).digest()
        result = thumbnail(path, width=200, output=self.root / "out.png")
        self.assertEqual((result.width, result.height, result.page, result.fidelity), (200, 400, 1, "page_render"))
        self.assertEqual(hashlib.sha256(path.read_bytes()).digest(), before)
        with Image.open(BytesIO(result.png)) as image:
            self.assertEqual(image.getpixel((100, 100)), (255, 0, 0))
        self.assertEqual((self.root / "out.png").read_bytes(), result.png)

    def test_pdf_landscape(self):
        result = thumbnail(self.pdf(landscape=True), width=300)
        self.assertEqual((result.width, result.height), (300, 100))

    def test_locked_pdf(self):
        self.assert_error("password_required", thumbnail, self.pdf(encrypted=True))

    def test_all_raster_formats(self):
        for format in ("PNG", "JPEG", "BMP", "TIFF", "WEBP", "GIF"):
            with self.subTest(format=format):
                path = self.root / (format + ".unknown")
                Image.new("RGB", (80, 40), "red").save(path, format=format)
                self.assertEqual(detect(path).format, format.lower())
                result = thumbnail(path, width=40)
                self.assertEqual((result.width, result.height), (40, 20))
                with Image.open(BytesIO(result.png)) as image:
                    image.verify()

    def test_first_gif_frame(self):
        path = self.root / "multi.gif"
        first = Image.new("RGB", (10, 10), "red")
        first.save(path, save_all=True, append_images=[Image.new("RGB", (10, 10), "blue")])
        with Image.open(BytesIO(thumbnail(path).png)) as image:
            self.assertEqual(image.getpixel((5, 5)), (255, 0, 0, 255))

    def test_alpha_and_no_upscale(self):
        path = self.root / "alpha.png"
        Image.new("RGBA", (10, 20), (0, 0, 0, 0)).save(path)
        result = thumbnail(path)
        self.assertEqual((result.width, result.height), (10, 20))
        with Image.open(BytesIO(result.png)) as image:
            self.assertEqual(image.getpixel((0, 0))[3], 0)

    def test_exif_orientation(self):
        path = self.root / "rotate.jpg"
        image = Image.new("RGB", (60, 30))
        exif = image.getexif()
        exif[274] = 6
        image.save(path, exif=exif)
        result = thumbnail(path)
        self.assertEqual((result.width, result.height), (30, 60))

    def test_height_cap(self):
        path = self.root / "tall.png"
        Image.new("RGB", (100, 3000)).save(path)
        self.assertLessEqual(thumbnail(path, width=400).height, 2048)

    def test_invalid_and_unsupported(self):
        for filename, data, error in [
            ("bad.png", b"\x89PNG\r\n\x1a\n", "invalid_document"),
            ("bad.pdf", b"%PDF-1.7\n", "invalid_document"),
            ("fake.pdf", b"hello", "unsupported_format"),
            ("empty", b"", "empty_input"),
            ("text.unknown", b"hello", "unsupported_format"),
        ]:
            with self.subTest(filename=filename):
                path = self.root / filename
                path.write_bytes(data)
                self.assert_error(error, thumbnail, path)

    def test_output_never_overwrites(self):
        path = self.pdf()
        original = path.read_bytes()
        self.assert_error("output_exists", thumbnail, path, output=path)
        self.assertEqual(path.read_bytes(), original)

    def test_limits(self):
        path = self.pdf()
        for width in (0, -1, 2049, True, 1.5):
            self.assert_error("invalid_width", thumbnail, path, width=width)
        big = self.root / "big"
        with big.open("wb") as f:
            f.truncate(MAX_INPUT + 1)
        self.assert_error("input_too_large", detect, big)
        self.assert_error("not_regular_file", detect, self.root)
        self.assert_error("input_unavailable", detect, self.root / "absent")

    def test_oversize_image(self):
        path = self.root / "big.png"
        Image.new("1", (4100, 4100)).save(path)
        self.assert_error("image_too_large", thumbnail, path)

    def test_detection(self):
        self.assertEqual(identify(b"%PDF-1.7", "wrong.jpg").format, "pdf")
        self.assertEqual(identify(b"hello", "x.markdown").evidence, "extension")
        self.assertEqual(identify(b"hello", "x").format, "unknown")
        self.assertEqual(identify(bytes.fromhex("d0cf11e0a1b11ae1"), "x.doc").format, "doc")
        for member, format in [("word/document.xml", "docx"), ("xl/workbook.xml", "xlsx"), ("ppt/presentation.xml", "pptx")]:
            out = BytesIO()
            with zipfile.ZipFile(out, "w") as z:
                z.writestr("[Content_Types].xml", "")
                z.writestr(member, "")
            self.assertEqual(identify(out.getvalue()).format, format)

    def test_registry(self):
        self.assertEqual(default_registry().formats(), ('bmp', 'csv', 'doc', 'docx', 'dot', 'eml', 'gif', 'html', 'jpeg', 'js', 'json', 'log', 'md', 'mmd', 'msg', 'odp', 'ods', 'odt', 'pdf', 'png', 'ppt', 'pptx', 'py', 'rtf', 'sh', 'sql', 'svg', 'tex', 'tiff', 'tsv', 'txt', 'webp', 'xls', 'xlsx', 'xml', 'yaml'))
        registry = Registry()
        adapter = default_registry().get("pdf")
        registry.register("pdf", adapter)
        self.assert_error("duplicate_or_invalid_format", registry.register, "pdf", adapter)
        self.assert_error("unsupported_format", registry.get, "docx")
        self.assertEqual(thumbnail(self.pdf(), registry=registry).format, "pdf")


if __name__ == "__main__":
    unittest.main()
