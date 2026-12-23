"""Synthetic acceptance fixtures for bounded sequential batch processing."""
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from documentbridge import (BatchItem, BatchResult, DocumentError, Registry,
                            thumbnail_batch, thumbnail, default_registry)
from documentbridge.batch import MAX_BATCH_ITEMS, output_name


class BatchTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.out=self.root/"output"
        self.out.mkdir()

    def image(self,name="photo.png",color="red"):
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        Image.new("RGB",(80,40),color).save(p)
        return p

    def text(self,name="note.txt",content="Synthetic document"):
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content,encoding="utf-8")
        return p

    def error(self,code,sources,**kw):
        with self.assertRaises(DocumentError) as caught:
            thumbnail_batch(sources,output_dir=kw.pop("output_dir",self.out),**kw)
        self.assertEqual(caught.exception.code,code)

    def test_mixed_documents_continue_after_error(self):
        p=self.image()
        q=self.text()
        bad=self.root/"missing.pdf"
        before=p.read_bytes(),q.read_bytes()
        result=thumbnail_batch([p,bad,q],output_dir=self.out,width=40)
        self.assertIsInstance(result,BatchResult)
        self.assertEqual((result.total,result.succeeded,result.failed),(3,2,1))
        self.assertEqual([i.state for i in result.items],["passed","failed","passed"])
        self.assertEqual(result.items[1].error_code,"input_unavailable")
        self.assertEqual((p.read_bytes(),q.read_bytes()),before)
        self.assertEqual((result.items[0].width,result.items[0].height),(40,20))
        self.assertEqual(result.items[2].format,"txt")
        self.assertEqual(len(list(self.out.iterdir())),2)
        for item in (result.items[0],result.items[2]):
            with Image.open(item.output_path) as im:
                self.assertEqual(im.size,(item.width,item.height))
                self.assertEqual(im.format,"PNG")

    def test_duplicate_basenames_and_repeated_source(self):
        a=self.image("a/same.png","red")
        b=self.image("b/same.png","blue")
        r=thumbnail_batch([a,b,a],output_dir=self.out)
        self.assertEqual(r.succeeded,3)
        self.assertEqual([Path(i.output_path).name for i in r.items],
                         ["000001-same.png.png","000002-same.png.png","000003-same.png.png"])
        self.assertEqual(Path(r.items[0].output_path).read_bytes(),Path(r.items[2].output_path).read_bytes())
        self.assertNotEqual(Path(r.items[0].output_path).read_bytes(),Path(r.items[1].output_path).read_bytes())

    def test_existing_output_never_overwritten(self):
        p=self.image()
        target=self.out/"000001-photo.png.png"
        target.write_bytes(b"existing output")
        q=self.text()
        r=thumbnail_batch([p,q],output_dir=self.out)
        self.assertEqual(r.items[0].error_code,"output_exists")
        self.assertEqual(target.read_bytes(),b"existing output")
        self.assertEqual(r.items[1].state,"passed")

    def test_rerun_preserves_results(self):
        p=self.image()
        first=thumbnail_batch([p],output_dir=self.out)
        target=Path(first.items[0].output_path)
        old=target.read_bytes()
        second=thumbnail_batch([p],output_dir=self.out)
        self.assertEqual(second.items[0].error_code,"output_exists")
        self.assertEqual(target.read_bytes(),old)

    def test_never_generates_another_requested_source(self):
        p=self.image()
        target=self.out/"000001-photo.png.png"
        result=thumbnail_batch([p,target],output_dir=self.out)
        self.assertEqual([i.error_code for i in result.items],
                         ["output_conflicts_source","input_unavailable"])
        self.assertFalse(target.exists())

    def test_invalid_item_isolated(self):
        p=self.image()
        r=thumbnail_batch([None,42,"","bad\x00name",p],output_dir=self.out)
        self.assertEqual(r.succeeded,1)
        self.assertEqual([i.error_code for i in r.items[:4]],["invalid_source"]*4)
        self.assertEqual(r.items[4].index,5)

    def test_unsupported_and_corrupt_files(self):
        unknown=self.text("unknown.bin")
        corrupt=self.root/"bad.png"
        corrupt.write_bytes(b"\x89PNG\r\n\x1a\n")
        good=self.image()
        result=thumbnail_batch([unknown,corrupt,good],output_dir=self.out)
        self.assertEqual([i.error_code for i in result.items],["unsupported_format","invalid_document",None])

    def test_result_metadata_json_and_immutable(self):
        r=thumbnail_batch([self.image()],output_dir=self.out)
        self.assertIsInstance(r.items[0],BatchItem)
        obj=json.loads(json.dumps(r.as_dict()))
        self.assertEqual(obj["total"],1)
        self.assertEqual(obj["items"][0]["format"],"png")
        self.assertEqual(obj["items"][0]["page"],1)
        self.assertNotIn("png",obj["items"][0])
        with self.assertRaises(FrozenInstanceError):
            r.items[0].state="failed"

    def test_empty_batch(self):
        r=thumbnail_batch([],output_dir=self.out)
        self.assertEqual(r.as_dict(),{"total":0,"succeeded":0,"failed":0,"items":[]})

    def test_global_width_preflight(self):
        for w in (0,2049,True,1.5):
            self.error("invalid_width",[self.image()],width=w)
        self.assertEqual(list(self.out.iterdir()),[])

    def test_output_directory_must_exist(self):
        p=self.image()
        self.error("output_unavailable",[p],output_dir=self.root/"missing")
        self.error("output_unavailable",[p],output_dir=p)
        self.error("output_unavailable",[p],output_dir="")
        self.assertFalse((self.root/"missing").exists())

    def test_batch_not_a_single_string(self):
        for bad in ("note.txt",b"note.txt",self.root,42,None):
            self.error("invalid_batch",bad)

    def test_item_limit_and_bounded_generator(self):
        count=0
        def endless():
            nonlocal count
            while True:
                count+=1
                yield "not-a-file"
        self.error("batch_too_large",endless())
        self.assertEqual(count,MAX_BATCH_ITEMS+1)
        self.assertEqual(list(self.out.iterdir()),[])

    def test_generator_preflight_failure(self):
        def broken():
            yield self.image()
            raise RuntimeError("private generator detail")
        self.error("invalid_batch",broken())
        self.assertEqual(list(self.out.iterdir()),[])

    def test_safe_output_name(self):
        p=self.text("subfolder/weird name £.txt")
        result=thumbnail_batch([p],output_dir=self.out)
        self.assertEqual(Path(result.items[0].output_path).parent,self.out)
        self.assertEqual(Path(result.items[0].output_path).name,"000001-weird_name__.txt.png")
        self.assertLessEqual(len(output_name(1,"a"*500)),107)
        self.assertEqual(output_name(1,"../../"),"000001-document.png")

    def test_registry_reuse_and_unexpected_adapter_error(self):
        class Broken:
            def thumbnail(self,*args):
                raise RuntimeError("private document detail")
        reg=default_registry()
        # Register only the two types needed by this test.
        custom=Registry()
        custom.register("txt",Broken())
        custom.register("png",reg.get("png"))
        result=thumbnail_batch([self.text(),self.image()],output_dir=self.out,registry=custom)
        self.assertEqual(result.items[0].error_code,"render_failed")
        self.assertEqual(result.items[1].state,"passed")
        self.assertNotIn("private document",json.dumps(result.as_dict()))
        self.error("invalid_registry",[],registry=object())

    def test_memory_error_not_swallowed(self):
        with patch("documentbridge.thumbnail",side_effect=MemoryError):
            with self.assertRaises(MemoryError):
                thumbnail_batch([self.text()],output_dir=self.out)

    def test_source_dir_as_output_is_non_destructive(self):
        p=self.image()
        before=p.read_bytes()
        result=thumbnail_batch([p],output_dir=self.root)
        self.assertEqual(p.read_bytes(),before)
        self.assertNotEqual(Path(result.items[0].output_path),p)
        self.assertTrue(Path(result.items[0].output_path).exists())
