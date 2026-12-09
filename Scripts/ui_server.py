"""Minimal web UI for running the project scripts from a browser."""

from __future__ import annotations

import argparse
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from build_course import build_course
from compose_course import load_course
from create_module import create_module
from create_course import create_course
from import_module import (
    IMPORT_DIR,
    MODULES_DIR,
    find_import_files,
    import_module,
    move_to_done,
)


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8001

# or choose another port if 8001 is in use
# 8000 is in use with docker UI
# python Scripts/ui_server.py --port 8002


STYLE = """
:root {
  color-scheme: light;
  --bg: #f4f7fb;
  --card: #ffffff;
  --ink: #1f2533;
  --muted: #6b7280;
  --line: #dde4ee;
  --accent: #0065bd;
  --accent-soft: #dceeff;
  --ok: #0a7d34;
  --err: #b42318;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: linear-gradient(160deg, #f8fbff 0%, #edf4ff 100%);
  font-family: "Segoe UI", "Noto Sans", sans-serif;
  color: var(--ink);
}
main { max-width: 1080px; margin: 0 auto; padding: 28px 16px 40px; }
h1 { margin: 0; font-size: 30px; }
.subtitle { margin-top: 6px; color: var(--muted); }
.layout {
  margin-top: 18px;
  display: grid;
  grid-template-columns: minmax(220px, 0.9fr) minmax(0, 1.8fr) minmax(260px, 1fr);
  gap: 14px;
  align-items: start;
}
.action-menu {
  display: grid;
  gap: 10px;
}
.action-btn {
  text-align: left;
  background: #e8eff9;
  color: #1f2533;
  border: 1px solid #c8d3e2;
}
.action-btn.active {
  background: var(--accent);
  color: #fff;
  border-color: var(--accent);
}
.form-panel {
  display: grid;
  gap: 14px;
}
.sidebar {
  display: grid;
  gap: 14px;
}
.action-card {
  display: none;
}
.action-card.active {
  display: block;
}
@media (max-width: 900px) {
  .layout {
    grid-template-columns: 1fr;
  }
}
.card {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 14px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.04);
}
h2 { margin: 2px 0 10px; font-size: 19px; }
form { display: grid; gap: 8px; }
label { font-size: 13px; color: var(--muted); display: grid; gap: 4px; }
input, select, textarea, button {
  width: 100%;
  border-radius: 8px;
  border: 1px solid #c8d3e2;
  padding: 8px 10px;
  font-size: 14px;
  min-height: 36px;
}
button {
  cursor: pointer;
  border: 0;
  background: var(--accent);
  color: #fff;
  font-weight: 600;
}
button.secondary { background: #45556f; }
.inline {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.help { font-size: 12px; color: var(--muted); line-height: 1.4; }
.checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: var(--ink);
}
.checkbox input { width: auto; min-height: 1px; }
.result {
  margin-top: 18px;
  border-radius: 12px;
  padding: 12px;
  border: 1px solid var(--line);
  background: #fff;
}
.result.ok { border-color: #9ad2ab; background: #f2fcf5; }
.result.err { border-color: #efb4b1; background: #fff5f5; }
.result h3 { margin: 0 0 8px; font-size: 16px; }
pre {
  margin: 8px 0 0;
  border-radius: 8px;
  background: #0f172a;
  color: #e6edf7;
  padding: 12px;
  white-space: pre-wrap;
  word-break: break-word;
}
.footer { margin-top: 14px; color: var(--muted); font-size: 12px; }
.module-list {
  margin: 0;
  padding-left: 18px;
  max-height: 220px;
  overflow: auto;
  line-height: 1.5;
}
.module-list-empty {
  margin: 0;
  color: var(--muted);
}
"""


def _list_files(folder: Path, pattern: str) -> list[str]:
    if not folder.exists():
        return []
    return sorted(path.name for path in folder.glob(pattern) if path.is_file())


def _get_field(form: dict[str, list[str]], name: str, default: str = "") -> str:
    return (form.get(name, [default])[0] or default).strip()


def _bool_field(form: dict[str, list[str]], name: str) -> bool:
    return _get_field(form, name).lower() in {"1", "on", "true", "yes"}


def _as_tags(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]


def _resolve_project_path(path: str | Path) -> Path:
  raw = Path(path)
  return raw if raw.is_absolute() else BASE_DIR / raw


def _render_result(ok: bool, title: str, details: str) -> str:
    css = "ok" if ok else "err"
    return (
        f'<section class="result {css}">'
        f"<h3>{escape(title)}</h3>"
        f"<pre>{escape(details)}</pre>"
        "</section>"
    )


def _execute(action: str, form: dict[str, list[str]]) -> tuple[bool, str, str]:
    try:
        if action == "create-course":
            output_file = create_course(
                _get_field(form, "title"),
                [line.strip() for line in _get_field(form, "modules").splitlines() if line.strip()],
                _get_field(form, "theme", "fhtw"),
                filename=_get_field(form, "filename") or None,
            )
            return True, "Course created", f"{output_file}\nUse this manifest in Validate Manifest or Build PDF."

        if action == "create-module":
            title = _get_field(form, "title")
            author = _get_field(form, "author")
            version = _get_field(form, "version", "1.0") or "1.0"
            tags = _as_tags(_get_field(form, "tags"))
            output_file = create_module(title, author, version, tags)
            return True, "Module created", str(output_file)

        if action == "import-module":
            source = _get_field(form, "source")
            author = _get_field(form, "author") or None
            version = _get_field(form, "version", "1.0") or "1.0"
            tags = _as_tags(_get_field(form, "tags"))
            modules_dir = _resolve_project_path(_get_field(form, "modules_dir") or MODULES_DIR)
            if not source:
              return False, "Import failed", "Please provide a source file."
            source_path = _resolve_project_path(source)
            target = import_module(source_path, author, version, tags, modules_dir)
            return True, "File imported", str(target)

        if action == "import-all":
            import_dir = _resolve_project_path(_get_field(form, "import_dir") or IMPORT_DIR)
            modules_dir = _resolve_project_path(_get_field(form, "modules_dir") or MODULES_DIR)
            files, skipped = find_import_files(import_dir)
            done_dir = import_dir / "done"
            if not files:
              return True, "No files", f"No Markdown files found in {import_dir}."

            author = _get_field(form, "author") or None
            version = _get_field(form, "version", "1.0") or "1.0"
            tags = _as_tags(_get_field(form, "tags"))
            imported = 0
            failed = 0
            lines: list[str] = []
            for source in files:
                try:
                    target = import_module(source, author, version, tags, modules_dir)
                    move_to_done(source, done_dir)
                    imported += 1
                    lines.append(f"OK      {source.name} -> {target}")
                except Exception as error:  # noqa: BLE001
                    failed += 1
                    lines.append(f"FAILED  {source.name} -> {error}")
            for source in skipped:
                lines.append(f"SKIPPED {source.name} -> not markdown")
            status = failed == 0
            lines.append(f"\n{imported} imported, {failed} failed")
            return status, "Import run completed", "\n".join(lines)

        if action == "compose-course":
            manifest = _get_field(form, "manifest")
            modules_dir = _resolve_project_path(_get_field(form, "modules_dir") or (BASE_DIR / "Modules"))
            if not manifest:
                return False, "Compose failed", "Please provide a manifest."
            manifest_path = _resolve_project_path(manifest)
            course = load_course(manifest_path, modules_dir)
            lines = [f"Course: {course.title}"]
            for idx, module in enumerate(course.modules, start=1):
                lines.append(f"{idx}. {module}")
            return True, "Manifest validated", "\n".join(lines)

        if action == "build-course":
            manifest = _get_field(form, "manifest")
            renderer = _get_field(form, "renderer", "docker")
            marp = _get_field(form, "marp", "marp") or "marp"
            prepare_only = _bool_field(form, "prepare_only")
            if not manifest:
                return False, "Build failed", "Please provide a manifest."
            manifest_path = _resolve_project_path(manifest)
            output = build_course(manifest_path, renderer=renderer, marp=marp, prepare_only=prepare_only)
            if prepare_only:
                return True, "Preparation completed", f"Created file: {output}"
            return True, "PDF generated", f"Created file: {output}"

        return False, "Unknown action", action
    except Exception as error:  # noqa: BLE001
        return False, "Error", str(error)


def _render_page(result_html: str = "") -> str:
    manifests = _list_files(BASE_DIR / "Courses", "*.y*ml")
    imports = _list_files(BASE_DIR / "Import", "*.md")
    modules = _list_files(BASE_DIR / "Modules", "*.md")
    theme_options = '<option value="fhtw">FHTW (default)</option>' + "".join(
        f'<option value="../Theme/{escape(name)}">{escape(name)}</option>'
        for name in _list_files(BASE_DIR / "Theme", "*.css") if name != "your.css"
    )
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    manifest_options = "".join(
        f"<option value=\"Courses/{escape(name)}\"></option>" for name in manifests
    )
    import_options = "".join(
        f"<option value=\"Import/{escape(name)}\"></option>" for name in imports
    )
    if modules:
        modules_html = "<ul class=\"module-list\">" + "".join(
            f"<li>{escape(name)}</li>" for name in modules
        ) + "</ul>"
    else:
        modules_html = "<p class=\"module-list-empty\">No modules found.</p>"
    if manifests:
        courses_html = "<ul class=\"module-list\">" + "".join(
            f"<li>{escape(name)}</li>" for name in manifests
        ) + "</ul>"
    else:
        courses_html = "<p class=\"module-list-empty\">No courses found.</p>"

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>ModularMaterials UI</title>
  <style>{STYLE}</style>
</head>
<body>
  <main>
    <h1>ModularMaterials Script UI</h1>
    <p class="subtitle">Simple interface for create_module, create_course, import_module, compose_course, and build_course.</p>

    <datalist id="manifests">{manifest_options}</datalist>
    <datalist id="imports">{import_options}</datalist>

    <section class="layout">
      <aside class="card action-menu">
        <h2>Actions</h2>
        <button class="action-btn active" type="button" data-action-target="create-module">Create Module</button>
        <button class="action-btn" type="button" data-action-target="import-module">Import Single File</button>
        <button class="action-btn" type="button" data-action-target="import-all">Process Import Folder</button>
        <button class="action-btn" type="button" data-action-target="create-course">Create Course</button>
        <button class="action-btn" type="button" data-action-target="compose-course">Validate Manifest</button>
        <button class="action-btn" type="button" data-action-target="build-course">Build PDF</button>
      </aside>

      <section class="form-panel">
        <article class="card action-card active" data-action-card="create-module">
          <h2>Create Module</h2>
          <form method="post" action="/run/create-module">
            <label>Title<input name="title" required></label>
            <label>Author<input name="author" required></label>
            <div class="inline">
              <label>Version<input name="version" value="1.0"></label>
              <label>Tags (CSV)<input name="tags" placeholder="java, oop"></label>
            </div>
            <button type="submit">Create Module</button>
            <p class="help">Creates a new file in Modules/ from the template.</p>
          </form>
        </article>

        <article class="card action-card" data-action-card="import-module">
          <h2>Import Single File</h2>
          <form method="post" action="/run/import-module">
            <label>Source file<input name="source" list="imports" placeholder="Import/sample.md" required></label>
            <div class="inline">
              <label>Author (optional)<input name="author"></label>
              <label>Version<input name="version" value="1.0"></label>
            </div>
            <label>Tags (CSV, if missing)<input name="tags" placeholder="python, basics"></label>
            <label>Modules directory<input name="modules_dir" value="Modules"></label>
            <button type="submit">Import File</button>
          </form>
        </article>

        <article class="card action-card" data-action-card="import-all">
          <h2>Process Import Folder</h2>
          <form method="post" action="/run/import-all">
            <label>Import directory<input name="import_dir" value="Import"></label>
            <label>Modules directory<input name="modules_dir" value="Modules"></label>
            <div class="inline">
              <label>Author (optional)<input name="author"></label>
              <label>Version<input name="version" value="1.0"></label>
            </div>
            <label>Tags (CSV, if missing)<input name="tags" placeholder="software, intro"></label>
            <button class="secondary" type="submit">Import All</button>
            <p class="help">Imported files are moved to Import/done.</p>
          </form>
        </article>

        <article class="card action-card" data-action-card="create-course">
          <h2>Create Course</h2>
          <form method="post" action="/run/create-course">
            <label>Course title<input name="title" required></label>
            <label>Filename (optional)<input name="filename" placeholder="my-course.yaml"></label>
            <label>Theme<select name="theme">{theme_options}</select></label>
            <label>Available module<select id="course-module"><option value="">Choose a module</option>{''.join(f'<option value="{escape(name)}">{escape(name)}</option>' for name in modules)}</select></label>
            <div class="inline">
              <button type="button" id="add-course-module" class="secondary">Add Module</button>
              <button type="button" id="remove-course-module" class="secondary">Remove Module</button>
            </div>
            <label>Modules in teaching order<textarea id="course-modules" name="modules" rows="6" required placeholder="one-module.md&#10;another-module.md"></textarea></label>
            <p class="help">One filename per line. Edit the lines to reorder or remove modules. Saves a new manifest in Courses/ without copying modules.</p>
            <button type="submit">Create Course</button>
          </form>
        </article>

        <article class="card action-card" data-action-card="compose-course">
          <h2>Validate Manifest</h2>
          <form method="post" action="/run/compose-course">
            <label>Manifest<input name="manifest" list="manifests" placeholder="Courses/example-course.yaml" required></label>
            <label>Modules directory<input name="modules_dir" value="Modules"></label>
            <button class="secondary" type="submit">Validate Order</button>
          </form>
        </article>

        <article class="card action-card" data-action-card="build-course">
          <h2>Build PDF</h2>
          <form method="post" action="/run/build-course">
            <label>Manifest<input name="manifest" list="manifests" placeholder="Courses/example-course.yaml" required></label>
            <div class="inline">
              <label>Renderer
                <select name="renderer">
                  <option value="docker">docker</option>
                  <option value="local">local</option>
                </select>
              </label>
              <label>Marp binary<input name="marp" value="marp"></label>
            </div>
            <label class="checkbox"><input name="prepare_only" type="checkbox" value="on">Prepare only (no PDF)</label>
            <button type="submit">Start Build</button>
            <p class="help">Creates output/*.pdf or build files in prepare-only mode.</p>
          </form>
        </article>
      </section>

      <aside class="sidebar">
        <article class="card">
          <h2>Available Modules</h2>
          <p class="help">Found in Modules/: {len(modules)}</p>
          {modules_html}
        </article>

        <article class="card">
          <h2>Available Courses</h2>
          <p class="help">Found in Courses/: {len(manifests)}</p>
          {courses_html}
        </article>
      </aside>
    </section>

    {result_html}
    <p class="footer">Updated: {escape(timestamp)} | Project path: {escape(str(BASE_DIR))}</p>
  </main>
  <script>
    document.getElementById("add-course-module").addEventListener("click", () => {{
      const module = document.getElementById("course-module").value;
      const ordered = document.getElementById("course-modules");
      if (module) ordered.value = ordered.value.trim() + (ordered.value.trim() ? "\\n" : "") + module;
    }});
    document.getElementById("remove-course-module").addEventListener("click", () => {{
      const module = document.getElementById("course-module").value;
      const ordered = document.getElementById("course-modules");
      if (!module) return;
      let removed = false;
      const lines = ordered.value
        .split("\\n")
        .map((line) => line.trim())
        .filter((line) => {{
          if (!line) return false;
          if (!removed && line === module) {{
            removed = true;
            return false;
          }}
          return true;
        }});
      ordered.value = lines.join("\\n");
    }});
    const buttons = Array.from(document.querySelectorAll(".action-btn"));
    const cards = Array.from(document.querySelectorAll(".action-card"));

    function activate(target) {{
      buttons.forEach((button) => {{
        button.classList.toggle("active", button.dataset.actionTarget === target);
      }});
      cards.forEach((card) => {{
        card.classList.toggle("active", card.dataset.actionCard === target);
      }});
    }}

    buttons.forEach((button) => {{
      button.addEventListener("click", () => activate(button.dataset.actionTarget));
    }});
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/":
            self.send_error(404, "Not found")
            return
        self._send_html(_render_page())

    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/run/"):
            self.send_error(404, "Not found")
            return
        action = parsed.path.removeprefix("/run/")
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        form = parse_qs(raw)
        ok, title, details = _execute(action, form)
        result_html = _render_result(ok, title, details)
        self._send_html(_render_page(result_html))

    def _send_html(self, html: str):
        payload = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt: str, *args):
        return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=DEFAULT_HOST, help="Host address to bind")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="TCP port to bind")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"UI running on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
