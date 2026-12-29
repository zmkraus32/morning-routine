"""The page as the Android app loads it, with a stand-in for the phone."""
import datetime as dt, functools, http.server, json, pathlib, re, shutil, threading
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "android/app/src/main/assets"
OUT = HERE / "out" / "app"
shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(ASSETS, OUT)
html = (HERE.parent / "index.html").read_text()
html, n = re.subn(r"<!-- site:.*?<!-- /site -->",
                  '<link rel="stylesheet" href="fonts.css"><script src="native.js"></script>', html, flags=re.S)
shutil.copy(HERE.parent / "fonts.css", OUT)
assert n == 1
(OUT / "index.html").write_text(html)

day = (dt.date(2027, 1, 5) - dt.date(1970, 1, 1)).days
PHONE = """
const kept = window.kept = JSON.parse(sessionStorage.db || '{}');
const keep = () => { sessionStorage.db = JSON.stringify(kept); return true };
const st = window.st = JSON.parse(sessionStorage.st || '{"reminder":false,"minutes":360,"weekdays":true,"canNotify":true,"screenTime":true}');
window.calls = [];
window.Native = {
  loadAll: () => JSON.stringify(kept), put: (p, b) => { kept[p] = JSON.parse(b); return keep() },
  remove: p => { delete kept[p]; return keep() },
  replaceAll: t => { for (const k in kept) delete kept[k]; Object.assign(kept, JSON.parse(t)); return keep() },
  state: () => JSON.stringify(st), screenMinutes: d => d === %d ? 135 : -1,
  setReminder: (reminder, minutes, weekdays) => { Object.assign(st, { reminder, minutes, weekdays }); sessionStorage.st = JSON.stringify(st) },
  saveFile: (n, t) => { window.saved = t }, pickBackup: () => calls.push('pick'),
  openUsageAccess: () => calls.push('usage'), openNotifications: () => calls.push('notify'),
};
""" % (day - 1)
habit = lambda i, t, o, **k: {"id": i, "title": t, "morning": True, "order": o, "timesPerWeek": 5, "created": day - 9, "done": [], **k}
backup = {"version": 1, "habits": [habit("wake", "Wake up", 1), habit("check", "Check in on yesterday", 2, kind="sweets")],
          "goals": [], "reviews": [{"week": day - 8, "wentWell": "Good week", "nextFocus": ""}]}

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(OUT)))
threading.Thread(target=server.serve_forever, daemon=True).start()

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 390, "height": 850})
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.clock.set_fixed_time(dt.datetime(2027, 1, 5, 17, 0, tzinfo=dt.timezone.utc))
    pg.add_init_script(PHONE)
    pg.goto(f"http://127.0.0.1:{server.server_port}/index.html")
    pg.wait_for_selector("#setup")
    pg.click("#setup [data-restore]")
    assert pg.evaluate("calls") == ["pick"]
    for bad in ("nope", "{}", json.dumps({"habits": [{"id": "a/b"}], "goals": []})):
        pg.evaluate("t => nativeApp.onBackup(t)", bad)
        assert "Nothing was changed" in pg.inner_text("#tt") and pg.evaluate("Object.keys(kept).length") == 0
    with pg.expect_navigation():
        pg.evaluate("t => nativeApp.onBackup(t)", json.dumps(backup))
    pg.click("#c-wake")
    pg.wait_for_function("document.querySelector('#morning').innerText.includes('1 of 2 done')")
    assert not pg.is_visible("#setup")
    pg.click("#c-check")
    assert (pg.input_value("#sh"), pg.input_value("#sm")) == ("2", "15")
    pg.click("#fs .main")
    pg.wait_for_function("document.querySelector('#morning').innerText.includes('2 h 15 min')")
    pg.reload()
    pg.wait_for_function("document.querySelector('#morning').innerText.includes('All done')")
    pg.click("#n-review")
    pg.wait_for_selector("#nr")
    assert "Good week" in pg.inner_text("#past") and "fills in by itself" in pg.inner_text("#nst")
    assert not pg.is_visible("#nt")
    pg.check("#nr")
    pg.fill("#nt", "05:45")
    pg.dispatch_event("#nt", "change")
    assert pg.evaluate("[st.reminder, st.minutes, st.weekdays]") == [True, 345, True]
    pg.click("#dl")
    pg.wait_for_function("window.saved")
    assert len(json.loads(pg.evaluate("saved"))["habits"]) == 2
    assert pg.evaluate("document.fonts.load('500 20px Jost').then(f => f.length)") == 1
    pg.screenshot(path=str(HERE / "out/native.png"), full_page=True)
    assert not errs, errs
    b.close()
