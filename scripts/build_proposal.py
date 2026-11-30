"""Compile the proposal's 8 pages into one PDF (build plan 11.2, task I4.3).

    python scripts/build_proposal.py            # writes docs/proposal/LaMP-proposal.pdf

Each docs/proposal/P<n>-*.md becomes one A4 page, in AppQuest's fixed order. The draft note
under each title (the first line in italics) is left out. Any `[TEAM: …]` still in a page is
shown highlighted, so nothing unfinished goes out by accident; the script also lists them.

Needs the `markdown` package (pip install markdown) and Chrome or Edge, which prints the PDF.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "docs" / "proposal"
OUT = PAGES / "LaMP-proposal.pdf"
HTML = PAGES / "_proposal.html"

BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "google-chrome", "chromium", "chromium-browser", "msedge",
]

CSS = """
@page { size: A4; margin: 11mm 15mm 10mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 9.6pt; line-height: 1.36; color: #1c1c1c; margin: 0; }
section { page-break-after: always; break-after: page; }
section:last-child { page-break-after: auto; break-after: auto; }
.top { display: flex; justify-content: space-between; font-size: 8pt; color: #6b6b6b;
       border-bottom: 1.5px solid #0f6e56; padding-bottom: 3px; margin-bottom: 8px; }
h1 { font-size: 16pt; color: #0f6e56; margin: 0 0 6px; }
h2 { font-size: 11.5pt; color: #0f6e56; margin: 10px 0 4px; }
p { margin: 0 0 6px; }
ul, ol { margin: 0 0 6px; padding-left: 18px; }
li { margin: 0 0 2px; }
table { border-collapse: collapse; width: 100%; margin: 2px 0 8px; font-size: 8.8pt; }
th, td { border: 1px solid #d4d4d4; padding: 3px 5px; vertical-align: top; text-align: left; }
th { background: #e8f3ef; }
blockquote { margin: 0 0 6px; padding: 4px 10px; border-left: 3px solid #0f6e56; background: #f5f7f6; }
blockquote p { margin: 0 0 2px; }
code { font-family: Consolas, monospace; font-size: 8.8pt; }
pre { margin: 0 0 6px; padding: 5px 8px; background: #f5f7f6; }
pre code { font-size: 7.4pt; line-height: 1.25; }
th img, td img { width: 100%; height: 56mm; object-fit: contain; display: block; }
th:has(img) { background: #fff; text-align: center; }
.team { background: #ffe58a; }
em.src, p.src { font-size: 8pt; color: #555; }
"""


def page_html(path: Path) -> tuple[str, list[str]]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    # Drop the "*Draft for …*" note that follows the title.
    body = [ln for i, ln in enumerate(lines) if not (i < 4 and re.fullmatch(r"\*Draft.*\*", ln.strip()))]
    text = "\n".join(body)
    gaps = re.findall(r"\[TEAM:[^\]]*\]", text)
    html = markdown.markdown(text, extensions=["tables", "sane_lists", "fenced_code"])
    html = re.sub(r"\[TEAM:[^\]]*\]", lambda m: f'<span class="team">{m.group(0)}</span>', html)
    html = re.sub(r"<p><em>(Sources?[^<]*)</em></p>", r'<p class="src">\1</p>', html)
    return html, gaps


def browser() -> str:
    for b in BROWSERS:
        if Path(b).exists() or shutil.which(b):
            return b
    sys.exit("Chrome or Edge is needed to print the PDF.")


def main() -> None:
    files = sorted(PAGES.glob("P[1-8]-*.md"), key=lambda p: int(p.name[1]))
    if [int(p.name[1]) for p in files] != list(range(1, 9)):
        sys.exit(f"Expected P1 to P8, found {[p.name for p in files]}")
    sections, all_gaps = [], []
    for n, f in enumerate(files, 1):
        html, gaps = page_html(f)
        all_gaps += [(f.name, g) for g in gaps]
        sections.append(f'<section><div class="top"><span>LaMP: Last Mile Pharmacy, on Applink</span>'
                        f'<span>AppQuest 2.0 · page {n} of 8</span></div>{html}</section>')
    HTML.write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>LaMP proposal</title>'
                    f'<style>{CSS}</style></head><body>{"".join(sections)}</body></html>', encoding="utf-8")
    subprocess.run([browser(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={OUT}", HTML.as_uri()], check=True, capture_output=True, timeout=120)
    HTML.unlink()
    print(f"Wrote {OUT.relative_to(ROOT)}")
    if all_gaps:
        print(f"{len(all_gaps)} [TEAM: …] gaps still to fill:")
        for name, g in all_gaps:
            print(f"  {name}: {g[:90]}")


if __name__ == "__main__":
    main()
