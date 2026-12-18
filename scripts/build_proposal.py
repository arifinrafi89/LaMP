"""Compile the proposal's 8 pages into one PDF (build plan 11.2, task I4.3).

    python scripts/build_proposal.py            # writes docs/proposal/LaMP-proposal.pdf

Each docs/proposal/P<n>-*.md becomes one A4 page, in AppQuest's fixed order. The draft note
under each title (the first line in italics) is left out. Any `[TEAM: …]` still in a page is
shown highlighted, so nothing unfinished goes out by accident; the script also lists them.

Two additions to plain Markdown:
- a ```stats block draws a row of figure cards, one per line, written `figure | what it means`;
- a ```sources block lists the page's sources, each with its link: a first line that introduces
  them, then one line per source, written `[n] name | https://link`;
- an image from diagrams/ (an SVG) is drawn full width as a diagram.
A list needs no blank line before it: the script adds one, so a list never runs into its paragraph.

Needs the `markdown` package (pip install markdown) and Chrome or Edge, which prints the PDF.
"""

import re
import shutil
import subprocess
import sys
from html import escape as html_escape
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
body { font-family: "Times New Roman", Times, serif; font-size: 10.5pt; line-height: 1.3; color: #1c1c1c; margin: 0; }
.top img { height: 4.2mm; vertical-align: -1mm; margin-right: 4px; }
img.logo { float: right; height: 30mm; margin: -2mm 0 2mm 6mm; }
section { page-break-after: always; break-after: page; }
section:last-child { page-break-after: auto; break-after: auto; }
.top { display: flex; justify-content: space-between; align-items: center; font-size: 8pt; color: #fff;
       background: #0f6e56; padding: 3px 8px; border-radius: 3px; margin-bottom: 8px; }
.top b { color: #ffd166; font-weight: 600; }
.teamline { font-size: 12.5pt; color: #0f6e56; margin: 0 0 8px; }
.teamline b { font-size: 13.5pt; }
.teamline span { font-size: 10.5pt; color: #1c1c1c; }
h1 { font-size: 16pt; color: #0f6e56; margin: 0 0 6px; padding-bottom: 3px; border-bottom: 2px solid #ffd166; }
h2 { font-size: 11.5pt; color: #0f6e56; margin: 10px 0 4px; padding-left: 6px; border-left: 3px solid #ffd166; }
p { margin: 0 0 6px; }
ul, ol { margin: 0 0 6px; padding-left: 18px; }
li { margin: 0 0 2px; }
table { border-collapse: collapse; width: 100%; margin: 2px 0 8px; font-size: 8.8pt; }
th, td { border: 1px solid #d4d4d4; padding: 3px 5px; vertical-align: top; text-align: left; }
th { background: #e8f3ef; }
blockquote { margin: 0 0 6px; padding: 4px 10px; border-left: 3px solid #0f6e56; background: #f5f7f6; }
blockquote p { margin: 0 0 2px; }
code { font-family: Consolas, monospace; font-size: 8.6pt; }
pre { margin: 0 0 6px; padding: 5px 8px; background: #f5f7f6; }
pre code { font-size: 7.4pt; line-height: 1.25; }
th img, td img { width: 100%; height: 56mm; object-fit: contain; display: block; }
th:has(img) { background: #fff; text-align: center; }
img.diagram { width: 100%; height: auto; display: block; margin: 2px 0 6px; }
.stats { display: flex; gap: 6px; margin: 4px 0 8px; }
.stat { flex: 1; border: 1px solid #cfe3dc; border-top: 3px solid #0f6e56; border-radius: 3px;
        background: #f3f9f6; padding: 4px 6px; }
.stat b { display: block; font-size: 13pt; color: #0f6e56; line-height: 1.15; }
.stat span { display: block; font-size: 8.8pt; color: #3a3a3a; line-height: 1.25; }
.team { background: #ffe58a; }
.lead { font-size: 11.5pt; line-height: 1.3; margin: 2px 0 8px; }
.shots { display: flex; gap: 7px; margin: 4px 0 8px; align-items: flex-start; }
.shots figure { flex: 1; margin: 0; min-width: 0; }
.shots img { width: 100%; display: block; border: 1px solid #cfd8d4; border-radius: 7px; }
.shots figcaption { font-size: 8.8pt; line-height: 1.2; margin-top: 3px; text-align: center; }
.shots figcaption b { color: #0f6e56; display: block; font-size: 9.6pt; }
.shots .arrow { flex: 0 0 auto; align-self: center; color: #b7791f; font-size: 16pt; }
.cols { display: flex; gap: 12px; align-items: flex-start; margin: 0 0 6px; }
.cols > .main { flex: 1; min-width: 0; }
.cols > .side { flex: 0 0 30%; }
.cols > .side img { width: 100%; display: block; border: 1px solid #cfd8d4; border-radius: 7px; }
.cols > .side p { font-size: 8.6pt; text-align: center; margin: 3px 0 0; }
.cards { display: flex; gap: 6px; margin: 4px 0 8px; }
.card { flex: 1; border: 1px solid #cfe3dc; border-top: 3px solid #0f6e56; border-radius: 3px; background: #f3f9f6;
        padding: 4px 7px; font-size: 9.2pt; line-height: 1.25; }
.card h4 { margin: 0 0 3px; color: #0f6e56; font-size: 10.5pt; }
.card ul { margin: 0; padding-left: 13px; }
.card li { margin: 0 0 1px; }
.card.amber { border-top-color: #b7791f; background: #fff7e0; border-color: #f0dcae; }
.card.amber h4 { color: #8a5a12; }
em.src, p.src { font-size: 8pt; color: #555; }
.refs { font-size: 7.8pt; line-height: 1.3; color: #555; margin: 4px 0 0; }
.refs p { margin: 0; }
.refs .head { font-style: italic; }
.refs a { color: #0f6e56; text-decoration: none; overflow-wrap: anywhere; }
"""


LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+\.)\s")


def _blank_before_lists(lines: list[str]) -> list[str]:
    """Python-Markdown needs a blank line before a list; add one where a paragraph runs into it."""
    out: list[str] = []
    for ln in lines:
        prev = out[-1] if out else ""
        if (LIST_ITEM.match(ln) and prev.strip() and not LIST_ITEM.match(prev)
                and not prev.startswith((" ", "\t", ">", "|"))):
            out.append("")
        out.append(ln)
    return out


def _sources(m: re.Match) -> str:
    """A ```sources block: the first line introduces them, then `[n] name | https://link` per line.
    Each link is printed (without https://www.) and clickable in the PDF."""
    head, *rows = [ln.strip() for ln in m.group(1).strip().splitlines() if ln.strip()]
    out = [f'<p class="head">{html_escape(head)}</p>']
    for row in rows:
        name, _, url = row.rpartition("|")
        url = url.strip()
        if not name or not url.startswith("https://"):
            sys.exit(f"A source needs `[n] name | https://link`: {row!r}")
        shown = re.sub(r"^https://(www\.)?", "", url)
        out.append(f'<p>{html_escape(name.strip())}: <a href="{html_escape(url)}">{html_escape(shown)}</a></p>')
    return f'<div class="refs">{"".join(out)}</div>\n'


def _stats(m: re.Match) -> str:
    """A ```stats block: one card per line, `figure | what it means`."""
    cards = []
    for ln in m.group(1).strip().splitlines():
        fig, _, label = ln.partition("|")
        fig = markdown.markdown(fig.strip())[3:-4]
        label = markdown.markdown(label.strip())[3:-4]
        cards.append(f'<div class="stat"><b>{fig}</b><span>{label}</span></div>')
    return f'<div class="stats">{"".join(cards)}</div>\n'


def page_html(path: Path) -> tuple[str, list[str]]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    # Drop the "*Draft for …*" note that follows the title.
    body = [ln for i, ln in enumerate(lines) if not (i < 4 and re.fullmatch(r"\*Draft.*\*", ln.strip()))]
    text = "\n".join(_blank_before_lists(body))
    gaps = re.findall(r"\[TEAM:[^\]]*\]", text)
    text = re.sub(r"^```stats\n(.*?)^```", _stats, text, flags=re.S | re.M)
    text = re.sub(r"^```sources\n(.*?)^```", _sources, text, flags=re.S | re.M)
    html = markdown.markdown(text, extensions=["tables", "sane_lists", "fenced_code"])
    html = re.sub(r'<img alt="([^"]*)" src="(diagrams/[^"]+)"', r'<img class="diagram" alt="\1" src="\2"', html)
    html = re.sub(r'<img alt="([^"]*)" src="(logos/[^"]+)"', r'<img class="logo" alt="\1" src="\2"', html)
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
        sections.append(f'<section><div class="top"><span><img src="logos/lamp-mark-white.png" alt="">'
                        f'<b>LaMP</b> · Last Mile Pharmacy, on Applink</span>'
                        f'<span>Team <b>IUT_GrandHackAuto</b> · AppQuest 2.0 · page {n} of 8</span></div>{html}</section>')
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
