"""Build the isolated MkSlides prototype from chapter 6 of the existing deck."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import quote, urljoin

from playwright.sync_api import sync_playwright

PILOT = Path(__file__).resolve().parent
REPO = PILOT.parents[1]
DECK = "Programmierenskript_1.Semester"
LECTURE = "01_Programmieren_Vorlesung"
PDF = "ProgrammierenSkript_1Semester.pdf"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", default=shutil.which("chromium"),
                        help="Path to a working Chromium executable used by both renderers")
    parser.add_argument("--mmdc", default="mmdc")
    args = parser.parse_args()
    if not args.chromium:
        parser.error("Provide a Chromium executable via --chromium.")
    output = PILOT / "build"
    scripts = REPO / "scripts"
    source = (scripts / LECTURE / f"{DECK}.md").read_text(encoding="utf-8")
    start = re.search(r"(?m)^# Kapitel 6\s*\n", source).start()
    end = re.search(r"(?m)^# Kapitel 7\s*\n", source).start()
    chapter = re.sub(r"\n---\s*$", "", source[start:end]).strip()
    supplement = (PILOT / "inheritance.mermaid.md").read_text(encoding="utf-8")
    with TemporaryDirectory() as working_dir:
        work = Path(working_dir)
        lecture = work / "slides" / LECTURE
        lecture.mkdir(parents=True)
        for img in re.findall(r'src="(img/[^"]+)"', chapter):
            target = lecture / img
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(scripts / LECTURE / img, target)
        puppeteer = work / "puppeteer.json"
        puppeteer_options = {
            "executablePath": args.chromium,
            "args": ["--no-sandbox", "--disable-setuid-sandbox"],
        }
        puppeteer.write_text(json.dumps(puppeteer_options), encoding="utf-8")

        def diagram(match):
            source_file = work / "inheritance.mmd"
            source_file.write_text(match.group(1), encoding="utf-8")
            svg = lecture / "img" / "inheritance.svg"
            subprocess.run(
                [args.mmdc, "-p", str(puppeteer), "-i", str(source_file), "-o", str(svg),
                 "--backgroundColor", "transparent"],
                check=True,
            )
            return '<img src="img/inheritance.svg" alt="UML: Animal, Dog und Bird" width="55%" />'

        rendered = re.sub(r"(?ms)^```mermaid\s*\n(.*?)^```$", diagram, supplement)
        (lecture / f"{DECK}.md").write_text(f"{chapter}\n\n---\n\n{rendered}", encoding="utf-8")
        site = work / "site"
        # MkSlides outputs index.html for a single deck; restore the legacy URL exactly.
        executable = Path(sys.executable).with_name("mkslides")
        subprocess.run([str(executable), "build", "-f", str(PILOT / "mkslides.yml"),
                        "-d", str(site / LECTURE), str(lecture)], check=True)
        built = site / LECTURE
        entry = built / f"{DECK}.html"
        (built / "index.html").rename(entry)
        shutil.copytree(lecture / "img", built / "img", dirs_exist_ok=True)
        shutil.copytree(scripts / "_assets", site / "_assets")
        (site / "pdfdownloads").mkdir()
        (site / ".nojekyll").touch()
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=work)) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/site/{LECTURE}/{quote(entry.name)}"
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(executable_path=args.chromium)
                    page = browser.new_page(viewport={"width": 1280, "height": 900})
                    page.goto(f"{url}#/0/1", wait_until="load")
                    page.wait_for_function("window.Reveal?.isReady()")
                    assert page.evaluate("Reveal.getIndices().v") == 1, "Vertical deep link did not open"
                    assert page.locator('.reveal section.stack').count() > 0
                    page.goto(url + "?print-pdf", wait_until="load")
                    page.wait_for_selector(".pdf-page", state="attached")
                    page.evaluate("document.fonts.ready")
                    page.evaluate("Promise.all(Array.from(document.images, image => image.decode()))")
                    pages = page.locator(".pdf-page").count()
                    assert pages > 10, "The chapter did not render as a complete deck"
                    assert page.locator('.pdf-page img[src$="inheritance.svg"]').count() == 1
                    # Let Reveal size its print layout; scale its unbroken pages uniformly onto A4.
                    page.pdf(path=site / "pdfdownloads" / PDF, format="A4", landscape=True,
                             print_background=True, prefer_css_page_size=False)
                    pdf_link = page.locator(f'a[href="../pdfdownloads/{PDF}"]').first
                    assert pdf_link.count() == 1, "The PDF download link was not rendered"
                    assert page.request.get(urljoin(url, pdf_link.get_attribute("href"))).ok
                    browser.close()
            finally:
                server.shutdown()
        if output.exists():
            shutil.rmtree(output)
        shutil.copytree(site, output)
    print(f"Built {pages} Reveal print pages, HTML and PDF in {output}")


if __name__ == "__main__":
    main()
