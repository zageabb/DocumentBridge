"""Synthetic package, mail, BIFF and legacy converter boundary tests."""
from io import BytesIO
from pathlib import Path
import importlib.util
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image
from documentbridge import DocumentError, detect, thumbnail, identify
from documentbridge.core import OLE_SIGNATURE, ODF_MIMES
from documentbridge.extended import (odf_blocks, rtf_text, eml_blocks, xls_blocks,
                                     msg_blocks, converter_text, MAX_EXTENDED)
from documentbridge.textpreview import Block, MAX_PREFIX

NS='xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"'


def package(fmt,body,extra=None):
    out=BytesIO()
    mime=next(m for m,k in ODF_MIMES.items() if k==fmt)
    with zipfile.ZipFile(out,"w") as z:
        z.writestr("mimetype",mime)
        z.writestr("content.xml",f"<office:document-content {NS}><office:body>{body}</office:body></office:document-content>")
        if extra:
            z.writestr(*extra)
    return out.getvalue()


def biff():
    def rec(n,p):
        return struct.pack("<HH",n,len(p))+p
    return (rec(0x0009,struct.pack("<HH",2,0x10))+
            rec(0x0004,struct.pack("<HH",0,0)+b"\0\0\0\x05Hello")+
            rec(0x0002,struct.pack("<HH",0,1)+b"\0\0\0"+struct.pack("<H",0))+
            rec(0x000A,b""))


def msg_fixture():
    """Minimal CFB v3 with three regular streams and no private data."""
    free=0xffffffff; end=0xfffffffe; fatsect=0xfffffffd
    header=bytearray(512)
    header[:8]=OLE_SIGNATURE
    struct.pack_into("<HHHHH",header,24,0x3e,3,0xfffe,9,6)
    struct.pack_into("<IIIIIIIII",header,40,0,1,0,0,4096,end,0,end,0)
    struct.pack_into("<109I",header,76,1,*([free]*108))
    def entry(name,kind,child=free,right=free,start=end,size=0):
        raw=bytearray(128); n=(name+"\0").encode("utf-16-le")
        raw[:len(n)]=n
        struct.pack_into("<HBBIII",raw,64,len(n),kind,1,free,right,child)
        struct.pack_into("<IQ",raw,116,start,size)
        return raw
    directory=(entry("Root Entry",5,child=1)+
               entry("__properties_version1.0",2,right=2,start=2,size=4096)+
               entry("__substg1.0_0037001F",2,right=3,start=10,size=4096)+
               entry("__substg1.0_1000001F",2,start=18,size=4096))
    fat=[end,fatsect]+[free]*126
    for start in (2,10,18):
        for i in range(start,start+7):
            fat[i]=i+1
        fat[start+7]=end
    streams=[b"", "Synthetic subject".encode("utf-16-le"),"Synthetic body".encode("utf-16-le")]
    return bytes(header)+directory+struct.pack("<128I",*fat)+b"".join(s.ljust(4096,b"\0") for s in streams)


class ExtendedTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def error(self,code,fn,*args):
        with self.assertRaises(DocumentError) as caught:
            fn(*args)
        self.assertEqual(caught.exception.code,code)

    def preview(self,name,data,fmt):
        p=self.root/name; p.write_bytes(data)
        result=thumbnail(p,width=400)
        self.assertEqual(result.format,fmt)
        self.assertEqual(result.fidelity,"content_preview")
        self.assertEqual(result.page,1)
        self.assertEqual(p.read_bytes(),data)
        with Image.open(BytesIO(result.png)) as im:
            self.assertEqual(im.size,(result.width,result.height)); im.verify()
        return result

    def test_odt_detection_content_and_render(self):
        data=package("odt",'<office:text><text:h>Title</text:h><text:p>Text <text:span>bold</text:span> tail</text:p></office:text>')
        self.assertEqual(identify(data,"unknown").format,"odt")
        self.assertEqual(list(odf_blocks(data,"odt")),[Block("h2","Title"),Block("body","Text bold tail")])
        self.preview("x.bin",data,"odt")

    def test_ods_repeated_rows_and_values(self):
        data=package("ods",'<office:spreadsheet><table:table table:name="First"><table:table-row table:number-rows-repeated="100000"><table:table-cell office:value="0" table:number-columns-repeated="100000"/></table:table-row></table:table><table:table table:name="Second"/></office:spreadsheet>')
        blocks=odf_blocks(data,"ods")
        self.assertEqual(len(blocks),19)
        self.assertEqual(blocks[0],Block("h2","First"))
        self.assertEqual(blocks[1].text," | ".join(["0"]*8))
        self.preview("x.ods",data,"ods")

    def test_odp_first_slide(self):
        data=package("odp",'<office:presentation><draw:page><draw:frame><draw:text-box><text:p>First</text:p></draw:text-box></draw:frame></draw:page><draw:page><text:p>Second</text:p></draw:page></office:presentation>')
        self.assertEqual(list(odf_blocks(data,"odp")),[Block("body","First")])
        self.preview("x.odp",data,"odp")

    def test_odf_rejects_declarations_and_traversal(self):
        data=package("odt","<office:text/>",("extra.xml",'<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x/>'))
        self.error("invalid_document",odf_blocks,data,"odt")
        data=package("odt","<office:text/>",("../outside","bad"))
        self.error("invalid_document",odf_blocks,data,"odt")

    def test_odf_mime_mismatch(self):
        self.error("invalid_document",odf_blocks,package("odt","<office:text/>"),"ods")

    def test_rtf_text_first_page(self):
        data=br"{\rtf1\ansi{\fonttbl{\f0 Arial;}}Hello \b World\b0\par Caf\'e9 \u8364?\page later}"
        self.assertEqual(rtf_text(data),"Hello World\nCafé €")
        self.preview("x.unknown",data,"rtf")

    def test_rtf_ignores_embedded(self):
        data=br"{\rtf1 Before{\object secret}{\pict secret}{\*\unknown secret} after}"
        self.assertEqual(rtf_text(data),"Before after")
        self.error("invalid_document",rtf_text,br"{\rtf1 incomplete")
        self.error("unsupported_encoding",rtf_text,br"{\rtf1\ansicpg932 text}")

    def test_eml_plain_and_headers(self):
        data=b"From: example@example.invalid\r\nTo: test@example.invalid\r\nSubject: Synthetic\r\n\r\nA message"
        blocks=eml_blocks(data)
        self.assertEqual(blocks[0],Block("h2","Synthetic"))
        self.assertIn(Block("body","A message"),blocks)
        self.preview("x.eml",data,"eml")

    def test_eml_html_ignores_active_content(self):
        data=b"Subject: Test\r\nMIME-Version: 1.0\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<p>Visible</p><script>secret</script><img src='file:///etc/passwd'>"
        blocks=eml_blocks(data)
        self.assertIn(Block("body","Visible"),blocks)
        self.assertNotIn("secret",repr(blocks))
        self.preview("x.eml",data,"eml")

    def test_eml_ignores_attachment(self):
        data=(b"Subject: Test\r\nMIME-Version: 1.0\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n"
              b"--x\r\nContent-Type: text/plain\r\n\r\nVisible\r\n--x\r\nContent-Type: text/plain\r\n"
              b"Content-Disposition: attachment; filename=hidden.txt\r\n\r\nsecret\r\n--x--\r\n")
        self.assertNotIn("secret",repr(eml_blocks(data)))

    def test_xls_real_biff(self):
        self.assertIn(Block("cells","Hello | 0.0"),xls_blocks(biff()))
        self.preview("x.xls",biff(),"xls")

    def test_compound_suffix_hint(self):
        for f in ("xls","doc","ppt","msg"):
            self.assertEqual(identify(OLE_SIGNATURE,"x."+f).format,f)
            self.assertEqual(identify(OLE_SIGNATURE,"x."+f).evidence,"extension")
        self.assertEqual(identify(OLE_SIGNATURE,"x.unknown").format,"ole")

    def test_msg_real_compound(self):
        if importlib.util.find_spec("olefile") is None:
            self.skipTest("olefile not installed in development environment; required in CI")
        data=msg_fixture()
        self.assertIn(Block("h2","Synthetic subject"),msg_blocks(data))
        self.assertIn(Block("body","Synthetic body"),msg_blocks(data))
        self.preview("x.msg",data,"msg")

    def test_msg_invalid_and_missing_dependency(self):
        self.error("invalid_document",msg_blocks,b"bad")
        with patch.dict(sys.modules,{"olefile":None}):
            self.error("dependency_unavailable",msg_blocks,OLE_SIGNATURE)

    def test_converter_missing_and_invalid(self):
        with patch("documentbridge.extended.shutil.which",return_value=None):
            self.error("dependency_unavailable",converter_text,OLE_SIGNATURE,"doc")
            self.error("dependency_unavailable",converter_text,OLE_SIGNATURE,"ppt")
        self.error("invalid_document",converter_text,b"bad","doc")

    def test_converter_process_boundary(self):
        real_popen=subprocess.Popen
        for fmt,program in (("doc","antiword"),("ppt","catppt")):
            def simulate(cmd,**kwargs):
                self.assertEqual(Path(cmd[0]).name,program)
                self.assertEqual(Path(cmd[-1]).read_bytes(),OLE_SIGNATURE)
                self.assertEqual(Path(kwargs["cwd"]).stat().st_mode & 0o777,0o700)
                self.assertNotIn("shell",kwargs)
                return real_popen([sys.executable,"-c","import sys;sys.stdout.write('First\\fSecond')"],**kwargs)
            with patch("documentbridge.extended.shutil.which",return_value="/usr/bin/"+program),patch("documentbridge.extended.subprocess.Popen",side_effect=simulate):
                self.assertEqual(converter_text(OLE_SIGNATURE,fmt),"First")
                self.preview("x."+fmt,OLE_SIGNATURE,fmt)

    def test_converter_prefix_limit(self):
        real_popen=subprocess.Popen
        def simulate(cmd,**kwargs):
            return real_popen([sys.executable,"-c",f"print('x'*{MAX_PREFIX*2})"],**kwargs)
        with patch("documentbridge.extended.shutil.which",return_value="/usr/bin/antiword"),patch("documentbridge.extended.subprocess.Popen",side_effect=simulate):
            self.assertEqual(len(converter_text(OLE_SIGNATURE,"doc")),MAX_PREFIX)

    def test_extended_size(self):
        p=self.root/"large.eml"; p.write_bytes(b"X"*(MAX_EXTENDED+1))
        self.error("input_too_large",thumbnail,p)
