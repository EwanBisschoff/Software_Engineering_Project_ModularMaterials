"""Course creation, theme selection and UI integration contracts."""
import io
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml
from Scripts import build_course as builder
from Scripts.create_course import create_course, main
from Scripts.compose_course import load_course

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
import ui_server


class CourseCreationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.modules = self.root / "Modules"
        self.modules.mkdir()
        self.courses = self.root / "Courses"
        for name in ("first.md", "second.md"):
            (self.modules / name).write_text("# " + name, encoding="utf-8")
        self.css = self.root / "design.css"
        (self.root / "image.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.css.write_text('/* @theme department */\nsection {background: url(image.svg);}', encoding="utf-8")

    def create(self, **kwargs):
        return create_course("My course", ["second.md", "first.md"], courses_dir=self.courses,
                             modules_dir=self.modules, **kwargs)

    def test_creation_order_default_and_no_overwrite(self):
        path = self.create()
        course = load_course(path)
        self.assertEqual(course.theme, "fhtw")
        self.assertEqual([p.name for p in course.modules], ["second.md", "first.md"])
        original = path.read_bytes()
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertEqual(path.read_bytes(), original)

    def test_custom_theme_and_legacy_build(self):
        path = self.create(theme="../design.css")
        for legacy in (False, True):
            if legacy:
                data = yaml.safe_load(path.read_text())
                data["modules"] = ["second.md", "first.md"]
                path.write_text(yaml.safe_dump(data))
            with patch.object(builder, "BUILD_DIR", self.root / "build"), patch.object(builder, "OUTPUT_DIR", self.root / "output"), patch.object(builder, "MODULES_DIR", self.modules), redirect_stdout(io.StringIO()):
                result = builder.build_course(path, prepare_only=True)
            metadata = yaml.safe_load(result.read_text().split("---", 2)[1])
            self.assertEqual(metadata["theme"], "department")
            self.assertNotIn("header", metadata)
            self.assertIn("data:image/svg+xml;base64,", result.with_suffix(".css").read_text())

    def test_invalid_input_leaves_no_course(self):
        for kwargs in ({"title": ""}, {"modules": []}, {"modules": ["missing.md"]},
                       {"modules": ["../escape.md"]}, {"filename": "../escape.yaml"},
                       {"theme": "../absent.css"}, {"theme": None}, {"theme": 4}):
            args = dict(title="Test", modules=["first.md"], courses_dir=self.courses, modules_dir=self.modules)
            args.update(kwargs)
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                create_course(**args)
            self.assertFalse(self.courses.exists())

    def test_bad_css_fails_before_renderer(self):
        path = self.create(theme="../design.css")
        for css in ("section {}", "/* @theme one */ /* @theme two */"):
            self.css.write_text(css)
            with patch.object(builder, "create_pdf") as render, self.assertRaises(ValueError):
                builder.build_course(path)
            render.assert_not_called()

    def test_ui_creates_real_manifest_and_reports_duplicate(self):
        def save(title, modules, theme, filename=None):
            return create_course(title, modules, theme, filename=filename,
                                 courses_dir=self.courses, modules_dir=self.modules)
        form = {"title": ["UI course"], "modules": ["second.md\nfirst.md"], "theme": ["../design.css"]}
        with patch.object(ui_server, "create_course", side_effect=save):
            self.assertTrue(ui_server._execute("create-course", form)[0])
            self.assertFalse(ui_server._execute("create-course", form)[0])
        self.assertEqual(load_course(self.courses / "ui-course.yaml").theme, "../design.css")
        page = ui_server._render_page()
        self.assertIn('action="/run/create-course"', page)
        self.assertIn('../Theme/minimal.css', page)
        self.assertIn('value="fhtw"', page)

    def test_cli_writes_course(self):
        with patch('Scripts.create_course.COURSES_DIR', self.courses), patch('Scripts.create_course.MODULES_DIR', self.modules), redirect_stdout(io.StringIO()):
            self.assertEqual(main(["CLI course", "first.md", "--theme", "../design.css"]), 0)
        self.assertTrue((self.courses / "cli-course.yaml").is_file())
