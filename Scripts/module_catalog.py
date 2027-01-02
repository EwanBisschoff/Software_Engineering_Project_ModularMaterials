"""List the modules in a folder together with their front matter metadata."""

from dataclasses import dataclass
from pathlib import Path

import yaml

try:
    from Scripts.import_module import first_heading, split_front_matter
except ModuleNotFoundError:
    from import_module import first_heading, split_front_matter


@dataclass(frozen=True)
class ModuleInfo:
    filename: str
    title: str
    author: str = ""
    version: str = ""
    tags: tuple[str, ...] = ()
    problem: str = ""  # why the metadata could not be read


def _text(value):
    return "" if value is None else str(value).strip()


def read_module(path):
    """Return the metadata of one module. A broken file is reported, never raised."""
    path = Path(path)
    try:
        front, body = split_front_matter(path.read_text(encoding="utf-8-sig"))
        meta = yaml.safe_load("".join(front or [])) or {}
        if not isinstance(meta, dict):
            raise ValueError("The front matter must be a YAML mapping.")
    except (OSError, ValueError, yaml.YAMLError) as error:
        return ModuleInfo(path.name, path.stem, problem=f"Metadata could not be read: {error}")
    tags = meta.get("tags") or []
    if not isinstance(tags, list):
        tags = str(tags).split(",")
    return ModuleInfo(
        filename=path.name,
        title=_text(meta.get("title")) or first_heading(body) or path.stem,
        author=_text(meta.get("author")),
        version=_text(meta.get("version")),
        tags=tuple(filter(None, map(_text, tags))),
    )


def list_modules(folder):
    """Return all modules directly inside folder, sorted by title."""
    modules = [read_module(path) for path in Path(folder).glob("*.md") if path.is_file()]
    return sorted(modules, key=lambda module: (module.title.casefold(), module.filename))
