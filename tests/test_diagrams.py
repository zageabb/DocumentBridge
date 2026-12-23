"""Synthetic diagram fixtures; no external content or network."""
from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from documentbridge import DocumentError, detect, thumbnail
from documentbridge.diagrams import (DotParser, MAX_DIAGRAM, MAX_NODES,
                                      mermaid_graph, safe_svg)

SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"><rect width="100" height="50" fill="#ff0000"/></svg>'


class DiagramTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)

    def path(self,name,data):
        p=self.root/name
        p.write_bytes(data.encode() if isinstance(data,str) else data)
        return p

    def error(self,code,fn,*args):
        with self.assertRaises(DocumentError) as caught:
            fn(*args)
        self.assertEqual(caught.exception.code,code)

    def preview(self,name,data,width=400):
        p=self.path(name,data)
        old=p.read_bytes()
        r=thumbnail(p,width=width)
        self.assertEqual(p.read_bytes(),old)
        self.assertEqual(r.fidelity,"content_preview")
        self.assertEqual(r.page,1)
        self.assertLessEqual(r.width,width)
        self.assertLessEqual(r.height,2048)
        with Image.open(BytesIO(r.png)) as im:
            self.assertEqual(im.size,(r.width,r.height))
            im.verify()
        return r

    def test_svg_color_and_aspect(self):
        r=self.preview("x.svg",SVG)
        self.assertEqual((r.width,r.height),(400,200))
        with Image.open(BytesIO(r.png)) as im:
            self.assertEqual(im.getpixel((200,100)),(255,0,0))

    def test_svg_viewbox(self):
        r=self.preview("x.svg",'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 50 100"><circle cx="25" cy="25" r="20" fill="blue"/></svg>')
        self.assertEqual((r.width,r.height),(400,800))

    def test_svg_active_content(self):
        for payload in ['<script>alert(1)</script>','<image href="file:///etc/passwd"/>',
                        '<use href="https://example.invalid/a.svg"/>','<style>rect{fill:red}</style>',
                        '<rect width="10" height="10" fill="url(https://example.invalid)"/>',
                        '<rect onclick="alert(1)"/>','<foreignObject/>']:
            with self.subTest(payload=payload):
                self.error("unsupported_diagram",safe_svg,SVG.replace("</svg>",payload+"</svg>").encode())

    def test_svg_declarations_and_malformed(self):
        self.error("unsupported_diagram",safe_svg,('<!DOCTYPE svg [<!ENTITY e SYSTEM "file:///etc/passwd">]>'+SVG).encode())
        self.error("unsupported_diagram",safe_svg,('<?xml-stylesheet href="file:///etc/passwd"?>'+SVG).encode())
        self.error("invalid_document",safe_svg,b"<svg")
        self.error("invalid_dimensions",safe_svg,SVG.replace('width="100"','width="0"').encode())

    def test_svg_depth_bound(self):
        nested=SVG.replace("</svg>","<g>"*26+"</g>"*26+"</svg>")
        self.error("diagram_too_large",safe_svg,nested.encode())

    def test_svg_attribute_bound(self):
        self.error("unsupported_diagram",safe_svg,SVG.replace('width="100"','width="1e999"').encode())

    def test_dot_render(self):
        r=self.preview("x.dot",'digraph Example { rankdir=LR; a [label="Start", shape=ellipse]; a -> b [label="Go"]; b [label="End"]; }')
        self.assertEqual(r.format,"dot")
        self.assertGreater(r.width,r.height)

    def test_dot_undirected_and_aliases(self):
        for ext in ("gv","graphviz"):
            p=self.path("x."+ext,"graph { a -- b; }")
            self.assertEqual(detect(p).format,"dot")
            self.preview("x."+ext,"graph { a -- b; }")

    def test_dot_no_file_attributes(self):
        for text in ['digraph { a [image="/etc/passwd"]; }',
                     'digraph { a [label=<TABLE><TR><TD><IMG SRC="/etc/passwd"/></TD></TR></TABLE>]; }',
                     'digraph { a [URL="https://example.invalid"]; }',
                     'digraph { a [shape=evil]; }',
                     'digraph { a -> b -> c; }']:
            self.error("unsupported_diagram",lambda: DotParser(text).parse())

    def test_dot_rebuild(self):
        g=DotParser('digraph { key [label="A label",shape=diamond]; key -> other; }').parse()
        text=g.dot().decode()
        self.assertNotIn("key",text)
        self.assertIn('n0 [label="A label",shape=diamond]',text)
        self.assertIn("n0 -> n1",text)

    def test_mermaid_render_and_alias(self):
        r=self.preview("x.mermaid","flowchart TD\n A[Start] --> B{Check}\n B -->|Yes| C(Done)")
        self.assertEqual(r.format,"mmd")
        self.assertGreater(r.height,r.width)

    def test_mermaid_labels_and_shapes(self):
        g=mermaid_graph("graph LR\n A[Start] -->|ok| B{Check}\n B --> C(Done)")
        self.assertEqual(g.nodes,{"A":("Start","box"),"B":("Check","diamond"),"C":("Done","ellipse")})
        self.assertEqual(g.edges,[("A","B","ok"),("B","C","")])

    def test_mermaid_unsupported(self):
        for value in ["sequenceDiagram\n A->>B: Hi","flowchart TD\n A --> B --> C",
                      "flowchart TD\n click A \"https://example.invalid\"","flowchart TD\n subgraph Box"]:
            self.error("unsupported_diagram",mermaid_graph,value)

    def test_graph_limits(self):
        text="digraph { "+";".join("n"+str(i) for i in range(MAX_NODES+1))+"}"
        self.error("diagram_too_large",DotParser(text).parse)
        p=self.path("big.dot",b"a"*(MAX_DIAGRAM+1))
        self.error("diagram_too_large",thumbnail,p)

    def test_missing_dependency_and_timeout(self):
        p=self.path("a.dot","digraph { a -> b; }")
        with patch("documentbridge.diagrams.shutil.which",return_value=None):
            self.error("dependency_unavailable",thumbnail,p)
        with patch("documentbridge.diagrams.shutil.which",return_value="/usr/bin/dot"), \
             patch("documentbridge.diagrams.subprocess.run",side_effect=subprocess.TimeoutExpired("dot",10)):
            self.error("render_timeout",thumbnail,p)

    def test_rejected_before_subprocess(self):
        p=self.path("a.dot",'digraph { a [image="/etc/passwd"]; }')
        with patch("documentbridge.diagrams.subprocess.run") as run:
            self.error("unsupported_diagram",thumbnail,p)
            run.assert_not_called()
