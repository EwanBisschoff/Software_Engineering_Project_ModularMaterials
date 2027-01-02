"""Create a course manifest referencing existing modules in teaching order."""

import argparse
import os
from pathlib import Path
import re
import sys

import yaml

if __package__:
    from .compose_course import BASE_DIR, MODULES_DIR, parse_course
else:
    from compose_course import BASE_DIR, MODULES_DIR, parse_course

COURSES_DIR = BASE_DIR / "Courses"


def create_course(title, modules, theme="fhtw", *, courses_dir=None, modules_dir=None, filename=None, update=False):
    """Validate before writing. Only update=True replaces a course, and it must already exist."""
    courses_dir = Path(courses_dir if courses_dir is not None else COURSES_DIR).resolve()
    modules_dir = Path(modules_dir if modules_dir is not None else MODULES_DIR).resolve()
    if not isinstance(title, str) or not title.strip():
        raise ValueError("The course title must be a non-empty string.")
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "course"
    filename = filename if filename is not None else slug + ".yaml"
    if update:
        if Path(filename).name != filename or not re.search(r"\.ya?ml$", filename) or not (courses_dir / filename).is_file():
            raise ValueError(f"Course does not exist: {filename}")
    elif not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.ya?ml", filename):
        raise ValueError("Filename must be a lowercase YAML filename, e.g. my-course.yaml.")
    target = courses_dir / filename
    if not isinstance(modules, (list, tuple)) or not modules:
        raise ValueError("Choose at least one module in teaching order.")
    references = []
    for module in modules:
        if not isinstance(module, str) or not module or Path(module).name != module or not module.endswith(".md"):
            raise ValueError("Modules must be Markdown filenames from Modules/.")
        path = (modules_dir / module).resolve()
        if not path.is_relative_to(modules_dir):
            raise ValueError("Module must be inside Modules/.")
        references.append({"path": Path(os.path.relpath(path, courses_dir)).as_posix()})
    data = {"title": title.strip(), "theme": theme, "modules": references}
    parse_course(data, target, modules_dir)
    if not update and target.exists():
        raise FileExistsError(f"A course named {filename} already exists. Choose another filename or edit that course.")
    courses_dir.mkdir(parents=True, exist_ok=True)
    # An update is written to a second file first, so a failed write cannot damage the course.
    written = target.with_name(target.name + ".tmp") if update else target
    with written.open("w" if update else "x", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle, allow_unicode=True, sort_keys=False)
    if update:
        written.replace(target)
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title", help="Course title")
    parser.add_argument("modules", nargs="+", help="Filenames in Modules/, in teaching order")
    parser.add_argument("--theme", default="fhtw", help="fhtw (default) or CSS path relative to the new manifest")
    parser.add_argument("--filename", help="Optional filename in Courses/, e.g. my-course.yaml")
    args = parser.parse_args(argv)
    try:
        print(f"Course created: {create_course(args.title, args.modules, args.theme, filename=args.filename)}")
    except (ValueError, OSError, UnicodeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
