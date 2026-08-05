from __future__ import annotations
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from file_hash_utils import stable_file_content_hash, stable_multi_file_hash

TEXT=b"line one\nobservable value\nline three\n"

class FileHashUtilsTests(unittest.TestCase):
    def test_text_newlines_and_bom_are_normalized(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); hashes=[]
            for data in (TEXT,TEXT.replace(b"\n",b"\r\n"),TEXT.replace(b"\n",b"\r"),b"\xef\xbb\xbf"+TEXT):
                path=root/"source.md"; path.write_bytes(data)
                hashes.append(stable_file_content_hash(path))
            self.assertEqual([hashes[0]]*4,hashes)

    def test_binary_bytes_are_not_normalized(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); one=root/"a.xmind"; two=root/"b.xmind"
            one.write_bytes(b"\x00\r\n\x01"); two.write_bytes(b"\x00\r\n\x02")
            self.assertNotEqual(stable_file_content_hash(one),stable_file_content_hash(two))

    def test_multi_file_hash_is_order_independent_and_path_sensitive(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); (root/"a.md").write_bytes(b"a\r\n"); (root/"b.md").write_bytes(b"b\r")
            self.assertEqual(stable_multi_file_hash(root,["a.md","b.md"]),stable_multi_file_hash(root,["b.md","a.md"]))
            (root/"c.md").write_bytes(b"a\n")
            self.assertNotEqual(stable_multi_file_hash(root,["a.md"]),stable_multi_file_hash(root,["c.md"]))

if __name__=="__main__": unittest.main()
