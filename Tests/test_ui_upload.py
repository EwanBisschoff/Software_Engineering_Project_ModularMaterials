"""Uploading Markdown files in the UI."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
import ui_server


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.modules = Path(self.temp.name)

    def test_upload_creates_a_module(self):
        form = {"author": ["Ada"], "tags": ["java"]}
        ok, _, details = ui_server._upload_modules(form, [("x.md", b"# My module\n")], self.modules)
        self.assertTrue(ok, details)
        self.assertTrue((self.modules / "my-module.md").is_file())

    def test_bad_files_are_reported_without_stopping_the_others(self):
        good = b"---\nauthor: Ada\ntags: [java]\n---\n# Good\n"
        files = [("no-author.md", b"# X\n"), ("x.txt", b"x"), ("good.md", good)]
        ok, _, details = ui_server._upload_modules({}, files, self.modules)
        self.assertFalse(ok)
        self.assertIn("Fill in the author field", details)
        self.assertIn("1 imported, 2 failed", details)
        self.assertEqual([path.name for path in self.modules.iterdir()], ["good.md"])


if __name__ == "__main__":
    unittest.main()
