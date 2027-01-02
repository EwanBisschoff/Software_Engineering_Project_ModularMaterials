"""Module search list and metadata display (US-5.1)."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from Scripts.module_catalog import list_modules

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
import ui_server


class ModuleCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.modules = Path(self.temp.name)

    def write(self, name, text):
        (self.modules / name).write_bytes(text.encode("utf-8"))

    def only(self):
        modules = list_modules(self.modules)
        self.assertEqual(len(modules), 1)
        return modules[0]

    def test_reads_metadata(self):
        self.write("java.md", '---\ntitle: "Übung Java"\nauthor: Ada\nversion: 2.0\ntags: [Java, basics]\n---\n# Other\n')
        module = self.only()
        self.assertEqual((module.filename, module.title, module.author, module.version, module.tags),
                         ("java.md", "Übung Java", "Ada", "2.0", ("Java", "basics")))

    def test_windows_line_endings_bom_and_comma_separated_tags(self):
        self.write("x.md", "\ufeff---\r\ntitle: X\r\ntags: java, oop\r\n---\r\n")
        module = self.only()
        self.assertEqual((module.title, module.tags), ("X", ("java", "oop")))

    def test_missing_metadata_falls_back_to_heading_then_filename(self):
        self.write("a.md", "# From heading\n")
        self.write("b.md", "")
        self.assertEqual([(m.title, m.author, m.version, m.tags) for m in list_modules(self.modules)],
                         [("b", "", "", ()), ("From heading", "", "", ())])

    def test_unreadable_metadata_keeps_the_module_listed(self):
        self.write("unclosed.md", "---\ntitle: X\n")
        self.write("invalid.md", "---\ntitle: [\n---\n")
        self.write("list.md", "---\n- one\n---\n")
        (self.modules / "binary.md").write_bytes(b"\xff\xfe")
        modules = list_modules(self.modules)
        self.assertEqual([m.title for m in modules], ["binary", "invalid", "list", "unclosed"])
        self.assertTrue(all(m.problem for m in modules))

    def test_missing_folder_is_an_empty_list(self):
        self.assertEqual(list_modules(self.modules / "missing"), [])

    def test_page_has_search_filters_and_escaped_metadata(self):
        self.write("a.md", '---\ntitle: "<script>x</script>"\nauthor: "A \\" B"\ntags: [Java]\n---\n')
        self.write("b.md", "---\ntitle: B\nauthor: Bob\ntags: [java]\n---\n")
        with patch.object(ui_server, "MODULES_PATH", self.modules):
            page = ui_server._render_page()
        self.assertIn('data-action-target="search-modules"', page)
        self.assertNotIn("<script>x", page)
        self.assertIn('data-author="a &quot; b"', page)
        # Java and java are one filter entry in every list
        self.assertEqual(page.count('<option value="java">'), page.count('<div class="catalog">'))
        self.assertIn('<option value="bob">Bob</option>', page)

    def test_page_without_modules(self):
        with patch.object(ui_server, "MODULES_PATH", self.modules):
            self.assertIn("No modules yet", ui_server._render_page())


if __name__ == "__main__":
    unittest.main()
