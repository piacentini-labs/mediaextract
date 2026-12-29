"""Transforme les guides Markdown en PDF. Demande markdown-it-py, Playwright, pypdf et Microsoft Edge."""
from pathlib import Path

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

DOCS = Path(__file__).resolve().parent.parent / "docs"
FICHES = [  # source, sortie, langue, titre, sous-titre
    ("guide-utilisateur.fr.md", "MediaExtract-1.0.0-Guide-FR.pdf", "fr", "Guide d'utilisation", "Windows et Linux, éditions classiques et portables"),
    ("user-guide.en.md", "MediaExtract-1.0.0-Guide-EN.pdf", "en", "User guide", "Windows and Linux, installed and portable editions"),
    ("presentation.fr.md", "MediaExtract-1.0.0-Presentation-FR.pdf", "fr", "Présentation", "Vidéos et musique, comme vous les voulez"),
]
CSS = """@page{size:A4;margin:18mm 17mm 20mm}@page:first{margin:0}
body{font:10.5pt/1.5 'Segoe UI',Arial,sans-serif;color:#1c2333;margin:0}
.c{height:297mm;box-sizing:border-box;padding:60mm 25mm 25mm;background:linear-gradient(135deg,#141026,#5b21b6);color:#fff;break-after:page;display:flex;flex-direction:column}
.c img{width:34mm}.c h1{font-size:44pt;margin:9mm 0 0;line-height:1.1}.c h2{font-size:21pt;font-weight:400;color:#ddd0ff;margin:2mm 0;border:0}
.c p{margin:1mm 0}.c .b{margin-top:auto;font-size:11.5pt}
h2{font-size:16pt;color:#6d28d9;border-bottom:1px solid #ddd3f3;padding-bottom:1mm;margin:8mm 0 3mm;break-after:avoid}
h3{font-size:12pt;margin:5mm 0 1mm;break-after:avoid}a{color:#6d28d9;text-decoration:none}
table{border-collapse:collapse;width:100%;margin:3mm 0}td,th{border:1px solid #ddd3f3;padding:1.6mm 2.4mm;text-align:left;vertical-align:top}th{background:#f3effc}tr{break-inside:avoid}
code{font:9.5pt Consolas,monospace;background:#f3effc;padding:0 1mm;overflow-wrap:anywhere}pre{background:#f3effc;padding:3mm;border-radius:2mm;break-inside:avoid}pre code{padding:0}
p>img{display:block;max-width:100%;max-height:84mm;margin:2mm auto;border-radius:2mm;break-inside:avoid}"""


def main():
    md = MarkdownIt("commonmark").enable("table")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        for source, sortie, langue, titre, sous in FICHES:
            corps = md.render((DOCS / source).read_text(encoding="utf-8").split("\n", 1)[1])
            fr = langue == "fr"
            page_html = DOCS / f".{sortie}.html"
            page_html.write_text(
                f'<!doctype html><html lang="{langue}"><meta charset="utf-8"><title>MediaExtract 1.0.0 – {titre}</title><style>{CSS}</style>'
                f'<div class="c"><div><img src="../static/img/icon.png" alt=""></div><h1>MediaExtract</h1><h2>{titre}</h2><p>{sous}</p>'
                f'<div class="b"><p>Version 1.0.0</p><p>{"Créateur et développeur" if fr else "Creator and developer"} : Jessy Piacentini</p>'
                f'<p>{"Éditeur" if fr else "Publisher"} : Piacentini Labs</p><p>Copyright © 2026 Jessy Piacentini · '
                f'{"Licence" if fr else "License"} GPL-3.0-only</p></div></div>{corps}</html>', encoding="utf-8")
            page = b.new_page()
            page.goto(page_html.as_uri())
            cible = DOCS / "pdf" / sortie
            page.pdf(path=cible, prefer_css_page_size=True, print_background=True, tagged=True, outline=True, display_header_footer=True,
                     header_template="<span></span>",
                     footer_template='<div style="font:8px Segoe UI;color:#667;width:100%;padding:0 17mm;display:flex;justify-content:space-between">'
                                     '<span>MediaExtract 1.0.0 · Jessy Piacentini · GPL-3.0-only</span><span class="pageNumber"></span></div>')
            page.close()
            page_html.unlink()
            w = PdfWriter(clone_from=PdfReader(cible))
            w.add_metadata({"/Title": f"MediaExtract 1.0.0 – {titre}", "/Author": "Jessy Piacentini", "/Subject": sous,
                            "/Keywords": "MediaExtract, Piacentini Labs, GPL-3.0-only", "/Creator": "Piacentini Labs", "/Producer": "pypdf"})
            w.write(cible)
            print(sortie, len(w.pages), "pages")
        b.close()


if __name__ == "__main__":
    main()
