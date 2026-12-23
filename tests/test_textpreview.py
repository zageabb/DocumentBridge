"""Synthetic fixtures for offline content thumbnails."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageChops
from documentbridge import DocumentError, thumbnail, detect
from documentbridge.textpreview import (MAX_PREFIX, Block, blocks_for, decode_prefix,
                                        html_blocks, markdown_blocks)


class TextPreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def preview(self, name, content, **kwargs):
        path = self.root / name
        data = content.encode("utf-8") if isinstance(content, str) else content
        path.write_bytes(data)
        result = thumbnail(path, **kwargs)
        self.assertEqual(path.read_bytes(), data)
        self.assertEqual(result.fidelity, "content_preview")
        self.assertEqual(result.page, 1)
        with Image.open(BytesIO(result.png)) as im:
            self.assertEqual(im.size, (result.width, result.height))
            self.assertEqual(im.format, "PNG")
        return result

    def test_formats_and_aliases(self):
        for ext, fmt in [("md","md"),("markdown","md"),("html","html"),("htm","html"),
                         ("txt","txt"),("log","log"),("csv","csv"),("tsv","tsv"),
                         ("json","json"),("xml","xml"),("yaml","yaml"),("yml","yaml"),
                         ("py","py"),("js","js"),("sql","sql"),("sh","sh"),("tex","tex")]:
            with self.subTest(ext=ext):
                result = self.preview("test."+ext, "Example content", width=400)
                self.assertEqual(result.format, fmt)
                self.assertEqual(result.width, 400)

    def test_markdown_structure(self):
        blocks = list(markdown_blocks("# Title\n## Subheading\n- Item\n> Note\n\n**Bold**\n[Link](https://example.invalid)"))
        self.assertEqual(blocks[:4], [Block("h1","Title"),Block("h2","Subheading"),
                                      Block("body","• Item"),Block("quote","Note")])
        self.assertEqual(blocks[-2:], [Block("body","Bold"),Block("body","Link")])

    def test_markdown_fence(self):
        self.assertEqual(list(markdown_blocks("```python\n# not a heading\n```\n# heading")),
                         [Block("code","# not a heading"),Block("h1","heading")])

    def test_html_structure(self):
        self.assertEqual(html_blocks("<h1>Title</h1><p>Text &amp; <b>more</b></p><ul><li>Item</li></ul>"),
                         [Block("h1","Title"),Block("body","Text & more"),Block("body","• Item")])

    def test_html_no_active_content_or_external_fetch(self):
        clean = self.preview("clean.html", "<h1>Title</h1><p>Readable text</p>")
        hostile = self.preview("hostile.html", '<head><style>@import "https://example.invalid";</style></head>'
            '<h1 onclick="alert(1)">Title</h1><script>hidden script</script>'
            '<img src="file:///etc/passwd"><iframe src="https://example.invalid">secret</iframe>'
            '<object data="file:///etc/passwd">hidden</object><p>Readable text</p>')
        self.assertEqual(clean.png, hostile.png)

    def test_xml_yaml_literal(self):
        xml = '<!DOCTYPE x [<!ENTITY x SYSTEM "file:///etc/passwd">]><x>&x;</x>'
        yaml = "!!python/object/apply:os.system ['unsafe']"
        for ext, text in [("xml",xml),("yaml",yaml)]:
            self.assertEqual(list(blocks_for(text, ext)), [Block("code",text)])
            self.preview("literal."+ext, text)

    def test_json_pretty_print_and_invalid_source(self):
        self.assertEqual(list(blocks_for('{"x":1}',"json")),
                         [Block("code","{"),Block("code",'  "x": 1'),Block("code","}")])
        self.assertEqual(list(blocks_for("{invalid","json")), [Block("code","{invalid")])

    def test_csv_tsv_bounds_and_quoted_values(self):
        for fmt, sep in [("csv",","),("tsv","\t")]:
            rows = sep.join(['"a'+sep+'b"','=1+1',*map(str,range(12))])+"\n"+"row\n"*30
            result = list(blocks_for(rows,fmt))
            self.assertEqual(len(result),18)
            self.assertEqual(result[0].text,sep.join(["a","b"])+" | =1+1 | 0 | 1 | 2 | 3 | 4 | 5")
            self.preview("table."+fmt, rows)

    def test_utf8_bom_and_utf16(self):
        for data in ["Café".encode("utf-8-sig"),"Café".encode("utf-16")]:
            self.assertEqual(decode_prefix(data),"Café")
            self.preview("unicode.txt",data)

    def test_invalid_bytes_and_controls(self):
        for data in [b"\xff\xff",b"binary\0data",b"bad\x03"]:
            with self.assertRaises(DocumentError) as caught:
                self.preview("invalid.txt",data)
            self.assertEqual(caught.exception.code,"invalid_document")

    def test_prefix_split_multibyte(self):
        value = b"a"*(MAX_PREFIX-1)+"€".encode()
        self.assertEqual(decode_prefix(value),"a"*(MAX_PREFIX-1))

    def test_first_page_only(self):
        start = "First page content\n"*100
        self.assertEqual(self.preview("one.txt",start+"later one").png,
                         self.preview("two.txt",start+"later two").png)

    def test_long_line_and_dimensions(self):
        result = self.preview("long.txt","W"*MAX_PREFIX,width=2048)
        self.assertEqual((result.width,result.height),(850,1100))
        self.assertLess(len(result.png), 1024*1024)

    def test_image_has_content_and_heading_style(self):
        a = self.preview("title.md","# Title",width=850)
        b = self.preview("plain.txt","Title",width=850)
        with Image.open(BytesIO(a.png)) as image:
            self.assertIsNotNone(ImageChops.difference(image,Image.new("RGB",image.size,"white")).getbbox())
        self.assertNotEqual(a.png,b.png)

    def test_output_nonoverwrite(self):
        target = self.root / "out.png"
        self.preview("text.txt","hello",output=target)
        old = target.read_bytes()
        with self.assertRaises(DocumentError) as caught:
            self.preview("text.txt","changed",output=target)
        self.assertEqual(caught.exception.code,"output_exists")
        self.assertEqual(target.read_bytes(),old)
