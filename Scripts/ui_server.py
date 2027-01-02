"""Minimal web UI for running the project scripts from a browser."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse, quote, unquote # for special chars in web paths
from email.parser import BytesParser #email because of multipart/form-data parsing, reads bytes
from email.policy import HTTP # see above, reads web text
import json
import os #for os.sep -> platform independent path separator
import shutil
import re #replace invalid characters in filename

from build_course import build_course, load_manifest
from compose_course import load_course
from create_module import create_module
from create_course import create_course
from import_module import ( #change later
    IMPORT_DIR,
    MODULES_DIR,
    MissingMetadataError,
    find_import_files,
    import_module,
    import_text,
    move_to_done,
)
from module_catalog import ModuleInfo, list_modules

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8001
 
# Folders used by upload and download. Tests replace these paths.
MODULES_PATH = BASE_DIR / "Modules"
COURSES_PATH = BASE_DIR / "Courses"
OUTPUT_PATH = BASE_DIR / "output"
 
# Size limits for uploads (whole request and single file)
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_FILE_BYTES = 5 * 1024 * 1024
 
# What can be downloaded: kind -> (file ending, content type)
DOWNLOADS = {
    "output": (".pdf", "application/pdf"),
    "modules": (".md", "text/markdown; charset=utf-8"),
}
 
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
.dropzone {
  border: 2px dashed #9db4d3;
  border-radius: 12px;
  padding: 22px 14px;
  background: #f4f8fe;
  text-align: center;
}
.dropzone.over { background: var(--accent-soft); border-color: var(--accent); }
.dropzone input { width: 100%; }
.dl { font-size: 13px; margin-left: 6px; color: var(--accent); }
[hidden] { display: none !important; }
.catalog { display: grid; gap: 8px; }
.catalog-list {
  list-style: none;
  margin: 0;
  padding: 0;
  max-height: 460px;
  overflow: auto;
  border: 1px solid var(--line);
  border-radius: 8px;
}
.catalog-item { padding: 10px 12px; }
.catalog-item + .catalog-item { border-top: 1px solid var(--line); }
.catalog-item p { margin: 4px 0 0; font-size: 13px; color: var(--muted); overflow-wrap: anywhere; }
.catalog-item .problem { color: var(--err); }
.tag {
  display: inline-block;
  margin: 0 4px 2px 0;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: #004a8a;
}
.catalog-item[draggable="true"], .course-item { cursor: grab; }
.small-btn { width: auto; min-height: 32px; padding: 4px 10px; font-size: 13px; }
.catalog-item .small-btn { float: right; margin-left: 8px; }
.builder .catalog-list { max-height: 300px; }
.builder h3 { margin: 14px 0 8px; font-size: 16px; }
.course-order {
  margin: 0;
  padding: 8px 8px 8px 34px;
  min-height: 72px;
  border: 2px dashed #9db4d3;
  border-radius: 8px;
  background: #f4f8fe;
}
.course-item {
  margin: 4px 0;
  padding: 6px 8px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--card);
}
.course-item.dragging { opacity: 0.5; }
.course-item .row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.course-item .name { flex: 1 1 140px; overflow-wrap: anywhere; }
.course-item .name small { display: block; color: var(--muted); }
"""

# Plain string, not part of the page f-string, so braces need no doubling.
CATALOG_SCRIPT = """
document.querySelectorAll(".catalog").forEach((catalog) => {
  const field = (name) => catalog.querySelector(`[data-filter="${name}"]`);
  const items = Array.from(catalog.querySelectorAll(".catalog-item"));
  function apply() {
    const words = field("text").value.toLowerCase().split(/\\s+/).filter(Boolean);
    const author = field("author").value;
    const tag = field("tag").value;
    let shown = 0;
    items.forEach((item) => {
      const match = words.every((word) => item.dataset.search.includes(word))
        && (!author || item.dataset.author === author)
        && (!tag || JSON.parse(item.dataset.tags).includes(tag));
      item.hidden = !match;
      if (match) shown += 1;
    });
    catalog.querySelector(".catalog-count").textContent = shown
      ? `${shown} of ${items.length} modules`
      : "No module matches. Try another word or reset the filters.";
  }
  ["text", "author", "tag"].forEach((name) => field(name).addEventListener("input", apply));
  catalog.querySelector(".catalog-reset").addEventListener("click", () => {
    ["text", "author", "tag"].forEach((name) => { field(name).value = ""; });
    apply();
    field("text").focus();
  });
  apply();
});
"""
 
 
COURSE_SCRIPT = """
(() => {
  const builder = document.querySelector(".builder");
  const list = builder.querySelector(".course-order");
  const form = list.closest("form");
  const status = builder.querySelector(".course-status");
  const entries = Array.from(builder.querySelectorAll(".catalog-item"));
  let dragged = null;  // the course entry being moved or added
  let origin = null;   // where it was before, to undo a cancelled drag
  let dropped = false;

  function report(text) {
    const count = list.children.length;
    status.textContent = `${text} ${count ? `${count} in this course.` : "No modules in this course yet."}`.trim();
  }
  function button(text, label, action) {
    const element = document.createElement("button");
    element.type = "button";
    element.className = "secondary small-btn";
    element.textContent = text;
    element.setAttribute("aria-label", label);
    element.addEventListener("click", action);
    return element;
  }
  function startDrag(event, item) {
    dragged = item;
    origin = item.parentNode ? { next: item.nextElementSibling } : null;
    dropped = false;
    event.dataTransfer.effectAllowed = "copyMove";
    event.dataTransfer.setData("text/plain", item.dataset.title);  // Firefox needs data to drag
    item.classList.add("dragging");
  }
  function endDrag() {
    if (!dragged) return;
    dragged.classList.remove("dragging");
    if (dropped) {
      report(`${dragged.dataset.title} is now number ${Array.from(list.children).indexOf(dragged) + 1}.`);
    } else if (origin) {
      list.insertBefore(dragged, origin.next);
    } else {
      dragged.remove();
    }
    dragged = null;
  }
  function createItem(file) {
    const entry = entries.find((element) => element.dataset.file === file);
    const title = entry ? entry.dataset.title : file;
    const item = document.createElement("li");
    item.className = "course-item";
    item.draggable = true;
    item.dataset.title = title;
    const field = document.createElement("input");
    field.type = "hidden";
    field.name = "modules";
    field.value = file;
    const name = document.createElement("span");
    name.className = "name";
    name.textContent = title;
    const small = document.createElement("small");
    small.textContent = file;
    name.append(small);
    const move = (step) => (event) => {
      const other = step < 0 ? item.previousElementSibling : item.nextElementSibling;
      if (!other) return;
      if (step < 0) other.before(item); else other.after(item);
      event.currentTarget.focus();
      report(`${title} is now number ${Array.from(list.children).indexOf(item) + 1}.`);
    };
    const row = document.createElement("div");
    row.className = "row";
    row.append(field, name,
      button("Up", `Move ${title} up`, move(-1)),
      button("Down", `Move ${title} down`, move(1)),
      button("Remove", `Remove ${title}`, () => {
        item.remove();
        report(`${title} removed.`);
        status.focus();
      }));
    item.append(row);
    item.addEventListener("dragstart", (event) => startDrag(event, item));
    item.addEventListener("dragend", endDrag);
    return item;
  }

  entries.forEach((entry) => {
    entry.addEventListener("dragstart", (event) => startDrag(event, createItem(entry.dataset.file)));
    entry.addEventListener("dragend", endDrag);
    entry.querySelector(".add-module").addEventListener("click", () => {
      list.append(createItem(entry.dataset.file));
      report(`${entry.dataset.title} added.`);
    });
  });
  list.addEventListener("dragover", (event) => {
    if (!dragged) return;
    event.preventDefault();
    const next = Array.from(list.children).find((item) => {
      const box = item.getBoundingClientRect();
      return item !== dragged && event.clientY < box.top + box.height / 2;
    });
    list.insertBefore(dragged, next || null);
  });
  list.addEventListener("drop", (event) => {
    if (!dragged) return;
    event.preventDefault();
    dropped = true;
  });
  form.addEventListener("submit", (event) => {
    if (list.children.length) return;
    event.preventDefault();
    status.textContent = "Add at least one module before saving.";
    status.focus();
  });
  JSON.parse(list.dataset.modules).forEach((file) => list.append(createItem(file)));
  report("");
})();
"""


@dataclass(frozen=True)
class CourseDraft:
    """Content of the course form: an opened course, or input that could not be saved."""

    title: str
    theme: str
    modules: list[str]
    filename: str
    editing: bool


def _list_files(folder: Path, pattern: str) -> list[str]:
    if not folder.exists():
        return []
    return sorted(path.name for path in folder.glob(pattern) if path.is_file())
 
 
def _get_field(form: dict[str, list[str]], name: str, default: str = "") -> str:
    return (form.get(name, [default])[0] or default).strip()
 
 
def _renderers() -> list[str]:
    """Available renderers, default first. The UI container has Marp but no Docker."""
    return ["docker", "local"] if shutil.which("docker") else ["local"]
 
 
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
        f'<section class="result {css}" role="status">'
        f"<h3>{escape(title)}</h3>"
        f"<pre>{escape(details)}</pre>"
        "</section>"
    )
 
 
def _safe_upload_name(raw: str | None) -> str:
    """Return a safe file name for an uploaded file or raise ValueError.
 
    Browsers send a name we do not control. Only the last part is used (no
    folders), characters that Windows does not allow are replaced, and only
    .md files are accepted.
    """
    name = (raw or "").replace("\\", "/").split("/")[-1].strip()
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "_", name)
    if not name or name.startswith(".") or len(name) > 150:
        raise ValueError("invalid file name")
    if not name.lower().endswith(".md"):
        raise ValueError("not a Markdown (.md) file")
    return name
 
 
def _parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, list[str]], list[tuple[str, bytes]]]:
    """Split a multipart/form-data request into text fields and uploaded files."""
    header = b"Content-Type: " + content_type.encode("latin-1", errors="replace") + b"\r\nMIME-Version: 1.0\r\n\r\n"
    message = BytesParser(policy=HTTP).parsebytes(header + body)
    if not message.is_multipart():
        raise ValueError("The request is not a valid form upload.")
    fields: dict[str, list[str]] = {}
    files: list[tuple[str, bytes]] = []
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        payload = part.get_payload(decode=True) or b""
        filename = part.get_filename()
        if filename is not None:
            if filename or payload:  # an empty file input sends an empty part
                files.append((filename, payload))
        else:
            fields.setdefault(name, []).append(payload.decode("utf-8", errors="replace"))
    return fields, files
 
 
def _upload_modules(form: dict[str, list[str]], files: list[tuple[str, bytes]],
                    modules_dir: Path) -> tuple[bool, str, str]:
    """Import uploaded Markdown files as modules. One bad file never stops the others."""
    if not files:
        return False, "Upload failed", "Please choose at least one Markdown (.md) file."
    author = _get_field(form, "author") or None
    version = _get_field(form, "version", "1.0") or "1.0"
    tags = _as_tags(_get_field(form, "tags"))
    lines: list[str] = []
    imported = failed = 0
    for raw_name, data in files:
        label = (raw_name or "").replace("\\", "/").split("/")[-1] or "(no name)"
        try:
            name = _safe_upload_name(raw_name)
            label = name
            if len(data) > MAX_FILE_BYTES:
                raise ValueError(f"file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
            target = import_text(name, data, author, version, tags, modules_dir)
            imported += 1
            lines.append(f"OK      {label} -> {target.name}")
        except Exception as error:  # noqa: BLE001
            failed += 1
            message = str(error).replace(f"{modules_dir}{os.sep}", "")
            if isinstance(error, MissingMetadataError):
                message += f" Fill in the {error.field} field and upload again."
            lines.append(f"FAILED  {label} -> {message}")
    lines.append(f"\n{imported} imported, {failed} failed")
    return failed == 0, "Upload completed", "\n".join(lines)
 
 
def _download_path(kind: str, name: str) -> Path | None:
    """Return the file for a download link, or None. Only plain file names are allowed."""
    if kind not in DOWNLOADS:
        return None
    suffix, _ = DOWNLOADS[kind]
    folder = {"output": OUTPUT_PATH, "modules": MODULES_PATH}[kind]
    if not name or name != Path(name).name or "\\" in name or name.startswith("."):
        return None
    if not name.lower().endswith(suffix):
        return None
    path = folder / name
    return path if path.is_file() else None
 
 
def _module_lines(form: dict[str, list[str]]) -> list[str]:
    """Module filenames in order, from repeated fields or one filename per line."""
    return [line.strip() for value in form.get("modules", []) for line in value.splitlines() if line.strip()]


def _form_draft(form: dict[str, list[str]], editing: bool) -> CourseDraft:
    return CourseDraft(_get_field(form, "title"), _get_field(form, "theme", "fhtw"),
                       _module_lines(form), _get_field(form, "filename"), editing)


def _load_draft(filename: str) -> CourseDraft:
    """Open a course from Courses/ for editing, or raise an error."""
    if filename not in _list_files(COURSES_PATH, "*.y*ml"):
        raise ValueError(f"Course does not exist: {filename}")
    course = load_manifest(COURSES_PATH / filename)
    for module in course["modules"]:
        if module.parent != MODULES_PATH.resolve():
            raise ValueError(f"{filename} uses a module outside Modules/ and can only be edited as a file: {module}")
    return CourseDraft(course["title"], course["theme"], [module.name for module in course["modules"]], filename, True)


def _execute(action: str, form: dict[str, list[str]]) -> tuple[bool, str, str]:
    try:
        if action == "create-course":
            output_file = create_course(
                _get_field(form, "title"),
                _module_lines(form),
                _get_field(form, "theme", "fhtw"),
                filename=_get_field(form, "filename") or None,
            )
            return True, "Course created", f"{output_file}\nUse this manifest in Validate Manifest or Build PDF."
 
        if action == "update-course":
            output_file = create_course(
                _get_field(form, "title"),
                _module_lines(form),
                _get_field(form, "theme", "fhtw"),
                filename=_get_field(form, "filename"),
                update=True,
            )
            return True, "Course saved", f"{output_file}\nBuild the PDF again to include the changes."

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
            renderer = _get_field(form, "renderer", _renderers()[0])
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
 
 
def _filter_options(values: list[str]) -> str:
    """Options for a filter list; spellings that differ only in case are one entry."""
    unique: dict[str, str] = {}
    for value in values:
        unique.setdefault(value.lower(), value)
    return "".join(f'<option value="{escape(key)}">{escape(unique[key])}</option>' for key in sorted(unique))


def _render_catalog_item(module: ModuleInfo, builder: bool) -> str:
    tags = "".join(f'<span class="tag">{escape(tag)}</span>' for tag in module.tags) or "No tags"
    problem = f'<p class="problem">{escape(module.problem)}</p>' if module.problem else ""
    search = " ".join([module.title, module.author, *module.tags]).lower()
    tag_keys = json.dumps([tag.lower() for tag in module.tags])
    builder_data = add_button = ""
    if builder:
        builder_data = f' draggable="true" data-file="{escape(module.filename)}" data-title="{escape(module.title)}"'
        add_button = f'<button type="button" class="small-btn add-module" aria-label="Add {escape(module.title)}">Add</button>'
    return (
        f'<li class="catalog-item"{builder_data} data-search="{escape(search)}"'
        f' data-author="{escape(module.author.lower())}" data-tags="{escape(tag_keys)}">{add_button}'
        f"<strong>{escape(module.title)}</strong>"
        f'<a class="dl" href="/download/modules/{quote(module.filename)}"'
        f' aria-label="Download {escape(module.title)}">download</a>'
        f"<p>Author: {escape(module.author or 'not set')} · Version: {escape(module.version or 'not set')}"
        f" · File: {escape(module.filename)}</p>"
        f"<p>{tags}</p>{problem}</li>"
    )


def _render_catalog(modules: list[ModuleInfo], builder: bool = False) -> str:
    """Searchable module list, with Add buttons in the course builder; filtering happens in the browser (CATALOG_SCRIPT)."""
    if not modules:
        return '<p class="module-list-empty">No modules yet. Create, upload or import one first.</p>'
    authors = _filter_options([module.author for module in modules if module.author])
    tags = _filter_options([tag for module in modules for tag in module.tags])
    return f"""<div class="catalog">
            <label>Search title, author or tag<input type="search" data-filter="text" placeholder="java"></label>
            <div class="inline">
              <label>Author<select data-filter="author"><option value="">All authors</option>{authors}</select></label>
              <label>Tag<select data-filter="tag"><option value="">All tags</option>{tags}</select></label>
            </div>
            <button type="button" class="secondary catalog-reset">Reset filters</button>
            <p class="help catalog-count" role="status"></p>
            <ul class="catalog-list">{"".join(_render_catalog_item(module, builder) for module in modules)}</ul>
          </div>"""


def _render_course_form(draft: CourseDraft, modules: list[ModuleInfo]) -> str:
    themes = {"fhtw": "FHTW (default)"}
    themes.update((f"../Theme/{name}", name) for name in _list_files(BASE_DIR / "Theme", "*.css") if name != "your.css")
    themes.setdefault(draft.theme, draft.theme)  # keep a theme from elsewhere when editing
    theme_options = "".join(
        f'<option value="{escape(value)}"{" selected" if value == draft.theme else ""}>{escape(label)}</option>'
        for value, label in themes.items()
    )
    filename = escape(draft.filename)
    if draft.editing:
        heading, action, submit = f"Edit Course: {filename}", "update-course", "Save Changes"
        filename_field = f'<input type="hidden" name="filename" value="{filename}">'
        note = 'Saving replaces the manifest, including any comments in it. <a href="/">Cancel editing</a>'
    else:
        heading, action, submit = "Create Course", "create-course", "Create Course"
        filename_field = (f'<label>Filename (optional)<input name="filename" value="{filename}"'
                          ' placeholder="my-course.yaml"></label>')
        note = "Saves a new manifest in Courses/ without copying modules."
    return f"""<h2>{heading}</h2>
          <div class="builder">
            <h3>1. Choose modules</h3>
            {_render_catalog(modules, builder=True)}
            <form method="post" action="/run/{action}">
              <h3>2. Arrange the course</h3>
              <p class="help">Drag modules into the list, or use Add. Drag entries or use Up and Down to change the order.</p>
              <ol class="course-order" aria-label="Modules in teaching order" data-modules="{escape(json.dumps(draft.modules))}"></ol>
              <p class="help course-status" role="status" tabindex="-1"></p>
              <label>Course title<input name="title" value="{escape(draft.title)}" required></label>
              {filename_field}
              <label>Theme<select name="theme">{theme_options}</select></label>
              <button type="submit">{submit}</button>
              <p class="help">{note}</p>
            </form>
          </div>"""


def _render_page(result_html: str = "", draft: CourseDraft | None = None, active: str = "create-module") -> str:
    catalog = list_modules(MODULES_PATH)
    course_form = _render_course_form(draft or CourseDraft("", "fhtw", [], "", False), catalog)
    manifests = _list_files(COURSES_PATH, "*.y*ml")
    imports = _list_files(BASE_DIR / "Import", "*.md")
    modules = _list_files(MODULES_PATH, "*.md")
    pdfs = _list_files(OUTPUT_PATH, "*.pdf")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    manifest_options = "".join(
        f"<option value=\"Courses/{escape(name)}\"></option>" for name in manifests
    )
    import_options = "".join(
        f"<option value=\"Import/{escape(name)}\"></option>" for name in imports
    )
    if modules:
        modules_html = "<ul class=\"module-list\">" + "".join(
            f'<li>{escape(name)} <a class="dl" href="/download/modules/{quote(name)}">download</a></li>'
            for name in modules
        ) + "</ul>"
    else:
        modules_html = "<p class=\"module-list-empty\">No modules found.</p>"
    if pdfs:
        pdfs_html = "<ul class=\"module-list\">" + "".join(
            f'<li>{escape(name)} <a class="dl" href="/download/output/{quote(name)}">download</a></li>'
            for name in pdfs
        ) + "</ul>"
    else:
        pdfs_html = "<p class=\"module-list-empty\">No PDFs yet. Use Build PDF first.</p>"
    if manifests:
        courses_html = "<ul class=\"module-list\">" + "".join(
            f'<li>{escape(name)} <a class="dl" href="/?edit={quote(name)}">edit</a></li>' for name in manifests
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
 
    {result_html}

    <datalist id="manifests">{manifest_options}</datalist>
    <datalist id="imports">{import_options}</datalist>
 
    <section class="layout">
      <aside class="card action-menu">
        <h2>Actions</h2>
        <button class="action-btn active" type="button" data-action-target="create-module">Create Module</button>
        <button class="action-btn" type="button" data-action-target="search-modules">Search Modules</button>
        <button class="action-btn" type="button" data-action-target="upload">Upload Files</button>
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
 
        <article class="card action-card" data-action-card="search-modules">
          <h2>Search Modules</h2>
          {_render_catalog(catalog)}
        </article>

        <article class="card action-card" data-action-card="upload">
          <h2>Upload Markdown Files</h2>
          <form method="post" action="/upload" enctype="multipart/form-data">
            <div class="dropzone" id="dropzone">
              <p>Drag .md files here or click to choose them</p>
              <input type="file" name="files" accept=".md,text/markdown" multiple required>
            </div>
            <label>Author (if the file has none)<input name="author"></label>
            <div class="inline">
              <label>Version<input name="version" value="1.0"></label>
              <label>Tags (CSV, if missing)<input name="tags" placeholder="java, oop"></label>
            </div>
            <button type="submit">Upload and Import</button>
            <p class="help">Each file becomes a module. Your text is never changed, missing metadata is added, and existing modules are never overwritten. No folder on your computer is needed.</p>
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
          {course_form}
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
                  {"".join(f'<option value="{name}">{name}</option>' for name in _renderers())}
                </select>
              </label>
              <label>Marp binary<input name="marp" value="marp"></label>
            </div>
            <label class="checkbox"><input name="prepare_only" type="checkbox" value="on">Prepare only (no PDF)</label>
            <button type="submit">Start Build</button>
            <p class="help">Creates a PDF. Download it from "Generated PDFs" on the right. In prepare-only mode only build files are created.</p>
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
          <h2>Generated PDFs</h2>
          <p class="help">Found in output/: {len(pdfs)}</p>
          {pdfs_html}
        </article>
 
        <article class="card">
          <h2>Available Courses</h2>
          <p class="help">Found in Courses/: {len(manifests)}</p>
          {courses_html}
        </article>
      </aside>
    </section>
 
    <p class="footer">Updated: {escape(timestamp)}</p>
  </main>
  <script>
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
 
    const dropzone = document.getElementById("dropzone");
    ["dragenter", "dragover"].forEach((name) => dropzone.addEventListener(name, () => dropzone.classList.add("over")));
    ["dragleave", "drop"].forEach((name) => dropzone.addEventListener(name, () => dropzone.classList.remove("over")));
    activate("{active}");
    {CATALOG_SCRIPT}
    {COURSE_SCRIPT}
  </script>
</body>
</html>
"""
 
 
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._handle_page(parse_qs(parsed.query))
        elif parsed.path.startswith("/download/"):
            self._handle_download(parsed.path.removeprefix("/download/"))
        else:
            self.send_error(404, "Not found")
 
    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/upload":
            self._handle_upload()
            return
        if not parsed.path.startswith("/run/"):
            self.send_error(404, "Not found")
            return
        action = parsed.path.removeprefix("/run/")
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        form = parse_qs(raw)
        ok, title, details = _execute(action, form)
        result_html = _render_result(ok, title, details)
        if action in ("create-course", "update-course"):
            # Keep what was entered when saving failed.
            draft = None if ok else _form_draft(form, action == "update-course")
            self._send_html(_render_page(result_html, draft, "create-course"))
            return
        self._send_html(_render_page(result_html))

    def _handle_page(self, query: dict[str, list[str]]):
        if "edit" not in query:
            self._send_html(_render_page())
            return
        try:
            draft = _load_draft(query["edit"][0])
        except Exception as error:  # noqa: BLE001
            self._send_html(_render_page(_render_result(False, "Course cannot be edited", str(error))))
            return
        self._send_html(_render_page(draft=draft, active="create-course"))

    def _handle_upload(self):
        content_type = self.headers.get("Content-Type", "")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if not content_type.startswith("multipart/form-data") or length <= 0:
            self._send_html(_render_page(_render_result(False, "Upload failed", "Please use the upload form.")), 400)
            return
        if length > MAX_UPLOAD_BYTES:
            self.close_connection = True  # the body is not read
            limit = MAX_UPLOAD_BYTES // (1024 * 1024)
            self._send_html(_render_page(_render_result(False, "Upload failed", f"The upload is larger than {limit} MB.")), 413)
            return
        try:
            fields, files = _parse_multipart(content_type, self.rfile.read(length))
            ok, title, details = _upload_modules(fields, files, MODULES_PATH)
        except Exception as error:  # noqa: BLE001
            ok, title, details = False, "Upload failed", str(error)
        self._send_html(_render_page(_render_result(ok, title, details)))
 
    def _handle_download(self, rest: str):
        kind, _, name = rest.partition("/")
        path = _download_path(kind, unquote(name))
        if path is None:
            self.send_error(404, "File not found")
            return
        self._send_bytes(path.read_bytes(), DOWNLOADS[kind][1], path.name)
 
    def _send_bytes(self, payload: bytes, content_type: str, filename: str):
        fallback = filename.encode("ascii", errors="replace").decode("ascii").replace('"', "_")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Content-Disposition", f"attachment; filename=\"{fallback}\"; filename*=UTF-8\'\'{quote(filename)}")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)
 
    def _send_html(self, html: str, status: int = 200):
        payload = html.encode("utf-8")
        self.send_response(status)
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
 