"""Markdown -> styled HTML -> PDF (headless Edge/Chrome). No third-party packages.

Supports what our documents use: headings, paragraphs, bold/italic/code, links, images, tables, bullet and numbered
lists (nested by indentation), block quotes, fenced code, horizontal rules, inline HTML blocks.
  python tools/md2pdf.py <in.md> <out.pdf> [--title "..."] [--cover "subtitle"]
"""
from __future__ import annotations

import html
import re
import subprocess
import sys
from pathlib import Path

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
* { box-sizing: border-box; }
body { font: 10.4pt/1.5 "Segoe UI", -apple-system, Roboto, sans-serif; color: #1D1D1F; margin: 0; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; padding: 0 4mm 0 10mm;
         border-left: 3mm solid #12355B; page-break-after: always; }
.cover .eyebrow { color: #6B7280; font-weight: 700; letter-spacing: .16em; font-size: 9pt; text-transform: uppercase; }
.cover h1 { font-size: 38pt; margin: 5mm 0 3mm; letter-spacing: -.01em; border: 0; color: #12355B; padding: 0; }
.cover .sub { font-size: 13pt; color: #1F2328; max-width: 150mm; }
.cover .chips { margin-top: 12mm; padding-top: 4mm; border-top: 0.4mm solid #E5E7EB; color: #6B7280; font-size: 9.5pt; }
.cover .chip { margin-right: 6mm; font-weight: 600; color: #1F2328; }
h1 { font-size: 40pt; margin: 6mm 0 2mm; letter-spacing: -.02em; border: 0; }
.cover .sub { font-size: 14pt; color: #6E6E73; }
.cover .chips { margin-top: 10mm; display: flex; gap: 3mm; flex-wrap: wrap; }
.cover .chip { padding: 2mm 4mm; border-radius: 99px; background: rgba(255,255,255,.7); border: 1px solid #fff; font-weight: 600; font-size: 9.5pt; }
h1 { font-size: 20pt; letter-spacing: -.01em; margin: 0 0 4mm; padding-bottom: 2mm; border-bottom: 2px solid #12355B; }
h2 { font-size: 14.5pt; color: #1D1D1F; margin: 7mm 0 2.5mm; padding-left: 3mm; border-left: 4px solid #D9480F; page-break-after: avoid; }
h3 { font-size: 12pt; margin: 5mm 0 2mm; color: #12355B; page-break-after: avoid; }
h4 { font-size: 10.8pt; margin: 4mm 0 1.5mm; page-break-after: avoid; }
p { margin: 1.6mm 0; }
a { color: #12355B; text-decoration: none; }
code { font: 9pt Consolas, monospace; background: #F3F4F6; padding: .2mm 1mm; border-radius: 1mm; }
pre { background: #F7F8FA; border: 1px solid #E5E7EB; border-radius: 2mm; padding: 2.5mm 3mm; overflow: hidden; white-space: pre-wrap; }
pre code { background: none; padding: 0; }
table { border-collapse: collapse; width: 100%; margin: 2.5mm 0 3.5mm; font-size: 9.2pt; }
tr { page-break-inside: avoid; } thead { display: table-header-group; } h2 + table, h3 + table, p + table { page-break-before: avoid; }
th { background: #EEF2F6; text-align: left; font-weight: 700; }
th, td { border: 1px solid #E5E7EB; padding: 1.4mm 2mm; vertical-align: top; }
tr:nth-child(even) td { background: #FAFBFC; }
blockquote { margin: 3mm 0; padding: 2.5mm 4mm; background: #F7F8FA; border-left: 4px solid #12355B; border-radius: 0 2mm 2mm 0; color: #3a3a40; }
ul, ol { margin: 1.5mm 0 2mm 5.5mm; padding: 0; }
li { margin: .6mm 0; }
img { max-width: 100%; height: auto; display: block; margin: 3mm auto; border-radius: 2mm; page-break-inside: avoid; }
hr { border: 0; border-top: 1px solid #E5E7EB; margin: 5mm 0; }
div[align=center] { text-align: center; }
"""


def inline(t: str) -> str:
    keep = {}
    def stash(m):
        keep[f"\x00{len(keep)}\x00"] = m.group(0); return f"\x00{len(keep) - 1}\x00"
    t = re.sub(r"<[^>]+>", stash, t)                         # inline HTML passes through
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", lambda m: f"<code>{m.group(1)}</code>", t)
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", r'<img alt="\1" src="\2">', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", t)
    for k, v in keep.items():
        t = t.replace(k, v)
    return t


def convert(md: str) -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            j = i + 1; buf = []
            while j < len(lines) and not lines[j].startswith("```"):
                buf.append(html.escape(lines[j])); j += 1
            out.append("<pre><code>" + "\n".join(buf) + "</code></pre>"); i = j + 1; continue
        if re.match(r"^#{1,6} ", ln):
            n = len(ln) - len(ln.lstrip("#")); out.append(f"<h{n}>{inline(ln[n + 1:].strip())}</h{n}>"); i += 1; continue
        if re.match(r"^\s*(---|\*\*\*)\s*$", ln):
            out.append("<hr>"); i += 1; continue
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|\s*$", lines[i + 1]):
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            head = cells(ln); rows = []; j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append(cells(lines[j])); j += 1
            t = "<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
            for r in rows:
                t += "<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
            out.append(t + "</tbody></table>"); i = j; continue
        if ln.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i][1:].strip()); i += 1
            out.append("<blockquote>" + inline(" ".join(buf)) + "</blockquote>"); continue
        m = re.match(r"^(\s*)([-*]|\d+\.) ", ln)
        if m:
            stack = []; html_l = []
            while i < len(lines):
                mm = re.match(r"^(\s*)([-*]|\d+\.) (.*)$", lines[i])
                if not mm:
                    if lines[i].strip() and lines[i].startswith("  ") and html_l:
                        html_l[-1] = html_l[-1][:-5] + " " + inline(lines[i].strip()) + "</li>"; i += 1; continue
                    break
                ind = len(mm.group(1)); tag = "ol" if mm.group(2)[0].isdigit() else "ul"
                while stack and stack[-1][0] > ind:
                    html_l.append(f"</{stack.pop()[1]}>")
                if not stack or stack[-1][0] < ind:
                    stack.append((ind, tag)); html_l.append(f"<{tag}>")
                html_l.append(f"<li>{inline(mm.group(3))}</li>"); i += 1
            while stack:
                html_l.append(f"</{stack.pop()[1]}>")
            out.append("".join(html_l)); continue
        if ln.strip().startswith("<"):
            buf = []
            while i < len(lines) and lines[i].strip():
                buf.append(lines[i]); i += 1
            out.append("\n".join(buf)); continue
        if not ln.strip():
            i += 1; continue
        buf = [ln.strip()]                          # always consume at least one line (no infinite loop on stray rows)
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||>|```|\s*([-*]|\d+\.) )", lines[i]):
            buf.append(lines[i].strip()); i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out)


def main():
    src, dst = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    args = sys.argv[3:]
    title = args[args.index("--title") + 1] if "--title" in args else src.stem
    cover = args[args.index("--cover") + 1] if "--cover" in args else None
    body = convert(src.read_text(encoding="utf-8"))
    cov = ""
    if cover:
        cov = (f'<section class="cover"><div class="eyebrow">Eurogrip TORQ Challenge 4.0 · Case Study 2</div><h1>{html.escape(title)}</h1>'
               f'<div class="sub">{html.escape(cover)}</div><div class="chips">'
               + "".join(f'<span class="chip">{n}</span>' for n in ("CoolCore", "Balance Tread", "Spine", "Signature", "Feel"))
               + "</div></section>")
    doc = f'<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{CSS}</style></head><body>{cov}{body}</body></html>'
    tmp = src.parent / f"_{src.stem}_print.html"
    tmp.write_text(doc, encoding="utf-8")
    # headless Edge here refuses file:// printing, so serve the repo on a temporary localhost port
    import functools, http.server, threading
    root = Path(__file__).resolve().parents[1]
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    handler = functools.partial(Quiet, directory=str(root))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/" + tmp.relative_to(root).as_posix()
    prof = Path(__import__("tempfile").gettempdir()) / "md2pdf_edge_profile"
    dst.unlink(missing_ok=True)
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={dst}", url],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
    import time
    for _ in range(240):                            # Edge may hand off to a broker and return early
        if dst.exists() and dst.stat().st_size > 0:
            time.sleep(1.0); break
        time.sleep(0.5)
    srv.shutdown()
    tmp.unlink(missing_ok=True)
    print("wrote", dst, dst.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
