# ModularMaterials

Create reusable Markdown learning modules, arrange them in YAML courses, and
build consistently themed Marp PDFs with shared images.

## Quick start: build the example PDF

With Docker Desktop/the Docker engine running:

```sh
docker compose run --build --rm marp
```

This builds `Courses/shared-assets-demo.yaml` and writes
`output/shared-assets-and-fhtw-design.pdf`. It demonstrates **US-3.1
(FHTW-CI-Grundtheme)** and **US-1.3 (Gemeinsame Assets)**: two modules use the
same centrally stored diagram, with a shared theme, branding, footer and page
numbers. Sources are mounted read-only; `build/` and `output/` are writable.
Generated files are ignored by Git.

Build your own course with the same Docker workflow:

```sh
docker compose run --build --rm marp Courses/example-course.yaml --renderer local
```

`local` here means Marp runs inside the container. No local Python, Node.js or
Chrome installation is needed. Use the exact directory capitalization shown
in the repository, particularly `Modules/`, `Courses/`, `Templates/` and `Theme/`.

### Local installation

Requires Python 3.12+, Node.js 20+, and Chrome/Chromium or Edge supported by Marp.
Install the Python requirements and the repository's locked Marp dependency:

```sh
python -m pip install -r requirements.txt
npm ci --prefix "Marp Vorlage von Rea"
```

Windows PowerShell:

```powershell
python Scripts/build_course.py Courses/shared-assets-demo.yaml --renderer local --marp ".\Marp Vorlage von Rea\node_modules\.bin\marp.cmd"
```

Linux/macOS:

```sh
python Scripts/build_course.py Courses/shared-assets-demo.yaml --renderer local --marp "./Marp Vorlage von Rea/node_modules/.bin/marp"
```

If `marp` is already on PATH, omit `--marp`. Alternatively, install only the
Python requirements and use the Docker renderer:

```sh
docker compose build marp
python Scripts/build_course.py Courses/shared-assets-demo.yaml
```

The default renderer uses the locally built `modularmaterials-marp` image.
Commands above run from the repository root. The script also works from another
directory when given correct script, manifest and executable paths.

## Simple UI for all scripts

The repository includes a minimal browser UI that covers all user-facing scripts:

- `create_course.py` (create and edit courses: title, ordered modules, per-course theme)
- `create_module.py`
- `import_module.py` (single file and full `Import/` batch)
- `compose_course.py`
- `build_course.py`

It also offers a module search, see [Search modules (US-5.1)](#search-modules-us-51),
and a course builder, see [Build and edit a course by clicking (US-5.2)](#build-and-edit-a-course-by-clicking-us-52).

Start it locally:

```sh
python Scripts/ui_server.py
# runs on port 8001
# or choose another port if 8001 is in use
python Scripts/ui_server.py --port 8002
```

Then open `http://127.0.0.1:8001`.

Or start it in Docker:

```sh
docker compose up --build ui
```

The Docker UI runs on `http://127.0.0.1:8000`. **Build PDF** offers the `docker`
renderer only where Docker is installed. Inside the container it uses `local`,
the Marp installation of the container.

The UI writes to the same project folders (`Modules/`, `build/`, `output/`,
`Import/done/`) and shows success/error output directly after each action.

## Search modules (US-5.1)

Open the browser UI and choose **Search Modules** to find reusable modules:

- **Search** matches title, author and tags while you type. With several words,
  every word has to match, e.g. `daniela java`.
- **Author** and **Tag** filters can be combined with the search.
- Every module shows its title, author, version, tags and filename, plus a
  download link.

The metadata comes from the front matter of the files in `Modules/`. A module
without a title is listed under its first `# heading` or its filename. Missing
authors and versions are shown as "not set". A module with broken front matter
stays in the list with an error message, so that it can be repaired.
`Scripts/module_catalog.py` reads the metadata.

## Build and edit a course by clicking (US-5.2)

No YAML is needed. Open the browser UI and choose **Create Course**:

1. Find modules with the same search and filters as in **Search Modules**. Drag a
   module into the course list, or press **Add**.
2. Put the modules in teaching order by dragging them, or with **Up** and **Down**.
   **Remove** takes a module out of the course, the module file stays.
3. Enter a title, optionally a filename and theme, and press **Create Course**.

The UI saves a validated manifest in `Courses/`. If saving fails, for example
because the filename is taken, the entered course stays in the form.

To change a course, press **edit** next to it under **Available Courses** and save
with **Save Changes**. This replaces the manifest and keeps its filename. Comments
in the YAML file are lost, and `id` or filename entries are saved as `path`
entries. Courses that use modules outside `Modules/`, or whose modules are
missing, cannot be opened in the builder; edit their YAML file instead.

## Shared images (US-1.3)

Store reusable images in `Assets/images/`. Each image path is relative to the
**module containing it**, never to the manifest or generated `build/` directory:

```markdown
![Course diagram](../Assets/images/module-reuse.svg)
```

Reference-style Markdown and HTML images also work:

```markdown
![Course diagram][diagram]

[diagram]: ../Assets/images/module-reuse.svg

<img src="../Assets/images/module-reuse.svg" alt="Course diagram" width="600">
```

Any number of modules can reference the same file. Edit that one file and
rebuild the affected courses. Paths with spaces can use `<../Assets/my image.png>`
in Markdown or URL encoding. Use forward slashes for cross-platform paths.

The builder validates local images before rendering and embeds them in the
generated Markdown/CSS. Moving modules into a combined course therefore does
not break their paths, and identical reference labels in different modules do
not select the wrong image. Original module and asset files remain unchanged.
Inline/reference images, HTML `img src`, and theme CSS `url(...)` resources are
supported. PNG/JPEG/GIF/WebP images keep Marp image modifiers. SVGs are embedded
as HTML images; use HTML `width`/`height` to size them rather than Marp background
modifiers. SVG files must be self-contained. HTML `srcset` is rejected with an
error; use one `src` per image.

For a missing image, the build exits with status 1 and reports the source module,
original reference and resolved file path. It does not invoke Marp. Images in
fenced/indented code blocks and inline code examples are not loaded. Remote
HTTP(S) URLs stay remote and require network access during rendering; the
local-file existence check does not validate remote availability. Prefer local
assets for reproducible, offline builds.

Validate images and prepare the combined Markdown/theme without starting Marp:

```sh
python Scripts/build_course.py Courses/shared-assets-demo.yaml --prepare-only
```

## Shared FHTW theme (US-3.1)

`Theme/your.css` declares the Marp theme `fhtw`. PDF builds use Marp's `bare`
template to avoid slideshow navigation/transition styles in print. All course builds select the theme and
set the course title, `paginate: true`, and the footer
`<course title> | FH Technikum Wien`. Module front matter is removed before
combining, so each module's metadata does not create extra slides or replace
course-wide metadata. The existing automatic overview slide is retained.

The theme provides a white background, the existing FHTW blue `#00689d`, dark
text, an Arial/Liberation Sans/Helvetica font stack, a reserved branding area,
a footer and page numbers on every normal slide. It reuses the repository's
supplied `Theme/images/fh_technikum_wien_bg+logo_gross.jpg`, displaying its logo
region with CSS. Theme image paths resolve relative to the CSS file and are
embedded during the build, so the theme works locally and in Docker without
hard-coded `/project/` asset paths. Existing `.columns` layouts remain supported.
The module generator's template also selects `fhtw` and pagination for previews;
register `Theme/your.css` as a custom theme in your editor if using a Marp preview.

**CI acceptance status:** implementation uses the supplied repository theme and
branding. No authoritative CI manual or recorded Requirements Engineer approval
is included in the repository. Formal acceptance for US-3.1 remains pending:
the Requirements Engineer must compare the rendered demo against the current
FHTW specifications for colors, fonts, logo clear space, footer and page numbers,
and record approval in issue #36. Do not treat this implementation as formal
approval. Update the shared CSS/assets if that review specifies different values.

## Create a module (US-1.1)

```sh
python Scripts/create_module.py
```

Or use Docker:

```sh
docker compose run --rm module-generator
```

The interactive generator asks for title, author, version (default `1.0`) and
comma-separated tags. Required metadata and at least one tag must be supplied.
It writes a new `.md` file into `Modules/` using `Templates/module_template.md`
and refuses to overwrite an existing module. Edit that file to add teaching
content and shared image references.

## Create a course and choose its theme (US-2.4)

A course is a YAML manifest referencing existing modules in teaching order.
Create one with the browser UI's **Create Course** action, or from the project root:

```sh
python Scripts/create_course.py "My course" shared-assets-demo.md shared-assets-reuse.md
python Scripts/create_course.py "Minimal course" shared-assets-demo.md --theme ../Theme/minimal.css
```

This saves `Courses/my-course.yaml` (or `minimal-course.yaml`) and refuses to
overwrite an existing file. Use `--filename another-name.yaml` to choose a filename.
At least one existing module is required; module sources are never copied.
In the UI, arrange the modules by clicking or dragging, see
[US-5.2](#build-and-edit-a-course-by-clicking-us-52).
After saving, select the new manifest in **Validate Manifest** or **Build PDF**.

Manifests accept an optional `theme` field; omitting it selects the existing FHTW
layout and branding. Explicit `theme: fhtw` does the same. For another design, use
`theme: ../Theme/minimal.css`, or another CSS path relative to the manifest.
Custom CSS must contain exactly one Marp declaration such as `/* @theme minimal */`.
Images in CSS resolve relative to the CSS file and are embedded during preparation.
Custom themes use the course title as footer and supply their own branding.
Missing or invalid theme files fail before rendering. Theme selection also works
with the older filename-list manifests. Add CSS files to `Theme/` to expose them
in the UI dropdown.

## Compose a course (US-1.2)

A manifest's ordered `modules` list defines the teaching order without copying
module sources. Modules can be reused in multiple courses:

```yaml
title: My course
modules:
  - id: shared-assets-demo
  - path: ../Modules/shared-assets-reuse.md
```

Save this in `Courses/my-course.yaml`. Each entry contains exactly one `id` or
`path`. An ID is a lowercase filename stem directly in `Modules/`, using letters,
digits and single hyphens. A path is relative to the manifest. Supply
`title`, `modules`, and optionally `theme`, with a non-empty title and list. Reorder the list to change
the course order. Duplicate YAML keys and missing modules are rejected.

Inspect ordered paths without building a PDF:

```sh
python Scripts/compose_course.py Courses/my-course.yaml
docker compose run --build --rm course-composer Courses/shared-assets-demo.yaml
```

`compose_course.py --modules-dir DIRECTORY` changes ID lookup. The Python
`Scripts.compose_course.load_course(path)` API returns the course title and an
ordered tuple of module paths. Existing US-2.1 filename-only manifests such as
`Courses/software-engineering.yml` remain supported by `build_course.py`;
their filenames resolve inside `Modules/`. Use path/ID entries for new courses.

## Tests

```sh
python -m unittest discover -s Tests -v
docker compose config --quiet
```

Tests cover course references, module search metadata, creating and editing courses in the UI, image resolution/reuse, missing-asset errors,
module metadata removal, theme selection and renderer error handling. For visual
verification, build the demo and inspect the logo, footer, page numbers and the
same diagram on both content slides. The historical `Marp Vorlage von Rea/`
sample remains in the repository; current course builds use the root `Theme/`,
`Assets/`, `build/` and `output/` directories.

## Team roles (Sprints 1-3)

- Fatma: Requirements Engineer / Tester
- Aylin: Requirements Engineer / Software Designer
- Daniela: Project Manager / Developer
- Ewan: Developer / DevOps Engineer



# Startup Linux:
systemctl --user start docker-desktop
docker compose up
docker compose run --rm module-generator

___RUN Script create_module.py:
python3 Scripts/create_module.py

___create_module should ask in the console:

    python3 Scripts/create_module.py
    === Create a New Learning Module ===
    Module title: 
    Author: 
    Version [1.0]: 
    Tags (comma-separated): 

    If Error: Title, author and version are required.


# Startup Windows in Powershell:
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
docker compose up

Run module generator (in a separate terminal)
docker compose run --rm module-generator

____RUN Script create_module.py:

python Scripts/create_module.py 
ODER
py Scripts/create_module.py

____create_module should ask in the console:

    === Create a New Learning Module ===
    Module title: 
    Author: 
    Version [1.0]: 
    Tags (comma-separated): 

    If Error: Title, author and version are required.

# FHTW Theme and Layout (US-3.1 / US-3.2)

The FHTW theme and layout classes are implemented in `Theme/your.css`.

Features:
- FHTW styling for generated slides
- Automatic page numbers
- Automatic overview slide from `##` headings
- Two-column layout using the `.columns` CSS class
- FHTW background image and logo
- PDF generation with Marp

## Run on Windows

Generate the course PDF:

```powershell
py Scripts/build_course.py courses/software-engineering.yml
```

The generated PDF is stored in:

```text
output/software-engineering.pdf
```

Open the generated PDF:

```powershell
start output\software-engineering.pdf
```

## Two-column layout

To create a two-column slide, use the following structure inside a Markdown module:

```html
<div class="columns">
<div>

### First column

Content for the first column.

</div>

<div>

### Second column

Content for the second column.

</div>
</div>
```

The `.columns` class automatically displays both sections next to each other.
## US-3.2 Layout Classes

The FHTW theme provides reusable layout classes for Marp slides.

### Title
Used for the first slide. It shows the FHTW background image and the title.

### Chapter
Use:

`<!-- _class: chapter -->`

Shows a chapter title in the center of the slide.

### Two Columns
Use the `.columns` class to display content in two columns.

### Code
Use:

`<!-- _class: code -->`

Displays code in a styled code box.

### Exercise
Use:

`<!-- _class: exercise -->`

Displays exercises in a separate styled area.


## Module Versioning (US-4.1)

Git is used to track module changes, including who changed a module, when it was changed and what was changed.

### Branching Convention

- `main`: Stable project version.
- `feature/us-X.X-description`: New features.
- `fix/description`: Bug fixes.
- Personal branches such as `fatma-us-4.1` are also supported.
- Changes are integrated into main through pull requests.

### Commit Convention

Commit messages should be short, clear and describe the changes.

Examples:

- `feat: add module versioning`
- `fix: correct module content`
- `docs: update module documentation`

### Module Versioning

Each Markdown module contains a version in its YAML frontmatter.

Example:

```yaml
version: "1.0"
```

- Increase to `1.1` for minor changes.
- Increase to `2.0` for major changes.

### Git Tags

Git tags connect module versions to specific commits.

Naming convention:

`module/<module-name>/v<version>`

Example:

`module/introduction-to-software-engineering/v1.0`

### Change History

The following commands show the history and changes of a module:

```bash
git log -- Modules/introduction-to-software-engineering.md
git log -p -- Modules/introduction-to-software-engineering.md
```

This allows course authors to track the author, date and content of each change.
