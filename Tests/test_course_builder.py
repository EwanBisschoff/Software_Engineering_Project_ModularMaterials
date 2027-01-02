"""Building and editing a course in the UI (US-5.2)."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
import build_course
import create_course
import ui_server
from compose_course import load_course


class CourseBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.modules = self.root / "Modules"
        self.courses = self.root / "Courses"
        self.modules.mkdir()
        self.courses.mkdir()
        for name in ("a.md", "b.md", "c.md"):
            (self.modules / name).write_text("# " + name, encoding="utf-8")
        for target, name, value in (
            (ui_server, "MODULES_PATH", self.modules), (ui_server, "COURSES_PATH", self.courses),
            (create_course, "MODULES_DIR", self.modules), (create_course, "COURSES_DIR", self.courses),
            (build_course, "MODULES_DIR", self.modules),
        ):
            patcher = patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def order(self, filename):
        return [path.name for path in load_course(self.courses / filename).modules]

    def manifest(self, filename, text):
        path = self.courses / filename
        path.write_text(text, encoding="utf-8")
        return path

    def test_create_keeps_the_order_of_the_list(self):
        form = {"title": ["My course"], "modules": ["c.md", "a.md", "b.md"]}
        ok, _, details = ui_server._execute("create-course", form)
        self.assertTrue(ok, details)
        self.assertEqual(self.order("my-course.yaml"), ["c.md", "a.md", "b.md"])

    def test_edit_every_manifest_format_and_save_new_order(self):
        for references in ("[{path: ../Modules/a.md}, {path: ../Modules/b.md}]", "[a.md, b.md]"):
            with self.subTest(references=references):
                self.manifest("Old_Name.yml", f"title: Old\nmodules: {references}\n")
                draft = ui_server._load_draft("Old_Name.yml")
                self.assertEqual((draft.title, draft.theme, draft.modules, draft.editing),
                                 ("Old", "fhtw", ["a.md", "b.md"], True))
                form = {"filename": ["Old_Name.yml"], "title": ["New"], "modules": ["c.md", "b.md", "a.md"]}
                ok, _, details = ui_server._execute("update-course", form)
                self.assertTrue(ok, details)
                self.assertEqual(self.order("Old_Name.yml"), ["c.md", "b.md", "a.md"])
                self.assertEqual(load_course(self.courses / "Old_Name.yml").title, "New")
                self.assertEqual([p.name for p in self.courses.iterdir()], ["Old_Name.yml"])

    def test_failed_update_leaves_the_course_unchanged(self):
        path = self.manifest("x.yaml", "title: X\nmodules: [{path: ../Modules/a.md}]\n")
        before = path.read_bytes()
        outside = self.root / "outside.yaml"
        outside.write_bytes(before)
        good = {"filename": ["x.yaml"], "title": ["New"], "modules": ["b.md"]}
        for change in ({"title": [""]}, {"modules": []}, {"modules": ["missing.md"]},
                       {"theme": ["../absent.css"]}, {"filename": ["absent.yaml"]},
                       {"filename": ["../outside.yaml"]}, {"filename": [""]}):
            with self.subTest(change=change):
                self.assertFalse(ui_server._execute("update-course", {**good, **change})[0])
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(outside.read_bytes(), before)
        self.assertEqual([p.name for p in self.courses.iterdir()], ["x.yaml"])

    def test_courses_the_builder_would_damage_are_not_opened(self):
        (self.root / "other.md").write_text("# Other", encoding="utf-8")
        self.manifest("x.yaml", "title: X\nmodules: [{path: ../other.md}]\n")
        with self.assertRaisesRegex(ValueError, "other.md"):
            ui_server._load_draft("x.yaml")
        for name in ("../x.yaml", "missing.yaml", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                ui_server._load_draft(name)

    def test_page_shows_draft_and_keeps_custom_theme(self):
        draft = ui_server.CourseDraft("A </script> title", "../Theme/own.css", ["b.md", "a.md"], "x.yaml", True)
        page = ui_server._render_page(draft=draft, active="create-course")
        self.assertIn('action="/run/update-course"', page)
        self.assertIn('data-modules="[&quot;b.md&quot;, &quot;a.md&quot;]"', page)
        self.assertIn('value="A &lt;/script&gt; title"', page)
        self.assertIn('<option value="../Theme/own.css" selected>', page)
        self.assertIn('activate("create-course")', page)

    def test_page_links_courses_to_the_editor(self):
        self.manifest("x.yaml", "title: X\nmodules: [{path: ../Modules/a.md}]\n")
        self.assertIn('href="/?edit=x.yaml"', ui_server._render_page())


if __name__ == "__main__":
    unittest.main()
