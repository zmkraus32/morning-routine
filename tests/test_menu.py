"""The main menu, and choosing which pages show under Track."""
import datetime as dt, functools, http.server, json, pathlib, re, shutil, threading
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out" / "menu"
shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
for name in ["index.html", "browser.js", "fonts.css", "manifest.webmanifest", "icon-192.png"]:
    shutil.copy(HERE.parent / name, OUT)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(OUT)))
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/index.html"
STORE = "k => JSON.parse(localStorage.getItem('morning-routine/' + k))"

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for width, scheme in ((360, "light"), (390, "dark"), (1100, "light")):
        c = b.new_context(viewport={"width": width, "height": 800}, color_scheme=scheme)
        pg = c.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(URL)
        pg.wait_for_selector("#setup")
        assert [a.strip() for a in pg.locator("nav a").all_inner_texts()] == ["Today", "Track", "Goals", "Review"]
        box = pg.locator("nav").bounding_box()
        assert (box["y"] > 700) == (width < 760), box                     # bottom on phones, top otherwise
        # Someone who doesn't read: only the workout step's page comes on by itself.
        assert pg.is_checked("#sp-health") and not pg.is_checked("#sp-bible") and not pg.is_checked("#sp-books")
        pg.screenshot(path=str(HERE / f"out/menu-start-{width}.png"), full_page=True)
        pg.click("#setgo")
        pg.wait_for_selector("#c-wake")
        pg.click("#n-track")
        pg.wait_for_selector("#v-health")
        assert pg.locator("#seg a").all_inner_texts() == ["Health", "Choose"]
        pg.screenshot(path=str(HERE / f"out/menu-track-{width}.png"))
        pg.click("#n-goals")
        pg.click("#addg"); pg.click("#tpl .tp >> nth=-1")
        choices = pg.inner_text("#gs")
        assert "Days I work out" in choices and not re.search("Bible|Testament|Books|projects|sweets", choices), choices
        pg.click("#dg [data-x]")
        pg.click("#n-review")
        pg.wait_for_selector("#sum")
        assert "Workout time" in pg.inner_text("#sum") and "Chapters" not in pg.inner_text("#sum") and "Projects" not in pg.inner_text("#sum")

        # Turn everything off, then one back on. What was logged stays.
        pg.click("#n-track"); pg.click("#sg-choose")
        pg.wait_for_selector("#pg-health")
        pg.uncheck("#pg-health")
        assert "Nothing turned on" in pg.inner_text("#sub")
        pg.click("#n-today"); pg.click("#n-track")
        pg.wait_for_selector("#pg-books")
        pg.check("#pg-books")
        assert pg.evaluate("document.activeElement.id") == "pg-books"
        pg.click("#n-today"); pg.click("#n-track")
        pg.wait_for_selector("#v-books")
        assert pg.evaluate(STORE, "settings/view")["pages"] == ["books"]

        # A Bible step added later opens the log and turns its page on.
        pg.click("#n-today")
        pg.click("#addh")
        assert "workout" not in pg.inner_text("#hk")                      # there's already a workout step
        pg.fill("#ht", "Morning reading")
        pg.select_option("#hk", "bible")
        pg.check("#hm")
        pg.click("#fh .main")
        step = pg.locator("#morning .tick").last
        step.click()
        assert pg.is_visible("#db")
        pg.click("#db [data-x]")
        assert pg.evaluate(STORE, "settings/view")["pages"] == ["bible", "books"]
        pg.click("#n-track")
        pg.wait_for_selector("#v-books")                                  # comes back to the last page used
        pg.click("#sg-bible"); pg.wait_for_selector("#v-bible")
        if width < 760:                                                   # the menu makes room for the keyboard
            pg.focus("#bq"); assert not pg.is_visible("nav")
            pg.evaluate("document.activeElement.blur()"); assert pg.is_visible("nav")
        for view in ("today", "bible", "books", "health", "projects", "choose", "goals", "review"):
            pg.evaluate(f"location.hash = '{view}'")
            pg.wait_for_selector(f"#v-{view}")
            assert pg.evaluate("document.documentElement.scrollWidth") <= width, view
        assert not errs, errs
        c.close()
    # Data from before this menu has no choice saved, so every page still shows.
    c = b.new_context(); pg = c.new_page()
    pg.goto(URL)
    pg.evaluate("""localStorage.setItem('morning-routine/habits/a', JSON.stringify({id:'a',title:'Old',timesPerWeek:5,created:1,done:[]}))""")
    pg.goto(URL + "?again#track")
    pg.wait_for_selector("#v-bible")
    assert pg.locator("#seg a").all_inner_texts() == ["Bible", "Books", "Health", "Projects", "Choose"]
    b.close()
