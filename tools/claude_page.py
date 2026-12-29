"""Turns index.html into the single-file version for a private Claude artifact.

    python tools/claude_page.py > page.html

That version keeps its data in the artifact's own database, so it needs no storage script.
"""
import pathlib, re

FONTS = ('<meta name="claude:search" content="A morning routine tracker tied to yearly goals. Check off each morning step, '
         'with a shorter version for rough days, log reading, workouts, books, projects and health numbers, and watch a '
         'marker climb a mountain trail as the goals fill in. Also called a habit tracker or resolutions tracker.">\n'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600&family=Jost:wght@500;600&display=swap">')

def page():
    html = (pathlib.Path(__file__).resolve().parent.parent / "index.html").read_text()
    html = re.sub(r'<meta name="claude:search"[^>]*>\n', "", html)
    html, count = re.subn(r"<!-- site:.*?<!-- /site -->", lambda _: FONTS, html, flags=re.S)
    assert count == 1, "Expected one site section in index.html"
    return html

if __name__ == "__main__":
    print(page())
