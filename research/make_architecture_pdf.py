"""Renders docs/architecture_note.md to docs/architecture_note.pdf and fails if it is not exactly one A4 page.
   python research/make_architecture_pdf.py
Needs either (markdown, playwright with chromium, pypdf), or, with none of them installed, Microsoft Edge or Chrome on the
machine plus PyMuPDF (fitz) for the page count; a small built-in converter then handles this note's Markdown subset."""
import html as _html
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import markdown
    from playwright.sync_api import sync_playwright
    from pypdf import PdfReader
    FULL = True
except ImportError:
    FULL = False

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CSS = """body{font:10.5pt/1.38 Georgia,serif;margin:0;color:#111}
h1{font-size:17pt;margin:0 0 6pt}
p,li{margin:0 0 4pt} ol{margin:2pt 0 4pt;padding-left:18pt}
table{border-collapse:collapse;width:100%;margin:2pt 0 5pt;font-size:9.5pt}
th,td{border-bottom:1px solid #ccc;padding:2pt 5pt;text-align:left;vertical-align:top}
code{font:8.6pt/1.2 'DejaVu Sans Mono',monospace}
img{display:block;max-width:100%;max-height:175px;margin:2pt auto 5pt}"""

NUM = re.compile(r"\d+\. ")


def inline(t):
    t = _html.escape(t, quote=False)
    t = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img alt="\1" src="\2">', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", t)


def mini_markdown(text):
    """Headings, paragraphs, bold, code, images, pipe tables and numbered lists: all this note uses."""
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("# "):
            out.append(f"<h1>{inline(line[2:])}</h1>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr></thead><tbody>" +
                       "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[2:]) + "</tbody></table>")
        elif NUM.match(line):
            items = []
            while i < len(lines) and NUM.match(lines[i]):
                items.append(NUM.sub("", lines[i], count=1))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ol>")
        else:
            para = [line]
            i += 1
            while i < len(lines) and lines[i].strip() and not lines[i].startswith(("|", "# ")) and not NUM.match(lines[i]):
                para.append(lines[i])
                i += 1
            txt = inline(" ".join(para))
            out.append(txt if txt.startswith("<img") else f"<p>{txt}</p>")
    return "\n".join(out)


md_text = (DOCS / "architecture_note.md").read_text(encoding="utf-8")
html = markdown.markdown(md_text, extensions=["tables"]) if FULL else mini_markdown(md_text)
html = html.replace('src="architecture.svg"', f'src="{(DOCS / "architecture.svg").as_uri()}"')
if not FULL:
    CSS += "\n@page{size:A4;margin:11mm}\nbody{font-size:10pt;line-height:1.33}\nimg{max-height:150px}"
    if sys.platform == "darwin":  # WebKit sets type a little larger than Chrome
        CSS += "\nbody{font-size:9.6pt;line-height:1.3}\ntable{font-size:9pt}"
page = DOCS / "_architecture_note.html"
page.write_text(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{html}</body></html>", encoding="utf-8")
out = DOCS / "architecture_note.pdf"
try:
    if FULL:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page()
            pg.goto(page.as_uri())
            pg.pdf(path=str(out), format="A4", margin={k: "14mm" for k in ("top", "bottom", "left", "right")})
            b.close()
    else:
        candidates = (shutil.which("msedge"), shutil.which("chrome"),
                      r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                      r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                      r"C:\Program Files\Google\Chrome\Application\chrome.exe")
        browser = next((c for c in candidates if c and Path(c).exists()), None)
        mac_pages = None
        if not browser and sys.platform == "darwin" and shutil.which("swift"):  # macOS: its own WebKit, nothing to install
            r = subprocess.run(["swift", str(ROOT / "research" / "macos_print_pdf.swift"), str(page), str(out)],
                               capture_output=True, text=True, timeout=300)
            mac_pages = int((r.stdout.strip().splitlines() or ["0"])[-1])
        elif not browser:
            sys.exit("no markdown/playwright and no Edge or Chrome found")
        if browser:
          subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                        f"--print-to-pdf={out}", page.as_uri()], check=True, capture_output=True, timeout=120)
finally:
    page.unlink(missing_ok=True)
if FULL:
    n = len(PdfReader(str(out)).pages)
elif mac_pages is not None:
    n = mac_pages
else:
    import fitz
    n = fitz.open(str(out)).page_count
print(f"{out.relative_to(ROOT)}: {n} page(s)")
sys.exit(0 if n == 1 else 1)
