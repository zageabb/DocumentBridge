"""Restricted SVG and graph previews. Never pass source DOT to an executable."""
from io import BytesIO
import math
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

from PIL import Image
from .core import DocumentError, MAX_EDGE, MAX_PIXELS, Thumbnail

MAX_DIAGRAM = 128 * 1024
MAX_NODES = 64
MAX_EDGES = 128
NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
SVG_TAGS = {"svg", "g", "rect", "circle", "ellipse", "line", "polyline",
            "polygon", "path", "text", "tspan", "title", "desc"}
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
NUMERIC = {"x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "rx", "ry",
           "r", "width", "height", "stroke-width", "opacity", "fill-opacity",
           "stroke-opacity", "font-size", "dx", "dy"}
COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?|[a-zA-Z]{1,24}")
ENUMS = {"text-anchor": {"start", "middle", "end"},
         "font-family": {"serif", "sans-serif", "monospace"},
         "font-weight": {"normal", "bold"},
         "stroke-linecap": {"butt", "round", "square"},
         "stroke-linejoin": {"miter", "round", "bevel"},
         "fill-rule": {"nonzero", "evenodd"}}


def numbers(value):
    return all(math.isfinite(float(x)) and abs(float(x)) <= 100000
               for x in re.findall(NUMBER, value))


def svg_attribute(key, value):
    if key in NUMERIC:
        return re.fullmatch(NUMBER + r"(?:px)?", value) and numbers(value)
    if key in {"fill", "stroke"}:
        return COLOR.fullmatch(value)
    if key in ENUMS:
        return value in ENUMS[key]
    if key in {"viewBox", "points", "stroke-dasharray"}:
        return re.fullmatch(r"[0-9eE+.,\s-]+", value) and numbers(value)
    if key == "d":
        return re.fullmatch(r"[MmZzLlHhVvCcSsQqTtAa0-9eE+.,\s-]+", value) and numbers(value)
    if key == "transform":
        return re.fullmatch(r"(?:(?:matrix|translate|scale|rotate|skewX|skewY)\s*\([0-9eE+.,\s-]+\)\s*)+", value) and numbers(value)
    return False


def safe_svg(data):
    # No DTD, entity declarations, stylesheet processing instructions or external references.
    try:
        source = data.decode("utf-8-sig")
        if "\0" in source or re.search(r"<!\s*(?:DOCTYPE|ENTITY)|<\?(?!xml\s)", source, re.I):
            raise DocumentError("unsupported_diagram")
        root = ET.fromstring(source)
    except (UnicodeError, ET.ParseError):
        raise DocumentError("invalid_document") from None
    if root.tag != "{" + NS + "}svg":
        raise DocumentError("invalid_document")
    count = 0
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        count += 1
        if count > 512 or depth > 24:
            raise DocumentError("diagram_too_large")
        if not node.tag.startswith("{" + NS + "}") or node.tag.split("}",1)[1] not in SVG_TAGS:
            raise DocumentError("unsupported_diagram")
        for key, value in node.attrib.items():
            if len(value) > 8192 or not svg_attribute(key, value):
                raise DocumentError("unsupported_diagram")
        stack.extend((child, depth+1) for child in node)
    # Require explicit positive dimensions or a valid viewBox.
    dims = []
    for key in ("width", "height"):
        val = root.get(key)
        if val is not None:
            dims.append(float(val.removesuffix("px")))
        else:
            dims.append(None)
    if root.get("viewBox"):
        try:
            box = [float(v) for v in re.split(r"[,\s]+", root.get("viewBox").strip())]
            if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
                raise ValueError()
            dims = [box[2+i] if d is None else d for i,d in enumerate(dims)]
        except ValueError:
            raise DocumentError("invalid_dimensions") from None
    if any(d is None or not 0 < d <= 100000 for d in dims):
        raise DocumentError("invalid_dimensions")
    root.set("width", str(dims[0]))
    root.set("height", str(dims[1]))
    return ET.tostring(root, encoding="utf-8")


def svg_preview(data, width):
    import pymupdf
    safe = safe_svg(data)
    try:
        with pymupdf.open(stream=safe, filetype="svg") as doc:
            page = doc[0]
            w, h = page.rect.width, page.rect.height
            if not all(math.isfinite(v) and 0 < v <= 100000 for v in (w,h)):
                raise DocumentError("invalid_dimensions")
            scale = min(width/w, MAX_EDGE/h)
            if min(w,h)*scale < 1:
                raise DocumentError("invalid_dimensions")
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale), alpha=False)
            return png_preview(pix.tobytes("png"), "svg", width)
    except DocumentError:
        raise
    except (ValueError, RuntimeError, OSError, OverflowError, IndexError):
        raise DocumentError("invalid_document") from None


class Graph:
    def __init__(self, directed=True, direction="TB"):
        self.directed = directed
        self.direction = direction
        self.nodes = {}
        self.edges = []

    def node(self, name, label=None, shape=None):
        if name not in self.nodes:
            if len(self.nodes) >= MAX_NODES:
                raise DocumentError("diagram_too_large")
            self.nodes[name] = (name, "box")
        old_label, old_shape = self.nodes[name]
        self.nodes[name] = (old_label if label is None else label,
                            old_shape if shape is None else shape)

    def edge(self, a, b, label=""):
        self.node(a)
        self.node(b)
        if len(self.edges) >= MAX_EDGES:
            raise DocumentError("diagram_too_large")
        self.edges.append((a,b,label))

    def dot(self):
        if not self.nodes:
            raise DocumentError("empty_document")
        # Generated identifiers and quoted plain labels only; ignore source attributes.
        ids = {name: f"n{i}" for i,name in enumerate(self.nodes)}
        def q(text):
            if len(text) > 160 or any(ord(c)<32 for c in text):
                raise DocumentError("unsupported_diagram")
            return '"' + text.replace("\\","\\\\").replace('"','\\"') + '"'
        op = "->" if self.directed else "--"
        lines = ["digraph {" if self.directed else "graph {",
                 f"rankdir={self.direction};",
                 'node [fontname="sans-serif", style="filled", fillcolor="#e8eff6", color="#576b80"];',
                 'edge [fontname="sans-serif", color="#576b80"];']
        for name,(label,shape) in self.nodes.items():
            lines.append(f"{ids[name]} [label={q(label)},shape={shape}];")
        for a,b,label in self.edges:
            lines.append(f"{ids[a]} {op} {ids[b]} [label={q(label)}];")
        return "\n".join(lines+["}"]).encode()


ID = r"[A-Za-z_][A-Za-z0-9_]{0,63}|[0-9]{1,16}"
SHAPES = {"box","ellipse","diamond","circle","plaintext","oval"}


class DotParser:
    token = re.compile(r'\s+|//[^\n]*|/\*[\s\S]*?\*/|"(?:[^"\\\r\n]|\\["\\])*"|->|--|[{}\[\]=;,]|'+ID)

    def __init__(self, text):
        self.tokens = []
        pos = 0
        while pos < len(text):
            m = self.token.match(text,pos)
            if not m:
                raise DocumentError("unsupported_diagram")
            t = m[0]
            pos = m.end()
            if not (t.isspace() or t.startswith(("//","/*"))):
                self.tokens.append(t)
            if len(self.tokens)>4096:
                raise DocumentError("diagram_too_large")
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos<len(self.tokens) else None

    def take(self, expected=None):
        t = self.peek()
        if t is None or (expected is not None and t!=expected):
            raise DocumentError("unsupported_diagram")
        self.pos += 1
        return t

    def identifier(self):
        t = self.take()
        if not re.fullmatch(ID,t) or t.lower() in {"graph","digraph","node","edge","subgraph","strict"}:
            raise DocumentError("unsupported_diagram")
        return t

    def attrs(self, permitted):
        values = {}
        if self.peek() != "[":
            return values
        self.take("[")
        while self.peek() != "]":
            key = self.identifier()
            if key not in permitted or key in values:
                raise DocumentError("unsupported_diagram")
            self.take("=")
            val = self.take()
            if val.startswith('"'):
                val = re.sub(r'\\(["\\])', r'\1', val[1:-1])
            elif not re.fullmatch(ID,val):
                raise DocumentError("unsupported_diagram")
            values[key] = val
            if self.peek() in {",",";"}:
                self.take()
        self.take("]")
        return values

    def parse(self):
        kind = self.take()
        if kind not in {"graph","digraph"}:
            raise DocumentError("unsupported_diagram")
        g = Graph(kind=="digraph")
        if self.peek() != "{":
            self.identifier()
        self.take("{")
        while self.peek() != "}":
            if self.peek() in {",",";"}:
                self.take()
                continue
            a = self.identifier()
            if a=="rankdir" and self.peek()=="=":
                self.take("=")
                direction = self.identifier()
                if direction not in {"TB","BT","LR","RL"}:
                    raise DocumentError("unsupported_diagram")
                g.direction=direction
            elif self.peek() in {"->","--"}:
                op = self.take()
                if (op=="->") != g.directed:
                    raise DocumentError("unsupported_diagram")
                b=self.identifier()
                attr=self.attrs({"label"})
                g.edge(a,b,attr.get("label",""))
            else:
                attr=self.attrs({"label","shape"})
                shape=attr.get("shape")
                if shape is not None and shape not in SHAPES:
                    raise DocumentError("unsupported_diagram")
                g.node(a,attr.get("label"),shape)
        self.take("}")
        if self.peek() is not None:
            raise DocumentError("unsupported_diagram")
        return g


MERMAID_NODE = re.compile(r"("+ID+r")(?:\[([^\[\]\r\n]+)\]|\(([^()\r\n]+)\)|\{([^{}\r\n]+)\})?")


def mermaid_graph(text):
    if any(line.lstrip().startswith("%%{") for line in text.splitlines()):
        raise DocumentError("unsupported_diagram")
    lines=[line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("%%")]
    if not lines:
        raise DocumentError("empty_document")
    header=re.fullmatch(r"(?:flowchart|graph)\s+(TD|TB|BT|LR|RL)",lines.pop(0))
    if not header:
        raise DocumentError("unsupported_diagram")
    g=Graph(direction="TB" if header[1]=="TD" else header[1])
    def node(raw):
        m=MERMAID_NODE.fullmatch(raw.strip())
        if not m:
            raise DocumentError("unsupported_diagram")
        shape,label=next(((s,v) for s,v in zip(("box","ellipse","diamond"),m.groups()[1:]) if v is not None),(None,None))
        g.node(m[1],label,shape)
        return m[1]
    for line in lines:
        parts=line.split("-->")
        if len(parts)==1:
            node(parts[0])
        elif len(parts)==2:
            a=node(parts[0])
            rest=parts[1].strip()
            label=""
            if rest.startswith("|"):
                match=re.fullmatch(r"\|([^|\r\n]+)\|\s*(.+)",rest)
                if not match:
                    raise DocumentError("unsupported_diagram")
                label,rest=match.groups()
            g.edge(a,node(rest),label)
        else:
            raise DocumentError("unsupported_diagram")
    return g


def png_preview(data, format, width):
    try:
        with Image.open(BytesIO(data), formats=["PNG"]) as src:
            if src.width*src.height > MAX_PIXELS:
                raise DocumentError("image_too_large")
            image=src.convert("RGB")
            image.thumbnail((width,MAX_EDGE),Image.Resampling.LANCZOS)
            out=BytesIO()
            image.save(out,format="PNG")
            return Thumbnail(out.getvalue(),*image.size,format,"content_preview")
    except (OSError,ValueError) as exc:
        if isinstance(exc,DocumentError):
            raise
        raise DocumentError("invalid_document") from None


def graph_preview(graph, format, width):
    dot=shutil.which("dot")
    if dot is None:
        raise DocumentError("dependency_unavailable")
    generated=graph.dot()
    try:
        result=subprocess.run([dot,"-Tpng","-Gsize=10,10","-Gdpi=96"],input=generated,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=True)
    except subprocess.TimeoutExpired:
        raise DocumentError("render_timeout") from None
    except (OSError,subprocess.CalledProcessError):
        raise DocumentError("invalid_document") from None
    return png_preview(result.stdout,format,width)


class DiagramAdapter:
    def thumbnail(self,data,format,width):
        if len(data)>MAX_DIAGRAM:
            raise DocumentError("diagram_too_large")
        if format=="svg":
            return svg_preview(data,width)
        try:
            text=data.decode("utf-8-sig")
        except UnicodeError:
            raise DocumentError("invalid_document") from None
        graph=mermaid_graph(text) if format=="mmd" else DotParser(text).parse()
        return graph_preview(graph,format,width)
