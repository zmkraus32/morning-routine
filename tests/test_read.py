"""Reading the Bible in the app."""
import os, pathlib
HERE = pathlib.Path(__file__).resolve().parent
import sys; sys.path.insert(0, str(HERE.parent / "tools"))
import datetime as dt, json, re, shutil
from claude_page import page
from make_bible import CODES
from playwright.sync_api import sync_playwright
OUT = HERE / "out/read"; shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)
shutil.copytree(HERE.parent / "bible", OUT / "bible"); (OUT / "index.html").write_text(page())
URL = (OUT / "index.html").as_uri(); os.chdir(HERE)
FAKE = re.search(r'FAKE = r"""(.*?)"""', open(HERE / "test_core.py").read(), re.S).group(1)
E = lambda *a: (dt.date(*a) - dt.date(1970, 1, 1)).days

# the text: every book and chapter, with verses in order
html = page(); sizes = [int(x.rsplit(" ", 1)[1]) for x in re.search(r"const BOOKS='([^']+)'", html).group(1).split("|")]
assert re.search(r"const CODES='([^']+)'", html).group(1).split() == CODES
verses = 0
for code, size in zip(CODES, sizes, strict=True):
    t = (HERE.parent / f"bible/{code}.js").read_text(); assert t.startswith(f'gotBook("{code}",['); d = json.loads(t[t.index(",") + 1:-2]); assert len(d) == size, code
    for n, ch in enumerate(d, 1):
        v = [x for b in ch for x in b[1:] if isinstance(x, int)]; assert v and v[0] == 1 and v == sorted(set(v)), (code, n); verses += len(v)
        for b in ch: assert b[0] in ("s", "d", "p", "q1", "q2", "q3", "l1", "l2", "b") and not any(isinstance(x, str) and re.search(r"[\\|<>{}*]|  ", x) for x in b), (code, n, b)
assert verses == 31086, verses

habit = {"id": "bible", "title": "Read the Bible", "kind": "bible", "morning": True, "order": 1, "timesPerWeek": 7, "created": 20815, "done": []}
plan = {"id": "p", "title": "The whole Bible in a year", "source": "plan", "plan": {"scope": "bible1", "order": "topic", "perWeek": 7}, "start": E(2027, 1, 1), "target": 1189, "unit": "chapters", "current": 0, "created": E(2027, 1, 1), "deadline": E(2027, 12, 31), "milestones": []}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for name, w, sch, goals in [("phone", 390, "light", {"p": plan}), ("small", 360, "dark", {"p": plan}), ("wide", 1100, "light", {"p": plan}), ("noplan", 390, "dark", {})]:
        c = b.new_context(viewport={"width": w, "height": 850}, color_scheme=sch, timezone_id="America/New_York"); pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2027, 1, 1, 15, tzinfo=dt.timezone.utc))
        pg.add_init_script("window.keep=()=>{};" + FAKE % json.dumps({"habits": {"bible": habit}, "goals": goals, "reviews": {}, "readings": {}})); pg.goto(URL)
        go = lambda ms=300: (pg.clock.run_for(ms), pg.wait_for_timeout(120)); go(); go(); T = pg.inner_text
        fits = lambda: pg.evaluate("document.documentElement.scrollWidth") <= w
        pg.screenshot(path=f"out/read-{name}-today.png"); pg.click("#am-r"); go()
        assert "In the beginning God created the heavens and the earth." in T("#rdt") or "Psalm" in T("#title"), T("#rdt")[:200]
        assert fits(); pg.screenshot(path=f"out/read-{name}-text.png", full_page=True)
        if goals:
            assert "Today’s reading, 1 of" in T("#sub") and "Creation and beginnings" in T("#sub"), T("#sub")
            n = 1
            while pg.locator("#rd-next").count(): pg.click("#rd-next"); go(); n += 1; assert n < 6; assert pg.evaluate("scrollY") == 0
            assert n == 3 and "last one" in T("#rde"); pg.click("#rd-log"); go(); assert pg.locator("#bpc input:checked").count() >= 2
            pg.fill("#bn", "Good"); pg.click("#fb .main"); go(); assert "Logged today" in T("#rde")
            pg.click("#rd-home"); go(); assert "1 of 1 done" in T("#morning") or "All done" in T("#morning"); pg.evaluate("location.hash='bible'"); go(); assert "Read ahead" in T("#upnext")
            pg.screenshot(path=f"out/read-{name}-bible.png"); assert fits()
        else:
            pg.click("#rd-log"); go(); assert pg.input_value("#bb") == "Genesis" and pg.input_value("#b1") == "1"; pg.click("#fb .main"); go(); assert "Logged today" in T("#rde")
            pg.click("#rd-n"); go(); assert T("#title") == "Genesis 2" and "Log this chapter" in T("#rde"); pg.go_back(); go(); assert T("#title") == "Genesis 1"
        # jump anywhere, and the links to other translations follow
        pg.evaluate("location.hash='read-GEN-3'"); go(); pg.select_option("#rdb", "Psalms"); go(); pg.select_option("#rdc", "23"); go(); assert T("#title") == "Psalm 23" and "The LORD is my shepherd" in T("#rdt") and "A Psalm of David" in T("#rdt")
        assert pg.evaluate("[...document.querySelectorAll('#rdv a')].map(a=>a.href)") == [f"https://www.bible.com/bible/{v}/PSA.23.{t}" for t, v in [("NLT", 116), ("ESV", 59), ("NKJV", 114)]]
        pg.screenshot(path=f"out/read-{name}-psalm.png", full_page=True)
        size = lambda: pg.evaluate("parseFloat(getComputedStyle(document.querySelector('#rdt')).fontSize)"); was = size()
        for _ in range(3): pg.click("#rdp"); go()
        assert size() == 31 > was and pg.is_disabled("#rdp") and fits() and pg.evaluate("S.settings.view.text") == 4
        for h in ["DEU-32", "PSA-119", "1CH-1", "MAT-1", "ACT-17"]: pg.evaluate(f"location.hash='read-{h}'"); go(); assert fits(), h
        pg.screenshot(path=f"out/read-{name}-big.png")
        pg.evaluate("location.hash='read-REV-22'"); go(); assert pg.locator("#rd-n").count() == 0 and pg.locator("#rd-p").count() == 1
        for bad in ["read-XXX-1", "read-GEN-51", "read-GEN-0", "read-"]: pg.evaluate(f"location.hash='{bad}'"); go(); assert T("#title") == "Bible reading", bad
        assert not pg.is_visible("#rdw")      # saving for offline is for the website only
        # a book that won't load can be tried again
        (OUT / "bible/JOB.js").rename(OUT / "JOB.js"); pg.evaluate("location.hash='read-JOB-1'"); go(); assert "didn’t open" in T("#rdt"); (OUT / "JOB.js").rename(OUT / "bible/JOB.js"); pg.click("#rdr"); go(); assert "land of Uz" in T("#rdt")
        # in the Android app the links go through the phone
        pg.evaluate("window.nativeApp={openBible:(...a)=>window.went=a}"); pg.click("#rdv a >> nth=0"); assert pg.evaluate("went") == [116, "JOB.1.NLT"]
        assert not errs, errs
    print("reading ok")
