"""Goal templates and Bible reading plans."""
import os, pathlib
HERE = pathlib.Path(__file__).resolve().parent
import sys; sys.path.insert(0, str(HERE.parent / "tools"))
from claude_page import page
(HERE / "out").mkdir(exist_ok=True)
# The page keeps its functions to itself, so this copy lets the test reach them.
end = "})();\n}\n</script>"
html = page(); assert html.count(end) == 1
(HERE / "out/plans.html").write_text(html.replace(end, "})();\nwindow.X = s => eval(s);\n}\n</script>"))
PAGE = (HERE / "out/plans.html").as_uri()
os.chdir(HERE)
import json, re, datetime as dt
from playwright.sync_api import sync_playwright
FAKE = re.search(r'FAKE = r"""(.*?)"""', open(HERE / "test_core.py").read(), re.S).group(1)
E = lambda *a: (dt.date(*a) - dt.date(1970, 1, 1)).days
S0, END = E(2027, 1, 1), E(2027, 12, 31)
habit = {"id": "bible", "title": "Read the Bible", "kind": "bible", "morning": True, "order": 1, "timesPerWeek": 7, "created": 20815, "done": []}
NT = {"id": "nt", "title": "Read the New Testament", "source": "nt", "start": S0, "target": 260, "unit": "chapters", "current": 0, "created": 20815, "deadline": END, "milestones": []}
seed = {"habits": {"bible": habit}, "goals": {"nt": NT}, "reviews": {},
        "readings": {"old": {"id": "old", "day": S0, "book": "Matthew", "from": 1, "to": 1, "topic": "", "notes": "Old note"}}}

# Reads what the plan offers, on the days `reads` allows, and reports how it went.
SIM = """([scope, order, per, skip, years]) => {
  const keep = today, gs = got.goals, rs = got.readings, P = planList({scope, order}), start = dayNo(2027, 0, 1), end = dayNo(2026 + years, 11, 31), out = {max: 0, days: 0, seen: 0, twice: 0, left: 0};
  const seen = new Set();
  got.goals = [{id: 'p', title: 'p', source: 'plan', plan: {scope, order, perWeek: per}, target: P.list.length, unit: 'chapters', current: 0, created: start, start, deadline: end, milestones: []}]; got.readings = [];
  for (let d = start; d <= end; d++) {
    if ((d - start) % 7 >= per || (d - start >= skip[0] && d - start < skip[1])) continue;
    today = d; const pl = planNow(); if (!pl) break;
    for (const c of pl.offer) { if (seen.has(c)) out.twice++; seen.add(c) }
    out.max = Math.max(out.max, pl.offer.length); out.days++;
    const [a, ...also] = join(pl.offer); got.readings.push({id: 'x' + d, day: d, ...a, also});
  }
  out.seen = seen.size; out.left = P.list.length - seen.size; got.goals = gs; got.readings = rs; today = keep; return out }"""

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    def start(w=390, sch="light", data=seed, date=(2027, 1, 2)):
        c = b.new_context(viewport={"width": w, "height": 900}, color_scheme=sch, timezone_id="America/New_York")
        pg = c.new_page(); pg.run = lambda js, *a: pg.evaluate("([js,a])=>{const f=X(js);return typeof f==='function'?f(...a):f}", [js, list(a)]); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.clock.install(time=dt.datetime(*date, 15, 0, tzinfo=dt.timezone.utc))
        pg.add_init_script("window.keep=()=>{};" + FAKE % json.dumps(data)); pg.goto(PAGE)
        go = lambda ms=300: (pg.clock.run_for(ms), pg.wait_for_timeout(60)); go(); go()
        return pg, go, lambda i: pg.inner_text(i)

    # every plan holds each of its chapters once, in both orders
    pg, go, T = start()
    for scope, size in [("ntps", 410), ("bible1", 1189), ("bible2", 1189)]:
        sets = []
        for order in ["straight", "topic"]:
            L = pg.run("a=>planList(a).list", {"scope": scope, "order": order})
            assert len(L) == len(set(L)) == size, (scope, order, len(L)); sets.append(set(L))
            secs = pg.run("a=>planList(a).sections.flatMap(x=>x.list)", {"scope": scope, "order": order})
            assert sorted(secs) == sorted(L)
        assert sets[0] == sets[1]
    real = pg.run("BOOKS.flatMap(([n,c])=>Array.from({length:c},(_,i)=>n+':'+(i+1)))")
    assert pg.run("planList({scope:'bible1',order:'straight'}).list") == real
    nt = pg.run("planList({scope:'ntps',order:'straight'}).list")
    assert [c for c in nt if not c.startswith("Psalms")] == real[-260:] and [c for c in nt if c.startswith("Psalms")] == [f"Psalms:{i}" for i in range(1, 151)]

    # following a plan finishes it on time, even after two missed weeks
    for scope, yrs, size, cap in [("ntps", 1, 410, 3), ("bible1", 1, 1189, 5), ("bible2", 2, 1189, 4)]:
        for order in ["straight", "topic"]:
            for per in [7, 5, 3]:
                for skip in [[0, 0], [60, 74]]:
                    r = pg.run(SIM, [scope, order, per, skip, yrs])
                    assert r["left"] == 0 and r["twice"] == 0, (scope, order, per, skip, r)
                    if per == 7: assert r["max"] <= cap, (scope, order, per, skip, r)

    for name, w, sch in [("phone", 390, "light"), ("small", 360, "dark"), ("wide", 1100, "dark")]:
        pg, go, T = start(w, sch)
        fits = lambda: pg.run("document.documentElement.scrollWidth") <= w
        goals = lambda: pg.run("Object.values(window.S.goals)")
        pg.click("#n-goals"); go(); pg.click("#addg"); t = T("#dt")
        for x in ["New Testament and Psalms in a year", "The whole Bible in a year", "The whole Bible in two years", "Work out 3 times a week", "Start from scratch"]: assert x in t, t
        pg.screenshot(path=f"out/plan-{name}-pick.png")
        # cancelling adds nothing
        pg.click("#dt [data-x]"); go(); assert len(goals()) == 1
        pg.click("#addg"); pg.click("#tpl >> text=New Testament and Psalms"); go()
        assert "About 1.1 chapters" in T("#rp") and "Replace my goal “Read the New Testament”" in T("#dr"), T("#dr")
        assert pg.input_value("#ra") == "2027-01-01"  # picks up where the goal it replaces began
        pg.select_option("#rs", "bible2"); assert pg.input_value("#rb") == "2028-12-31" and pg.input_value("#rt") == "The whole Bible in two years"
        pg.select_option("#rs", "ntps"); assert pg.input_value("#rb") == "2027-12-31"
        pg.fill("#rb", "2026-12-01"); pg.click("#fr .main"); assert pg.is_visible("#rerr"); pg.fill("#rb", "2027-12-31"); pg.dispatch_event("#rb", "change"); assert not pg.is_visible("#rerr")
        pg.select_option("#ro", "topic"); pg.select_option("#rw", "5"); go(); assert "by theme" in T("#rod") and "About 1.6 chapters" in T("#rp"), T("#rp")
        pg.screenshot(path=f"out/plan-{name}-form.png"); pg.click("#fr .main"); go()
        g = goals(); assert len(g) == 1 and g[0]["source"] == "plan" and g[0]["plan"] == {"scope": "ntps", "order": "topic", "perWeek": 5} and g[0]["target"] == 410, g
        # Matthew 1, logged before the plan, still counts
        assert "1 of 410 chapters" in T("#goals"), T("#goals"); assert fits()
        pg.run("document.querySelector('#toast').hidden=true"); pg.screenshot(path=f"out/plan-{name}-goals.png", full_page=True)
        # the morning step says what to read
        pg.click("#n-today"); go(); assert "Today: Psalm 8, Psalm 19" in T("#morning"), T("#morning"); pg.screenshot(path=f"out/plan-{name}-today.png")
        pg.evaluate("location.hash='bible'"); go(); up = T("#upnext"); assert "Creation and beginnings" in up and "Psalm 8, Psalm 19" in up, up
        assert "of 410 chapters in your plan" in T("#sub") and fits()
        # log it, with a note, then read ahead two passages
        pg.click("#up-go"); go(); assert "Today’s reading" in T("#bpl") and not pg.is_visible("#bbw"); pg.fill("#bn", "Made in him"); pg.click("#fb .main"); go()
        up = T("#upnext"); assert "Done for today" in up or "Psalm" in up, up
        n = 0
        while "Done for today" not in T("#upnext"):
            pg.click("#up-go"); go(); pg.click("#fb .main"); go(); n += 1; assert n < 4
        pg.click("#outline summary"); go(); assert "The cross and the empty tomb" in T("#outl") and "God’s law" not in T("#outl"); pg.screenshot(path=f"out/plan-{name}-bible.png", full_page=True); assert fits()
        pg.click("#up-go"); go(); assert "Reading ahead" in T("#bpl"); k = pg.locator("#bpc input").count(); pg.screenshot(path=f"out/plan-{name}-log.png")
        if k > 1:
            pg.click("#bpc label >> nth=0")
        pg.click("#bpx"); assert pg.is_visible("#bbw"); pg.select_option("#bb", "Jude"); pg.click("#fb .main"); go()
        assert any(r.get("book") == "Jude" and "also" not in r for r in pg.run("Object.values(window.S.readings)"))
        # changing the order keeps what's been read
        was = pg.run("live(Object.values(S.goals)[0]).current"); pg.click("#n-goals"); go(); pg.click("[data-eg]"); go(); assert T("#drt") == "Edit reading plan"
        pg.select_option("#ro", "straight"); pg.click("#fr .main"); go(); assert pg.run("live(Object.values(S.goals)[0]).current") == was
        assert pg.run("planNow().offer[0]") not in pg.run("[...readIn(0,99999)]")
        # delete and undo
        pg.click("[data-eg]"); pg.click("#rdel"); go(); assert not goals(); pg.click("#tu"); go(); assert goals()[0]["source"] == "plan"
        assert not pg.errs, pg.errs

    # one entry can hold several passages
    two = {"id": "two", "day": S0, "book": "Genesis", "from": 1, "to": 2, "also": [{"book": "Psalms", "from": 8, "to": 8}, {"book": "John", "from": 1, "to": 1}], "topic": "", "notes": "Both"}
    pg, go, T = start(data={**seed, "goals": {}, "readings": {**seed["readings"], "two": two}})
    pg.evaluate("location.hash='bible'"); go(); assert "Genesis 1–2, Psalm 8, John 1" in T("#blist") and "Matthew 1" in T("#blist"), T("#blist")
    assert pg.run("readIn(0,99999).size") == 5 and pg.run("tally({source:'nt'},0,99999)") == 2 and pg.run("tally({source:'chapters'},0,99999)") == 5
    pg.run("open('b','two')"); go(); assert "What I read" in T("#bpl") and pg.locator("#bpc input:checked").count() == 3
    pg.click("#bx-1"); pg.click("#fb .main"); go(); r = pg.run("S.readings.two")
    assert r["also"] == [{"book": "John", "from": 1, "to": 1}] and r["notes"] == "Both", r
    pg.run("open('b','two')"); pg.click("#bx-0"); pg.click("#fb .main"); go(); r = pg.run("S.readings.two"); assert r["book"] == "John" and "also" not in r, r
    pg.run("open('b','old')"); go(); assert pg.input_value("#bb") == "Matthew" and not pg.is_visible("#bpl"); pg.click("#db [data-x]"); go()

    # other templates fill in the goal form, scaled to what's left of the year, and turn on their page
    pg.click("#n-goals"); go(); pg.click("#addg"); pg.click("#tpl >> text=books"); go()
    assert pg.input_value("#gn") == "12" and pg.input_value("#gs") == "books"; pg.click("#fg .main"); go()
    assert "0 of 12 books" in T("#goals") and pg.run("has('books')")
    n = pg.run("TEMPLATES().length")
    for i in range(n):
        pg.click("#addg"); pg.click(f"#tpl .tp >> nth={i}"); go(); ok = pg.run("edit&&$(dlg[edit.k]).open"); assert ok, i
        f = pg.run("edit.k"); blank = i == n - 1
        if blank: pg.click("#dg [data-x]"); go(); continue
        before = pg.run("Object.keys(S.goals).length"); pg.click("#dr .main" if f == "r" else "#dg .main"); go()
        assert pg.run("Object.keys(S.goals).length") >= before and not pg.run("document.querySelector('dialog[open]')"), i
    assert not pg.errs, pg.errs
    pg, go, T = start(date=(2027, 7, 1)); pg.click("#n-goals"); go(); pg.click("#addg"); assert "Read 6 books" in T("#tpl") and "79 workouts" in T("#tpl"), T("#tpl")
    print("plans ok")
