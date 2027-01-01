import os, pathlib
HERE = pathlib.Path(__file__).resolve().parent
import sys; sys.path.insert(0, str(HERE.parent / "tools"))
from claude_page import page
(HERE / "out").mkdir(exist_ok=True)
(HERE / "out/claude.html").write_text(page())
PAGE = (HERE / "out/claude.html").as_uri()
CORE = HERE / "test_core.py"
os.chdir(HERE)
os.makedirs("out", exist_ok=True)
import json
from playwright.sync_api import sync_playwright

FAKE = r"""
(()=>{const S=%s, L=[];
const snap=k=>({docs:Object.entries(S[k]||{}).map(([id,d])=>({id,exists:true,data:()=>Object.freeze(d)})),metadata:{fromCache:false}});
const fire=()=>{window.keep(JSON.stringify(S));L.forEach(([k,f])=>f(snap(k)))};
const db={doc:p=>{const[k,id]=p.split('/');return{set:async d=>{await new Promise(r=>setTimeout(r,30));if(window.FAIL)throw{code:'unavailable'};(S[k]??={})[id]=JSON.parse(JSON.stringify(d));fire()},delete:async()=>{delete S[k][id];fire()}}},
collection:k=>({onSnapshot:f=>{L.push([k,f]);setTimeout(()=>f(snap(k)),20)}})};
window.S=S;window.claude={use:async n=>n==='db'?db:{save:async x=>window.SAVED=x}}})();
"""
import datetime as dt
day = (dt.date(2026, 12, 28) - dt.date(1970, 1, 1)).days
seed = {"habits": {
    "a": {"id": "a", "title": "Exercise", "timesPerWeek": 3, "created": day - 60, "done": [day - i for i in range(1, 60) if i % 2]},
    "b": {"id": "b", "title": "Read <b>20</b> minutes", "timesPerWeek": 7, "created": day - 60, "done": [day - i for i in range(1, 12)]}},
    "goals": {"g": {"id": "g", "title": "Read 12 books", "target": 12, "unit": "books", "current": 3, "created": day - 100, "deadline": day + 100, "milestones": []},
              "m": {"id": "m", "title": "Finish a home project", "target": 0, "unit": "", "current": 0, "created": day, "deadline": day + 184,
                    "milestones": [{"title": "Set the budget", "done": False}, {"title": "Buy materials", "done": False}]}},
    "reviews": {}}

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for name, w, h, scheme in [("phone", 390, 800, "light"), ("wide", 1100, 800, "dark")]:
        c = b.new_context(viewport={"width": w, "height": h}, color_scheme=scheme, timezone_id="America/New_York")
        pg = c.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2026, 12, 28, 21, 30, tzinfo=dt.timezone.utc))
        box=[json.dumps(seed)]; pg.expose_function('keep', lambda t: box.__setitem__(0,t)); pg.add_init_script(FAKE % json.dumps(seed))
        pg.goto(PAGE)
        go = lambda ms: (pg.clock.run_for(ms), pg.wait_for_timeout(50))
        go(200)
        pg.screenshot(path=f"out/{name}-today.png")
        assert pg.inner_text("#title") == "Monday, December 28", pg.inner_text("#title")
        assert pg.inner_text("#sub") == "2 habits left today"
        assert "11-day streak" in pg.inner_text("#habits")
        pg.click(f"#d-b-{day}"); go(200)
        assert "12-day streak" in pg.inner_text("#habits")
        assert pg.evaluate("document.activeElement.id") == f"d-b-{day}"
        assert day in pg.evaluate("S.habits.b.done")
        # fast double tap ends unchanged
        pg.click(f"#d-a-{day}"); pg.click(f"#d-a-{day}"); go(300)
        assert day not in pg.evaluate("S.habits.a.done")
        # failed save rolls back
        pg.evaluate("window.FAIL=1"); pg.click(f"#d-a-{day}"); go(200)
        assert pg.get_attribute(f"#d-a-{day}", "aria-pressed") == "false" and pg.is_visible("#toast")
        pg.evaluate("window.FAIL=0")
        pg.click("#n-goals"); go(100)
        assert "Behind pace" in pg.inner_text("#goals")
        pg.click("#l-g"); pg.fill("#ln", "2.5"); pg.click("#fl .main"); go(200)
        assert "5.5 of 12 books" in pg.inner_text("#goals")
        pg.click("#s-m-0"); go(200); assert "1 of 2 milestones" in pg.inner_text("#goals")
        pg.screenshot(path=f"out/{name}-goals.png")
        pg.click("#eg-m"); pg.fill("#gm", "Set the budget\nHire help"); pg.click("#fg .main"); go(200)
        assert pg.evaluate("S.goals.m.milestones") == [{"title": "Set the budget", "done": True}, {"title": "Hire help", "done": False}]
        pg.click("#addg"); pg.click("#tpl .tp >> nth=-1"); pg.fill("#gt", "Run a 5K"); pg.fill("#gn", "abc"); pg.click("#fg .main")
        assert pg.is_visible("#gerr")
        pg.fill("#gn", ""); pg.fill("#gd", "2027-06-30"); go(50); pg.screenshot(path=f"out/{name}-edit.png"); pg.click("#fg .main"); go(200)
        new = [x for x in pg.evaluate("Object.values(S.goals)") if x["title"] == "Run a 5K"][0]
        assert new["target"] == 1 and new["deadline"] == (dt.date(2027, 6, 30) - dt.date(1970, 1, 1)).days
        pg.click(f"#eg-{new['id']}"); pg.click("#gdel"); go(200); assert "Run a 5K" not in pg.inner_text("#goals")
        pg.click("#tu"); go(200); assert "Run a 5K" in pg.inner_text("#goals")
        pg.click("#n-review"); go(50); pg.type("#well", "Kept reading"); go(1200)
        assert [r["wentWell"] for r in pg.evaluate("Object.values(S.reviews)")] == ["Kept reading"]
        pg.click("#n-me"); go(50); pg.click("#dl"); go(50)
        open("out/backup.json", "w").write(pg.evaluate("SAVED.data"))
        pg.screenshot(path=f"out/{name}-review.png")
        for v in ["today", "goals", "profile", "review"]:
            pg.evaluate(f"location.hash='{v}'"); go(50)
            assert pg.evaluate("document.documentElement.scrollWidth") <= w, v
        pg.add_init_script(FAKE % box[0]); pg.reload(); [go(200) for _ in range(5)]; assert pg.is_visible("#v-review") and pg.input_value("#well") == "Kept reading"
        assert not errs, errs
        print(name, "ok")
        c.close()
    b.close()
