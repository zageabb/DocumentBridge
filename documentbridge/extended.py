"""Bounded previews for OpenDocument, RTF, mail and legacy Office content."""
from email import policy
from email.parser import BytesParser
from io import BytesIO, StringIO
from itertools import islice
from pathlib import Path
import os
import re
import selectors
import shutil
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

from .core import DocumentError, Thumbnail, ODF_MIMES, OLE_SIGNATURE
from .office import check_package
from .textpreview import Block, bounded_lines, html_blocks, render, MAX_PREFIX

MAX_EXTENDED = 8 * 1024 * 1024
MAX_XML = 4 * 1024 * 1024
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
DRAW = "{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}"


def clean(value):
    return "".join(c for c in str("" if value is None else value)[:MAX_PREFIX] if c.isprintable() or c in "\n\r\t")


def body_blocks(value):
    return (Block("body", line) for line in bounded_lines(clean(value)))


def odf_root(data, format):
    check_package(data)
    try:
        with zipfile.ZipFile(BytesIO(data)) as z:
            mime = z.getinfo("mimetype")
            content = z.getinfo("content.xml")
            if mime.file_size > 128 or content.file_size > MAX_XML:
                raise DocumentError("container_too_large")
            if ODF_MIMES.get(z.read(mime)) != format:
                raise DocumentError("invalid_document")
            root = ET.fromstring(z.read(content))
    except DocumentError:
        raise
    except (KeyError, OSError, ValueError, ET.ParseError, zipfile.BadZipFile):
        raise DocumentError("invalid_document") from None
    if root.tag != OFFICE+"document-content":
        raise DocumentError("invalid_document")
    body = root.find(OFFICE+"body")
    if body is None:
        raise DocumentError("empty_document")
    return body


def odf_text(node):
    # Only text spans and simple whitespace controls. Never resolve links or objects.
    parts=[]
    stack=[(node,False)]
    length=0
    while stack and length<4096:
        item,tail=stack.pop()
        if tail:
            value=item.tail or ""
        elif item.tag in {TEXT+"p",TEXT+"h",TEXT+"span",TEXT+"a"}:
            value=item.text or ""
            for child in reversed(list(item)):
                stack.append((child,True))
                stack.append((child,False))
        elif item.tag in {TEXT+"tab",TEXT+"s",TEXT+"line-break"}:
            value=" " if item.tag!=TEXT+"line-break" else "\n"
        else:
            value=""
        parts.append(value[:4096-length])
        length+=len(parts[-1])
    return clean("".join(parts))


def odf_paragraphs(root):
    # Skip annotations, embedded objects, and unknown non-content containers.
    allowed={OFFICE+"text",DRAW+"page",DRAW+"frame",DRAW+"text-box",DRAW+"g",
             TEXT+"section",TEXT+"list",TEXT+"list-item",TABLE+"table",TABLE+"table-row",
             TABLE+"table-cell",TABLE+"table-header-rows"}
    stack=[root]
    count=0
    while stack and count<512:
        node=stack.pop()
        if node.tag in {TEXT+"p",TEXT+"h"}:
            count+=1
            yield Block("h2" if node.tag==TEXT+"h" else "body",odf_text(node))
        elif node.tag in allowed:
            stack.extend(reversed(list(node)))


def repeated(node,key,limit):
    val=node.get(TABLE+key,"1")
    if not re.fullmatch(r"[0-9]{1,12}",val):
        raise DocumentError("invalid_document")
    n=int(val)
    if n<1:
        raise DocumentError("invalid_document")
    return min(n,limit)


def odf_blocks(data,format):
    body=odf_root(data,format)
    family={"odt":"text","ods":"spreadsheet","odp":"presentation"}[format]
    root=body.find(OFFICE+family)
    if root is None:
        raise DocumentError("invalid_document")
    if format=="odt":
        return odf_paragraphs(root)
    if format=="odp":
        page=root.find(DRAW+"page")
        if page is None:
            raise DocumentError("empty_document")
        return odf_paragraphs(page)
    sheet=root.find(TABLE+"table")
    if sheet is None:
        raise DocumentError("empty_document")
    result=[Block("h2",clean(sheet.get(TABLE+"name","Worksheet")))]
    nrows=0
    for row in sheet.iter(TABLE+"table-row"):
        cells=[]
        for cell in row:
            if cell.tag not in {TABLE+"table-cell",TABLE+"covered-table-cell"}:
                continue
            value=" ".join(odf_text(p) for p in islice(cell.iter(TEXT+"p"),8))
            if not value:
                value=cell.get(OFFICE+"string-value",cell.get(OFFICE+"value",""))
            cells.extend([clean(value)[:120]]*repeated(cell,"number-columns-repeated",8-len(cells)))
            if len(cells)>=8:
                break
        for _ in range(repeated(row,"number-rows-repeated",18-nrows)):
            result.append(Block("cells"," | ".join(cells)))
            nrows+=1
        if nrows>=18:
            break
    return result


def rtf_text(data):
    """Restricted RTF plain-text extraction, no embedded data or destinations."""
    if not data.startswith(b"{\\rtf"):
        raise DocumentError("invalid_document")
    hidden={"fonttbl","colortbl","stylesheet","info","pict","object","objdata",
            "fldinst","header","headerl","headerr","footer","footerl","footerr",
            "filetbl","datastore","themedata","xmlnstbl","generator","listtable",
            "listoverridetable","annotation","footnote"}
    text=data.decode("latin1")
    stack=[]
    skip=False
    uc=1
    fallback=0
    out=[]
    i=0
    def emit(s):
        nonlocal fallback
        if not skip:
            if fallback:
                fallback-=1
            else:
                out.append(s)
    while i<len(text) and len(out)<MAX_PREFIX:
        c=text[i]; i+=1
        if c=="{":
            if len(stack)>=64:
                raise DocumentError("invalid_document")
            stack.append((skip,uc,fallback))
        elif c=="}":
            if not stack:
                raise DocumentError("invalid_document")
            skip,uc,fallback=stack.pop()
            if not stack:
                return clean("".join(out))
        elif c=="\\":
            if i>=len(text):
                break
            c=text[i]
            if c in "{}\\":
                emit(c); i+=1
            elif c=="'":
                raw=text[i+1:i+3]
                if not re.fullmatch(r"[0-9a-fA-F]{2}",raw):
                    raise DocumentError("invalid_document")
                emit(bytes([int(raw,16)]).decode("cp1252","replace")); i+=3
            elif c=="*":
                skip=True; i+=1
            elif c in "~_-":
                emit({"~":" ","_":"-","-":""}[c]); i+=1
            else:
                match=re.match(r"([a-zA-Z]+)(-?[0-9]{1,9})? ?",text[i:i+256])
                if not match:
                    i+=1; continue
                i+=len(match[0]); word=match[1]; number=int(match[2]) if match[2] else None
                if word in hidden:
                    skip=True
                elif word=="bin":
                    if number is None or number<0 or i+number>len(text):
                        raise DocumentError("invalid_document")
                    i+=number
                elif not skip:
                    if word=="page":
                        return clean("".join(out))
                    if word in {"par","line","tab"}:
                        emit("\t" if word=="tab" else "\n")
                    elif word=="uc" and number is not None:
                        uc=max(0,min(16,number))
                    elif word=="u" and number is not None:
                        out.append(chr(number & 0xffff))
                        fallback=uc
                    elif word=="ansicpg" and number not in {None,1252}:
                        raise DocumentError("unsupported_encoding")
        elif c not in "\r\n":
            emit(c.encode("latin1").decode("cp1252","replace"))
    if len(out)>=MAX_PREFIX:
        return clean("".join(out))
    raise DocumentError("invalid_document")


def mail_blocks(subject,sender,to,date,body,html=False):
    result=[Block("h2",clean(subject) or "(No subject)")]
    for name,value in (("From",sender),("To",to),("Date",date)):
        if value:
            result.append(Block("body",name+": "+clean(value)[:512]))
    result.append(Block("body",""))
    result.extend(html_blocks(clean(body)) if html else body_blocks(body))
    return result


def eml_blocks(data):
    try:
        msg=BytesParser(policy=policy.default).parsebytes(data)
        if not any(msg.get(h) is not None for h in ("From","To","Subject","Date","MIME-Version")):
            raise DocumentError("invalid_document")
        part=msg.get_body(preferencelist=("plain","html"))
        content=""
        html=False
        if part is not None and part.get_content_disposition()!="attachment":
            content=part.get_content()
            html=part.get_content_type()=="text/html"
        return mail_blocks(msg.get("Subject"),msg.get("From"),msg.get("To"),msg.get("Date"),content,html)
    except DocumentError:
        raise
    except (ValueError, TypeError, LookupError, RecursionError, UnicodeError):
        raise DocumentError("invalid_document") from None


def msg_blocks(data):
    if not data.startswith(OLE_SIGNATURE):
        raise DocumentError("invalid_document")
    try:
        import olefile
    except ImportError:
        raise DocumentError("dependency_unavailable") from None
    try:
        with olefile.OleFileIO(BytesIO(data)) as ole:
            def field(prop):
                for suffix,encoding in (("001F","utf-16-le"),("001E","cp1252")):
                    stream="__substg1.0_"+prop+suffix
                    if ole.exists(stream):
                        with ole.openstream(stream) as handle:
                            return handle.read(MAX_PREFIX).decode(encoding,"replace").rstrip("\0")
                return ""
            if not ole.exists("__properties_version1.0"):
                raise DocumentError("invalid_document")
            return mail_blocks(field("0037"),field("0C1A"),field("0E04"),"",field("1000"))
    except DocumentError:
        raise
    except (OSError, ValueError, TypeError, IndexError):
        raise DocumentError("invalid_document") from None


def xls_blocks(data):
    try:
        import xlrd
    except ImportError:
        raise DocumentError("dependency_unavailable") from None
    try:
        book=xlrd.open_workbook(file_contents=data,on_demand=True,ragged_rows=True,logfile=StringIO())
        try:
            sheet=next((s for s in (book.sheet_by_index(i) for i in range(book.nsheets))
                        if s.visibility==0),None)
            if sheet is None:
                raise DocumentError("empty_document")
            rows=[Block("h2",clean(sheet.name))]
            for row in range(min(sheet.nrows,18)):
                rows.append(Block("cells"," | ".join(clean(sheet.cell_value(row,col))[:120]
                                    for col in range(min(sheet.row_len(row),8)))))
            return rows
        finally:
            book.release_resources()
    except DocumentError:
        raise
    except Exception:
        raise DocumentError("invalid_document") from None


def converter_text(data,format):
    """Use the installed legacy converter with a private input and capped output."""
    if not data.startswith(OLE_SIGNATURE):
        raise DocumentError("invalid_document")
    program=shutil.which("antiword" if format=="doc" else "catppt")
    if program is None:
        raise DocumentError("dependency_unavailable")
    with tempfile.TemporaryDirectory(prefix="documentbridge-") as temp:
        path=Path(temp)/("input."+format)
        path.write_bytes(data)
        command=[program,"-m","UTF-8.txt",str(path)] if format=="doc" else [program,"-d","utf-8",str(path)]
        env={**os.environ,"HOME":temp,"XDG_CACHE_HOME":temp,"TMPDIR":temp,"LANG":"C.UTF-8"}
        try:
            with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                  cwd=temp,env=env) as proc:
                out=bytearray()
                deadline=time.monotonic()+10
                try:
                    with selectors.DefaultSelector() as sel:
                        sel.register(proc.stdout,selectors.EVENT_READ)
                        while len(out)<MAX_PREFIX:
                            remain=deadline-time.monotonic()
                            if remain<=0 or not sel.select(remain):
                                raise DocumentError("render_timeout")
                            chunk=os.read(proc.stdout.fileno(),min(8192,MAX_PREFIX-len(out)))
                            if not chunk:
                                break
                            out.extend(chunk)
                    if len(out)==MAX_PREFIX:
                        proc.kill()
                    else:
                        code=proc.wait(timeout=max(0.01,deadline-time.monotonic()))
                        if code:
                            raise DocumentError("invalid_document")
                finally:
                    if proc.poll() is None:
                        proc.kill()
                    proc.wait()
            return bytes(out).decode("utf-8","replace").split("\f",1)[0]
        except subprocess.TimeoutExpired:
            raise DocumentError("render_timeout") from None
        except OSError:
            raise DocumentError("invalid_document") from None


class ExtendedAdapter:
    def thumbnail(self,data,format,width):
        if len(data)>MAX_EXTENDED:
            raise DocumentError("input_too_large")
        if format in {"odt","ods","odp"}:
            blocks=odf_blocks(data,format)
        elif format=="rtf":
            blocks=body_blocks(rtf_text(data))
        elif format=="eml":
            blocks=eml_blocks(data)
        elif format=="msg":
            blocks=msg_blocks(data)
        elif format=="xls":
            blocks=xls_blocks(data)
        else:
            blocks=body_blocks(converter_text(data,format))
        png,w,h=render(blocks,width)
        return Thumbnail(png,w,h,format,"content_preview")
