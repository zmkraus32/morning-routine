"""Profile and settings."""
import os, pathlib
HERE = pathlib.Path(__file__).resolve().parent
import sys; sys.path.insert(0, str(HERE.parent / "tools"))
from claude_page import page
(HERE / "out").mkdir(exist_ok=True)
(HERE / "out/profile.html").write_text(page())
PAGE = (HERE / "out/profile.html").as_uri()
os.chdir(HERE)
import json, re, datetime as dt
from playwright.sync_api import sync_playwright
FAKE = re.search(r'FAKE = r"""(.*?)"""', open(HERE / "test_core.py").read(), re.S).group(1)
D = (dt.date(2027, 1, 4) - dt.date(1970, 1, 1)).days
h = lambda i, t, o, **k: {"id": i, "title": t, "morning": True, "order": o, "timesPerWeek": 7, "created": D - 9, "done": [], **k}
seed = {"habits": {"wake": h("wake", "Wake up", 1, done=[D - 2, D - 1]), "check": h("check", "Check in", 2, kind="sweets", limit=8, screenLimit=150)},
        "goals": {}, "reviews": {}, "readings": {"r": {"id": "r", "day": D - 3, "book": "Genesis", "from": 1, "to": 3, "topic": "", "notes": ""}},
        "settings": {"view": {"id": "view", "pages": ["bible", "books"], "text": 2}}}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for name, w, sch in [("phone", 390, "light"), ("small", 360, "dark"), ("wide", 1100, "light")]:
        c = b.new_context(viewport={"width": w, "height": 850}, color_scheme=sch, timezone_id="America/New_York"); pg = c.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2027, 1, 4, 13, tzinfo=dt.timezone.utc)); pg.add_init_script("window.keep=()=>{};" + FAKE % json.dumps(seed)); pg.goto(PAGE)
        go = lambda ms=300: (pg.clock.run_for(ms), pg.wait_for_timeout(60)); go(); go(); T = pg.inner_text
        fits = lambda: pg.evaluate("document.documentElement.scrollWidth") <= w
        assert T("#sub") == "2 habits left today" and fits()
        # the week buttons keep their full width
        assert pg.evaluate("[...document.querySelectorAll('#wprev,#wnext')].every(x => x.offsetWidth > 90)")
        pg.screenshot(path=f"out/profile-{name}-before.png"); pg.click("#n-me"); go()
        assert T("#title") == "Profile and settings" and pg.get_attribute("#n-me", "aria-current") == "page" and pg.locator("nav [aria-current]").count() == 0
        stats = T("#pstat"); assert "Days checked in\n2" in stats and "Bible chapters read\n3" in stats and "Jan 1, 2027" in stats and "Workouts" not in stats, stats
        assert "Claude version" in T("#nkeep") and not pg.is_visible("#napp") and not pg.is_visible("#nrs") and pg.is_visible("#dl") and not pg.is_visible("#nset")
        # a name, saved as typed, and never treated as markup
        pg.type("#pname", "<b>Zeph"); go(900); assert pg.evaluate("S.settings.profile.name") == "<b>Zeph" and T("#n-me") == "<" and pg.evaluate("document.activeElement.id") == "pname"
        pg.fill("#pname", "Zeph"); pg.press("#pname", "Enter"); pg.click("#n-today"); go(); assert T("#sub") == "Good morning, Zeph. 2 habits left today" and T("#n-me") == "Z", T("#sub"); assert fits()
        pg.screenshot(path=f"out/profile-{name}-today.png"); pg.click("#n-me"); go()
        # colors
        bg = lambda: pg.evaluate("getComputedStyle(document.body).backgroundColor"); auto = bg()
        pg.click("#pth-dark"); go(); dark = bg(); pg.click("#pth-light"); go(); light = bg(); assert dark != light and auto == (dark if sch == "dark" else light)
        assert pg.get_attribute("#pth-light", "aria-pressed") == "true"; pg.click("#pth-auto"); go(); assert bg() == auto and "theme" not in pg.evaluate("S.settings.view")
        assert pg.evaluate("S.settings.view.pages") == ["bible", "books"]
        assert pg.input_value("#ptx") == "2"; pg.select_option("#ptx", "4"); go(); assert pg.evaluate("S.settings.view.text") == 4
        # limits are the same ones the morning check-in uses
        assert pg.input_value("#psw") == "8" and pg.input_value("#psc") == "2.5"
        pg.fill("#psw", "6"); pg.fill("#psc", "2"); pg.press("#psc", "Tab"); go(); q = pg.evaluate("S.habits.check"); assert q["limit"] == 6 and q["screenLimit"] == 120
        pg.fill("#psw", "-3"); pg.press("#psw", "Tab"); go(); assert pg.evaluate("S.habits.check.limit") == 6 and "whole number" in T("#tt")
        pg.fill("#psw", ""); pg.press("#psw", "Tab"); go(); assert "limit" not in pg.evaluate("S.habits.check")
        pg.evaluate("document.querySelector('#toast').hidden=true"); assert "Bible, Books" in T("#ptr") and fits(); pg.screenshot(path=f"out/profile-{name}.png", full_page=True)
        pg.click("[data-go=choose]"); go(); assert T("#title") == "What do you want to track?"
        # blank name goes back to the plain greeting
        pg.click("#n-me"); go(); pg.fill("#pname", "  "); pg.press("#pname", "Enter"); pg.click("#n-today"); go(); assert T("#sub") == "2 habits left today"
        pg.click("#n-review"); go(); assert not pg.is_visible("#dl") and fits()
        assert not errs, errs
    print("profile ok")
