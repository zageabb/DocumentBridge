from io import BytesIO
from pathlib import Path
import tempfile
import unittest
import zipfile

from docx import Document
from docx.shared import Inches
from openpyxl import Workbook
from openpyxl.styles import PatternFill
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor
from pptx.util import Inches as SlideInches

from documentbridge import DocumentError, detect, thumbnail
from documentbridge.office import MAX_MEMBER


class OfficeTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)

    def render(self, path, width=600):
        before = path.read_bytes()
        result = thumbnail(path, width=width)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(result.fidelity, "content_preview")
        self.assertEqual(result.page, 1)
        self.assertLessEqual(result.width, width)
        with Image.open(BytesIO(result.png)) as image:
            self.assertEqual(image.size, (result.width, result.height))
            self.assertEqual(image.format, "PNG")
            image.load()
        return result

    def error(self, code, path):
        with self.assertRaises(DocumentError) as e:
            thumbnail(path)
        self.assertEqual(e.exception.code, code)

    def make_word(self, name, second, table=True):
        doc = Document()
        doc.add_heading("First page report", 0)
        doc.add_paragraph("This is the first page.")
        if table:
            t = doc.add_table(rows=1, cols=2)
            t.cell(0, 0).text = "Quantity"
            t.cell(0, 1).text = "42"
        doc.add_page_break()
        doc.add_paragraph(second)
        path = self.root / name
        doc.save(path)
        return path

    def test_word_first_page_and_table(self):
        a = self.render(self.make_word("a.docx", "Second page"))
        b = self.render(self.make_word("b.docx", "Totally different page"))
        self.assertEqual(a.png, b.png)
        self.assertNotEqual(a.png, self.render(self.make_word("c.docx", "Second", False)).png)
        with Image.open(BytesIO(a.png)) as im:
            self.assertGreater(im.height, im.width)
            self.assertGreater(len(im.getcolors(1_000_000)), 1)

    def test_word_inline_page_break(self):
        from docx.enum.text import WD_BREAK
        outputs = []
        for suffix in ("red", "blue"):
            doc = Document()
            para = doc.add_paragraph("Same first page")
            run = para.add_run()
            run.add_break(WD_BREAK.PAGE)
            run.add_text(suffix)
            path = self.root / (suffix + ".docx")
            doc.save(path)
            outputs.append(self.render(path).png)
        self.assertEqual(*outputs)

    def test_word_picture(self):
        pic = BytesIO()
        Image.new("RGB", (150, 80), "red").save(pic, format="PNG")
        pic.seek(0)
        doc = Document()
        doc.add_picture(pic, width=Inches(2))
        path = self.root / "picture.docx"
        doc.save(path)
        result = self.render(path)
        with Image.open(BytesIO(result.png)) as im:
            self.assertTrue(any(r > 220 and g < 30 and b < 30 for r,g,b in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())))

    def make_sheet(self, name, second, first_value="First"):
        book = Workbook()
        first = book.active
        first.title = "First sheet"
        first["A1"] = first_value
        first["B2"] = 5
        first["A1"].fill = PatternFill("solid", fgColor="FFFF0000")
        book.create_sheet("Second")["A1"] = second
        path = self.root / name
        book.save(path)
        book.close()
        return path

    def test_xlsx_first_sheet(self):
        a = self.render(self.make_sheet("a.xlsx", "First"))
        b = self.render(self.make_sheet("b.xlsx", "Different"))
        self.assertEqual(a.png, b.png)
        self.assertNotEqual(a.png, self.render(self.make_sheet("c.xlsx", "", "Changed")).png)
        with Image.open(BytesIO(a.png)) as im:
            self.assertTrue(any(r > 240 and g < 30 and b < 30 for r,g,b in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())))

    def test_xlsx_hidden_sheet_and_formula(self):
        book = Workbook()
        book.active.title = "Hidden"
        book.active.sheet_state = "hidden"
        visible = book.create_sheet("Visible")
        visible["A1"] = "=1+2"
        path = self.root / "formula.xlsx"
        book.save(path)
        book.close()
        a = self.render(path)
        visible["A1"] = None
        plain = self.root / "plain.xlsx"
        book.save(plain)
        self.assertEqual(a.png, self.render(plain).png)

    def test_xlsx_large_range_is_bounded(self):
        book = Workbook()
        book.active["A1"] = "Start"
        book.active["XFD1048576"] = "Outside preview"
        path = self.root / "large.xlsx"
        book.save(path)
        self.render(path)

    def make_slide(self, name, second_color):
        deck = Presentation()
        deck.slide_width = SlideInches(10)
        deck.slide_height = SlideInches(5)
        for rgb in ((255,0,0), second_color):
            slide = deck.slides.add_slide(deck.slide_layouts[6])
            shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, SlideInches(1),
                                            SlideInches(1), SlideInches(3), SlideInches(2))
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor(*rgb)
            shape.text = "Slide content"
        path = self.root / name
        deck.save(path)
        return path

    def test_pptx_first_slide_geometry(self):
        a = self.render(self.make_slide("one.pptx", (0,0,255)))
        b = self.render(self.make_slide("two.pptx", (0,255,0)))
        self.assertEqual(a.png, b.png)
        self.assertEqual((a.width, a.height), (600, 300))
        with Image.open(BytesIO(a.png)) as im:
            self.assertEqual(im.getpixel((80, 80)), (255, 0, 0))
            self.assertEqual(im.getpixel((550, 250)), (255, 255, 255))

    def test_pptx_picture(self):
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        img = BytesIO()
        Image.new("RGB", (40,40), "blue").save(img, format="PNG")
        img.seek(0)
        slide.shapes.add_picture(img, SlideInches(1), SlideInches(1))
        path = self.root / "pic.pptx"
        deck.save(path)
        result = self.render(path)
        with Image.open(BytesIO(result.png)) as im:
            self.assertTrue(any(b > 220 and r < 30 and g < 30 for r,g,b in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())))

    def test_empty_presentation(self):
        path = self.root / "empty.pptx"
        Presentation().save(path)
        self.error("empty_document", path)

    def test_bad_office_packages(self):
        for name in ("invalid.docx", "invalid.xlsx", "invalid.pptx"):
            path = self.root / name
            path.write_text("Invalid")
            self.error("invalid_document", path)

    def test_oversize_member(self):
        path = self.root / "big.docx"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr("word/document.xml", b" " * (MAX_MEMBER+1))
        self.error("container_too_large", path)

    def test_refuse_xml_declaration(self):
        path = self.root / "entity.docx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr("word/document.xml", '<!DOCTYPE a [<!ENTITY q "test">]><a>&q;</a>')
        self.error("invalid_document", path)

    def test_unsafe_member_name(self):
        path = self.root / "unsafe.xlsx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr("xl/workbook.xml", "<a/>")
            z.writestr("../outside.xml", "<a/>")
        self.error("invalid_document", path)

    def test_detection_uses_content(self):
        path = self.make_sheet("wrong.bin", "other")
        self.assertEqual(detect(path).format, "xlsx")
        self.assertEqual(self.render(path).format, "xlsx")


if __name__ == "__main__":
    unittest.main()
