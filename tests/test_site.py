"""The shareable site, built and served the way GitHub Pages serves it."""
import datetime as dt, functools, http.server, json, pathlib, shutil, threading, time
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out" / "site"
shutil.rmtree(OUT, ignore_errors=True)
SITE = ["index.html", "browser.js", "sw.js", "fonts.css", "manifest.webmanifest", "icon-192.png", "icon-512.png"]
(OUT / "morning-routine").mkdir(parents=True)
for name in SITE: shutil.copy(HERE.parent / name, OUT / "morning-routine")
shutil.copytree(HERE.parent / "bible", OUT / "morning-routine/bible")

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(OUT)))
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}/morning-routine/"

def wait(page, condition):
    """Like wait_for_function, which the site's security policy can block."""
    end = time.time() + 15
    while not page.evaluate(f"!!({condition})"):
        assert time.time() < end, condition
        page.wait_for_timeout(50)

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    c = b.new_context(viewport={"width": 390, "height": 850}, accept_downloads=True)
    pg = c.new_page()
    errs, asked = [], []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.on("request", lambda r: asked.append(r.url))
    pg.goto(URL)
    pg.evaluate("localStorage.other = 'keep me'")
    pg.wait_for_selector("#setup")
    assert pg.title() == "Morning routine" and not pg.is_visible("#setn")
    pg.screenshot(path=str(HERE / "out/share-start.png"), full_page=True)
    for i in ("wake", "move", "eat", "focus"): pg.uncheck(f"#se-{i}")
    pg.click("#setgo")
    assert "at least one" in pg.inner_text("#tt")
    for i in ("wake", "bible", "move", "eat"): pg.check(f"#se-{i}")
    pg.click("#setgo")
    wait(pg, "document.querySelector('#morning').innerText.includes('0 of 4 done')")
    assert not pg.is_visible("#setup") and "Bike ride" in pg.inner_text("#morning") and "Zwift" not in pg.inner_text("#morning")
    pg.click("#c-wake")
    wait(pg, "document.querySelector('#morning').innerText.includes('1 of 4 done')")
    pg.reload()
    wait(pg, "document.querySelector('#morning').innerText.includes('1 of 4 done')")

    other = c.new_page()                       # a second tab follows along
    other.goto(URL + "#profile")
    other.wait_for_selector("#nset")
    assert "only in this browser" in other.inner_text("#v-profile") and not other.is_visible("#nr")
    other.evaluate("location.hash = 'review'")
    pg.click("#c-eat")
    wait(other, "document.querySelector('#sum').innerText.includes('Eat breakfast\\n1 of 5')")

    pg.click("#n-me")
    pg.fill("#pname", "Sam"); pg.press("#pname", "Enter"); pg.click("#pth-dark")
    pg.reload()
    wait(pg, "document.querySelector('#n-me').innerText === 'S' && document.documentElement.dataset.theme === 'dark'")
    assert pg.input_value("#pname") == "Sam"
    pg.evaluate("window.shared = []; navigator.share = async d => { shared.push(d.text) }; 0")
    pg.click("#fbk")
    wait(pg, "shared.length")
    assert pg.evaluate("shared[0]").startswith("Morning Routine feedback (website from ") and not pg.is_visible("#updb")
    with pg.expect_download() as d: pg.click("#dl")
    copy = OUT / "copy.json"
    d.value.save_as(copy)
    assert d.value.suggested_filename == "morning-routine-backup.json"
    assert len(json.loads(copy.read_text())["habits"]) == 4
    pg.evaluate("Object.keys(localStorage).filter(k => k.startsWith('morning-routine/')).forEach(k => localStorage.removeItem(k))")
    pg.goto(URL); pg.reload()
    pg.wait_for_selector("#setup")
    with pg.expect_file_chooser() as f: pg.click("#setup [data-restore]")
    with pg.expect_navigation(): f.value.set_files(str(copy))
    wait(pg, "document.querySelector('#morning').innerText.includes('2 of 4 done')")
    assert pg.evaluate("localStorage.other") == "keep me"
    assert pg.evaluate("document.documentElement.scrollWidth") <= 390
    assert all(u.startswith((URL, "blob:", "data:")) for u in asked), asked

    # Works with no connection once it has been opened (service workers need https or localhost).
    pg.evaluate("navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready)")
    wait(pg, "navigator.serviceWorker.controller")
    pg.reload()
    pg.goto(URL + "#read-GEN-1")
    wait(pg, "document.querySelector('#rdt').innerText.includes('In the beginning God created')")
    pg.click("#rds")
    wait(pg, "document.querySelector('#rdn').innerText.includes('whole Bible is saved')")
    assert not pg.is_visible("#rds")
    server.shutdown(); server.server_close()
    pg.goto(URL + "#read-REV-22")          # a book that was never opened while online
    pg.reload()
    wait(pg, "document.querySelector('#rdt').innerText.includes('The grace of the Lord Jesus')")
    pg.goto(URL + "#today"); pg.reload()
    wait(pg, "document.querySelector('#morning').innerText.includes('2 of 4 done')")
    assert not errs, errs
    b.close()
