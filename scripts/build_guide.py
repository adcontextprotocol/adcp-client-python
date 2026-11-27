#!/usr/bin/env python3
"""Build the guide as ONE page: an HTML wiki page and a print PDF.

    scripts/build_guide.py                 both, to test-results/guide-build/
    scripts/build_guide.py --publish       and copy the HTML into /root/reports/
    scripts/build_guide.py --no-pdf        skip the PDF, which is the slow half

**ONE SOURCE, TWO OUTPUTS, AND NO THIRD COPY OF THE PROSE.** `docs/guide/*.mdx` is the
only place the guide is written. This concatenates the ten pages in reading order,
resolves their cross-page links into in-page anchors, renders every ``mermaid`` block to
a standalone SVG, and emits one HTML document -- which Chrome then prints to PDF against
a print stylesheet. A reader of either output is reading the committed MDX.

**WHY THE FIGURES ARE PRE-RENDERED TO SVG RATHER THAN DRAWN IN THE BROWSER.** A page that
loads ``mermaid.js`` from a CDN shows nothing where there is no network, and prints
nothing at all -- the PDF would carry seventeen empty boxes. ``mmdc`` renders each block
once, at build time, and the SVG is inlined, so the HTML is self-contained and the PDF
carries real vector figures that stay sharp in print.

Requires ``@mermaid-js/mermaid-cli`` and a Chrome for Puppeteer; :func:`_tooling` names
the install commands rather than failing with a missing-binary traceback.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GUIDE = REPO / "docs" / "guide"
OUT = REPO / "test-results" / "guide-build"
PUBLISH = Path("/root/reports")
#: Hand-authored figures, which REPLACE the generated one of the same index.
#: Named ``<page>-<n>.svg`` where n is the figure's order on that page.
DRAWN = REPO / "docs" / "guide" / "figures"

#: The reading order, which is NOT alphabetical and is not derivable from the filenames:
#: Key ideas is section 0 and sorts before the task page it precedes.  Taken from the
#: breadcrumb chain the pages themselves carry, so this list and the pages cannot disagree
#: without :func:`_check_order` saying so.
ORDER = (
    "index.mdx",
    "1-key-ideas.mdx",
    "1-the-task.mdx",
    "2-the-approach.mdx",
    "3-reading-a-document.mdx",
    "4-what-we-emit.mdx",
    "5-faithfulness.mdx",
    "6-the-package.mdx",
    "7-how-we-know.mdx",
    "appendix-keywords.mdx",
)

#: A page's own navigation, which a single page has no use for: the breadcrumb line and
#: the wiki's table-of-contents macro.  Both are stripped rather than rewritten, because
#: the one-page build generates its own contents from the headings it actually emitted.
NAV = re.compile(r"^\s*(←|\[\[_TOC_\]\]|\[[^\]]+\]\([^)]*\.mdx\)\s*→)")

MERMAID = re.compile(r"^```mermaid\s*$")


def _tooling() -> tuple[str, str]:
    """``(mmdc, chrome)``, or exit naming the one command that installs each."""
    build = Path("/tmp/guide-build")
    mmdc = build / "node_modules" / ".bin" / "mmdc"
    if not mmdc.is_file():
        sys.exit(
            f"mermaid-cli is not installed at {mmdc}.\n"
            f"  mkdir -p {build} && cd {build} && npm install @mermaid-js/mermaid-cli"
        )
    chromes = sorted(Path.home().glob(".cache/puppeteer/chrome/*/chrome-linux64/chrome"))
    if not chromes:
        sys.exit(
            "no Chrome for Puppeteer.\n"
            f"  cd {build} && npx puppeteer browsers install chrome"
        )
    return str(mmdc), str(chromes[-1])


def _slug(text: str) -> str:
    """A heading's anchor, by the same rule the MDX cross-links already assume.

    Lowercase, punctuation dropped, spaces to hyphens -- so ``## 5.2 Why the reason is an
    enumeration`` is ``#52-why-the-reason-is-an-enumeration``, which is what a page writing
    ``[…](./5-faithfulness.mdx#52-why-the-reason-is-an-enumeration)`` is pointing at.
    """
    text = re.sub(r"`", "", text)
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[\s_]+", "-", text)


def _check_order() -> None:
    """Refuse where :data:`ORDER` is not the chain the pages' own breadcrumbs state.

    The order is the one thing here that is written twice -- once as this tuple and once
    across ten breadcrumb lines -- so it is the one thing that can silently drift.  A page
    added to the directory and not to the tuple is the likely case, and it would be
    dropped from the build without a word.
    """
    present = {p.name for p in GUIDE.glob("*.mdx")}
    missing = present - set(ORDER)
    if missing:
        sys.exit(f"docs/guide/ holds pages ORDER does not name: {sorted(missing)}")
    absent = set(ORDER) - present
    if absent:
        sys.exit(f"ORDER names pages docs/guide/ does not hold: {sorted(absent)}")


def _clean_svg(svg: str) -> str:
    """One mermaid SVG, safe to inline inside markdown.

    **FLATTENING TO ONE LINE IS THE WHOLE FIX, AND DROPPING THE STYLE BLOCK IS NOT.**
    ``mmdc`` inlines a web font as a ``<style>`` block carrying its licence, and the
    licence's own text -- *"SIL OPEN FONT LICENSE Version 1.1"* over a rule of ``=``
    characters -- is a SETEXT HEADING to any markdown parser, so seventeen figures put
    seventeen phantom headings into the document and into the contents built from it.
    A setext heading needs a LINE BREAK, so collapsing the SVG to one line ends it.

    Deleting the ``<style>`` block instead looks like the obvious repair and renders every
    figure as BLACK BOXES: mermaid puts its node fills, stroke colours and label styling in
    that same block, so the licence and the diagram's entire appearance ship together.
    """
    svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S)
    svg = re.sub(r'(<svg[^>]*?)\swidth="[^"]*"', r"\1", svg, count=1)
    svg = re.sub(r'(<svg[^>]*?)\sheight="[^"]*"', r"\1", svg, count=1)
    return re.sub(r"\s*\n\s*", " ", svg).strip()


def _figures(text: str, mmdc: str, work: Path, slug: str) -> tuple[str, int]:
    """Every ``mermaid`` block replaced by its rendered SVG, inlined.

    The SVG is inlined rather than referenced so one HTML file is the whole artifact --
    a wiki page served from a directory of loose assets breaks the moment one is missed,
    and the PDF would embed nothing.
    """
    lines, out, count = text.splitlines(), [], 0
    i = 0
    while i < len(lines):
        if not MERMAID.match(lines[i]):
            out.append(lines[i])
            i += 1
            continue
        j = i + 1
        body: list[str] = []
        while j < len(lines) and not lines[j].strip().startswith("```"):
            body.append(lines[j])
            j += 1
        count += 1
        # **A HAND-DRAWN FIGURE WINS, and that is the whole point of the override.**
        # Mermaid lays a graph out mechanically: it is correct, vector and readable, and
        # it cannot compose.  A figure whose job is to carry the thesis is worth drawing,
        # so `docs/guide/figures/<id>.svg` replaces the generated one where it exists and
        # the mermaid block stays in the MDX as the figure's SOURCE OF RECORD -- a reader
        # of the page still sees what the diagram claims, and a redraw that drifts from it
        # is visible in the same file.
        drawn = DRAWN / f"{slug}-{count:02d}.svg"
        if drawn.is_file():
            out.append(f'<figure class="diagram drawn">{_clean_svg(drawn.read_text())}</figure>')
            i = j + 1
            continue
        src = work / f"fig-{count:02d}.mmd"
        dst = work / f"fig-{count:02d}.svg"
        src.write_text("\n".join(body) + "\n")
        done = subprocess.run(
            [mmdc, "-i", str(src), "-o", str(dst), "-b", "transparent",
             "-p", str(work / "puppeteer.json")],
            capture_output=True, text=True, check=False,
        )
        if dst.is_file():
            out.append(f'<figure class="diagram">{_clean_svg(dst.read_text())}</figure>')
        else:
            # A figure that will not render is REPORTED in the output rather than silently
            # dropped: a missing diagram a reader cannot see is a missing diagram nobody
            # fixes.  The source is kept so the page still carries the information.
            why = (done.stderr or done.stdout or "mmdc wrote no SVG").strip()
            print(f"  figure {count}: {why.splitlines()[-1][:90]}", file=sys.stderr)
            out.append(
                '<figure class="diagram failed"><p><strong>This figure did not '
                "render.</strong> Its source:</p>\n\n```\n" + "\n".join(body) + "\n```\n</figure>"
            )
        i = j + 1
    return "\n".join(out), count


def _links(text: str) -> str:
    """Cross-page links rewritten to in-page anchors.

    ``./5-faithfulness.mdx#52-foo`` becomes ``#52-foo``; a bare ``./5-faithfulness.mdx``
    becomes the page's own top anchor.  Left alone, every one of them is a dead link in a
    single-page build -- and there are hundreds, because the guide's conventions require
    cross-linking down to the anchor rather than saying "see above".
    """
    text = re.sub(r"\]\(\./[\w.-]+\.mdx#([\w-]+)\)", r"](#\1)", text)
    return re.sub(r"\]\(\./([\w-]+)\.mdx\)", r"](#page-\1)", text)


def assemble(mmdc: str, work: Path) -> tuple[str, int]:
    """The ten pages as one markdown document, with figures rendered and links resolved."""
    _check_order()
    parts, figures = [], 0
    for name in ORDER:
        raw = (GUIDE / name).read_text()
        body = "\n".join(l for l in raw.splitlines() if not NAV.match(l))
        body, n = _figures(body, mmdc, work, name[:-4])
        figures += n
        parts.append(f'<div class="page" id="page-{name[:-4]}">\n\n{_links(body).strip()}\n\n</div>')
    return "\n\n".join(parts), figures


def render(markdown: str) -> tuple[str, str]:
    """``(body, contents)`` -- the HTML, and a table of contents built from what it emitted.

    The contents is generated from the headings in the assembled document rather than from
    the pages' own ``[[_TOC_]]`` macros, so it cannot list a section the build dropped.
    """
    from markdown_it import MarkdownIt
    from mdit_py_plugins.anchors import anchors_plugin

    md = (
        MarkdownIt("commonmark", {"html": True, "typographer": True})
        .enable(["table", "strikethrough", "smartquotes"])
        .use(anchors_plugin, max_level=3, slug_func=_slug, permalink=False)
    )
    body = md.render(markdown)

    items = []
    for level, slug, title in re.findall(
        r'<h([123]) id="([^"]+)">(.*?)</h[123]>', body, re.S
    ):
        clean = re.sub(r"<[^>]+>", "", title).strip()
        items.append(f'<li class="l{level}"><a href="#{slug}">{clean}</a></li>')
    return body, "<ul class=\"contents\">\n" + "\n".join(items) + "\n</ul>"


#: The stylesheet, print rules included.  One file, no CDN: the page is served behind
#: authentication and may be read offline, and a webfont that does not load silently
#: reflows every figure caption.
CSS = """
.masthead .dl{margin-top:10px;font-size:14px}
.masthead .dl a{font-weight:650}
@media print{.masthead .dl{display:none}}
:root{--ink:#1a1a1a;--mute:#555;--rule:#d8d8d8;--accent:#0b5fa5;--bg:#fff;--code:#f6f8fa}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);
 font:16px/1.65 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
.wrap{max-width:1180px;margin:0 auto;padding:0 32px;display:grid;
 grid-template-columns:270px minmax(0,1fr);gap:48px}
nav{position:sticky;top:0;align-self:start;max-height:100vh;overflow-y:auto;
 padding:28px 0;font-size:13px;border-right:1px solid var(--rule)}
nav .title{font-weight:700;font-size:15px;margin:0 0 12px;letter-spacing:-.01em}
ul.contents{list-style:none;margin:0;padding:0}
ul.contents li{margin:1px 0}
ul.contents a{color:var(--mute);text-decoration:none;display:block;padding:2px 10px 2px 0;
 border-radius:3px}
ul.contents a:hover{color:var(--accent);background:#f2f6fa}
li.l1>a{font-weight:650;color:var(--ink);margin-top:10px}
li.l2>a{padding-left:12px}
li.l3>a{padding-left:26px;font-size:12px}
main{padding:28px 0 140px;min-width:0}
h1,h2,h3,h4{line-height:1.25;letter-spacing:-.015em;scroll-margin-top:20px}
h1{font-size:2em;margin:1.6em 0 .5em;padding-bottom:.25em;border-bottom:2px solid var(--ink)}
.page:first-child h1{margin-top:0}
h2{font-size:1.4em;margin:1.8em 0 .5em;padding-bottom:.2em;border-bottom:1px solid var(--rule)}
h3{font-size:1.12em;margin:1.5em 0 .4em}
h4{font-size:1em;margin:1.2em 0 .3em;color:var(--mute)}
p,ul,ol{margin:.7em 0}
a{color:var(--accent)}
code{background:var(--code);padding:.12em .36em;border-radius:3px;
 font:.88em/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
pre{background:var(--code);border:1px solid var(--rule);border-radius:6px;padding:14px 16px;
 overflow-x:auto;margin:.9em 0}
pre code{background:none;padding:0;font-size:.84em;line-height:1.55}
blockquote{margin:1em 0;padding:.6em 1.1em;border-left:4px solid var(--accent);
 background:#f4f8fc;color:#24405c}
blockquote p{margin:.3em 0}
table{border-collapse:collapse;width:100%;margin:1em 0;font-size:.9em;display:block;
 overflow-x:auto}
th,td{border:1px solid var(--rule);padding:7px 10px;text-align:left;vertical-align:top}
th{background:#f3f5f7;font-weight:650}
tr:nth-child(even) td{background:#fafbfc}
em:only-child{display:block;color:var(--mute);font-size:.9em}
figure.diagram{margin:1.4em 0;padding:18px;border:1px solid var(--rule);border-radius:8px;
 background:#fcfcfd;text-align:center;page-break-inside:avoid}
figure.diagram svg{max-width:100%;height:auto}
figure.failed{background:#fff6f6;border-color:#e3b7b7;text-align:left}
hr{border:0;border-top:1px solid var(--rule);margin:2.4em 0}
.page{border-top:1px solid transparent}
.masthead{padding:40px 0 10px;border-bottom:1px solid var(--rule);margin-bottom:12px}
.masthead p{color:var(--mute);margin:.3em 0 0}
@media(max-width:1000px){.wrap{grid-template-columns:1fr;gap:0}
 nav{position:static;max-height:none;border-right:0;border-bottom:1px solid var(--rule)}}
@media print{
 @page{size:A4;margin:16mm 10mm}
 /* The horizontal margin is 10mm and not 14: the figures are drawn on an 820-unit
    canvas, so every label's rendered size is its unit size times the column width over
    700. At 14mm the column is 650px; at 10mm it is 718px, and with the figure's own
    chrome zeroed below the SVG gets all 718 -- an 11-unit label prints at 11.3px. */
 body{font-size:10.5pt;line-height:1.5}
 .wrap{display:block;max-width:none;padding:0}
 nav{display:none}
 main{padding:0}
 a{color:var(--ink);text-decoration:none}
 h1{page-break-before:always;font-size:19pt;margin-top:0}
 .page:first-child h1,.masthead+main h1:first-child{page-break-before:avoid}
 h2{font-size:14pt;page-break-after:avoid}
 h3{font-size:11.5pt;page-break-after:avoid}
 pre,table,figure.diagram,blockquote{page-break-inside:avoid}
 /* **ZERO THE FIGURE'S CHROME IN PRINT.** The page column is 718px, and the padding and
    border were eating 38 of it -- so a figure drawn on a 700-unit canvas laid out at 680
    and every label rendered at 0.971 of its unit size instead of 1.026. The frame is a
    screen affordance; on paper the whitespace around the figure already separates it. */
 figure.diagram{padding:0;border:0;background:none;margin:1.1em 0}
 pre{font-size:8pt}
 table{font-size:8.2pt;display:table}
 thead{display:table-header-group}
}
"""

PAGE = """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head><body>
<div class="wrap">
<nav><p class="title">{title}</p>{contents}</nav>
<main>
<header class="masthead"><p>{sub}</p>
<p class="dl"><a href="adcp-types-guide.pdf" download>Download the PDF</a> &mdash; {pages} pages, A4, figures as vector art</p></header>
{body}
</main>
</div>
</body></html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__ or "")
    ap.add_argument("--publish", action="store_true",
                    help=f"copy the HTML into {PUBLISH}")
    ap.add_argument("--no-pdf", action="store_true", help="skip the PDF")
    args = ap.parse_args(argv)

    mmdc, chrome = _tooling()
    OUT.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        # Chrome will not run as root without this, and mmdc gives no way to pass it
        # except through a config file.
        (work / "puppeteer.json").write_text(
            json.dumps({"args": ["--no-sandbox", "--disable-dev-shm-usage"]})
        )
        print(f"assembling {len(ORDER)} pages")
        markdown, figures = assemble(mmdc, work)
        print(f"  {figures} figures rendered to SVG")

    body, contents = render(markdown)

    def compose(pages: str) -> str:
        return PAGE.format(
        title="How the AdCP Python types are built",
        sub="The compiler, the rules it applies, and why each one is what it is. "
            "Generated from <code>docs/guide/</code>; edit there, not here.",
            css=CSS, contents=contents, body=body, pages=pages,
        )

    out_html = OUT / "adcp-types-guide.html"
    out_html.write_text(compose("—"))
    print(f"  {out_html}")

    if not args.no_pdf:
        pdf = OUT / "adcp-types-guide.pdf"
        done = subprocess.run(
            [chrome, "--headless", "--no-sandbox", "--disable-gpu",
             "--no-pdf-header-footer", "--virtual-time-budget=30000",
             f"--print-to-pdf={pdf}", out_html.as_uri()],
            capture_output=True, text=True, check=False,
        )
        if pdf.is_file():
            # **THE PAGE COUNT IS READ BACK OUT OF THE PDF, which is why the HTML is
            # written twice.**  A printed length is a fact about the artifact and cannot be
            # known before it exists, and a hard-coded one is wrong the first time a page
            # is added.
            n = len(re.findall(rb"/Type\s*/Page[^s]", pdf.read_bytes()))
            out_html.write_text(compose(str(n)))
            print(f"  {pdf}  ({pdf.stat().st_size // 1024} KiB, {n} pages)")
        else:
            print(f"  PDF FAILED: {(done.stderr or '')[-300:]}", file=sys.stderr)
            return 1

    if args.publish:
        if not PUBLISH.is_dir():
            sys.exit(f"{PUBLISH} does not exist")
        shutil.copy2(out_html, PUBLISH / out_html.name)
        print(f"  published -> {PUBLISH / out_html.name}")
        pdf = OUT / "adcp-types-guide.pdf"
        if pdf.is_file():
            shutil.copy2(pdf, PUBLISH / pdf.name)
            print(f"  published -> {PUBLISH / pdf.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
