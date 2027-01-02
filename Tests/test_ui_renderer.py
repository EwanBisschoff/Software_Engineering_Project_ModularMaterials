"""The UI only offers renderers that can run (the UI container has no Docker)."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
import ui_server


class RendererTests(unittest.TestCase):
    def check(self, docker, expected):
        with patch("shutil.which", return_value=docker), patch.object(ui_server, "build_course") as build:
            page = ui_server._render_page()
            ui_server._execute("build-course", {"manifest": ["Courses/example-course.yaml"]})
        self.assertEqual('<option value="docker">' in page, expected == "docker")
        self.assertIn('<option value="local">', page)
        self.assertEqual(build.call_args.kwargs["renderer"], expected)

    def test_without_docker_local_is_used(self):
        self.check(None, "local")

    def test_with_docker_it_stays_the_default(self):
        self.check("/usr/bin/docker", "docker")


if __name__ == "__main__":
    unittest.main()
