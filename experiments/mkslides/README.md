# MkSlides migration pilot

Render chapter 6 (“Vererbung”) from the first-semester programming deck.
This is an isolated experiment: it does not change `docs/`, GitHub Pages,
the production workflow, or the lecture source. The build reuses the course
theme and CSS, copies the two existing chapter images, and renders the
Mermaid class diagram from its Markdown fence to an SVG during the build.

## Run locally

Prerequisites: Python 3.12+, Node.js 22+ (with npm), and Chromium. Run
from the repository root in an environment where running a headless browser
without its process sandbox is appropriate.

```sh
python3 -m venv .venv-mkslides
. .venv-mkslides/bin/activate
pip install -r experiments/mkslides/requirements.txt
PUPPETEER_SKIP_DOWNLOAD=1 npm install --prefix .venv-mkslides/tools \
    --no-audit --no-fund @mermaid-js/mermaid-cli@11.12.0
python experiments/mkslides/build.py \
    --chromium /path/to/chromium \
    --mmdc "$PWD/.venv-mkslides/tools/node_modules/.bin/mmdc"
python -m http.server 8000 --directory experiments/mkslides/build
```

- [HTML slides](http://localhost:8000/01_Programmieren_Vorlesung/Programmierenskript_1.Semester.html#/0/1)
- [A4 landscape PDF](http://localhost:8000/pdfdownloads/ProgrammierenSkript_1Semester.pdf)

The static directory can be served under a URL prefix, like GitHub Pages. The
pilot preserves the relative HTML and PDF paths and tests navigation to a
nested slide. Existing slide numbers and deep links from the full deck cannot
be validated using a standalone chapter; compare them before a migration.
Generated output is ignored. Do not copy this chapter-only output to the
production Pages directory.
