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
import json,re,datetime as dt
from playwright.sync_api import sync_playwright
src=open(CORE).read();FAKE=re.search(r'FAKE = r"""(.*?)"""',src,re.S).group(1)
day=20815
seed={"habits":{"bible":{"id":"bible","title":"Read the Bible","kind":"bible","morning":True,"order":1,"timesPerWeek":7,"created":day,"done":[]},"move":{"id":"move","title":"Work out or ride on Zwift","kind":"move","morning":True,"order":2,"timesPerWeek":5,"created":day,"done":[]}},"goals":{},"reviews":{}}
open('out/g.csv','w').write('\ufeffActivity Type,Date,Favorite,Title,Distance,Calories,Time,Avg HR\nVirtual Cycling,2026-12-26 06:10:00,false,"Zwift - Watopia, Hilly",12.41,410,00:45:30,142\nStrength Training,2026-12-24 06:15:00,false,Strength,0.00,200,00:30:00,--\nRunning,2026-11-30 07:00:00,false,Run,3.1,300,00:31:12,150\n')
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for name,w,sch in [("p",390,"light"),("w",1100,"dark")]:
        c=b.new_context(viewport={"width":w,"height":850},color_scheme=sch,timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2026,12,28,21,45,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(seed));pg.goto(PAGE)
        go=lambda ms=250:(pg.clock.run_for(ms),pg.wait_for_timeout(60))
        shot=lambda n,f=False:pg.screenshot(path=f"out/2{name}-{n}.png",full_page=f)
        go();assert pg.evaluate("BOOKSUM=(()=>{let n=0;document.querySelectorAll('#bb option').forEach(o=>n++);return n})()")==67
        assert "0 of 2 done" in pg.inner_text("#morning")
        pg.click("#am-b");assert pg.input_value("#bb")=="Genesis";pg.select_option("#bb","John");pg.select_option("#b1","1");pg.select_option("#b2","3");pg.fill("#bt","New birth");pg.fill("#bn","Nicodemus <i>asks</i>");pg.click("#fb .main");go()
        if "1 of 2 done" not in pg.inner_text("#morning"): print("DBG",repr(pg.inner_text("#morning")),pg.evaluate("[document.querySelector('#db').open,JSON.stringify(S.readings||0),JSON.stringify(S.habits),document.getElementById('toast').hidden]"),errs)
        assert "1 of 2 done" in pg.inner_text("#morning") and "John 1–3" in pg.inner_text("#morning")
        shot("today",name=="w")
        pg.click("#am-z");assert pg.input_value("#ak")=="Zwift ride";pg.fill("#am","40");pg.click("#fa .main");go()
        assert "All done" in pg.inner_text("#morning") and "Zwift ride, 40 min" in pg.inner_text("#morning")
        pg.evaluate("location.hash='bible'");go();assert "3 of 1,189 chapters" in pg.inner_text("#sub"),pg.inner_text("#sub");shot("bible")
        pg.click("#ch-4");assert pg.input_value("#b1")=="4";pg.click("#fb .main");go();assert "4 of 1,189" in pg.inner_text("#sub")
        pg.fill("#bq","nicodemus");go();assert pg.locator("#blist article").count()==1;pg.fill("#bq","");go()
        pg.locator("#blist [data-eb]").first.click();pg.click("#bdel");go();assert day in pg.evaluate("S.habits.bible.done")
        pg.locator("#blist [data-eb]").first.click();pg.click("#bdel");go();assert pg.evaluate("S.habits.bible.done")==[];pg.click("#tu");go();assert pg.evaluate("S.habits.bible.done")==[day]
        pg.evaluate("location.hash='health'");go();assert "Zwift ride" in pg.inner_text("#acts");pg.click("#acts [data-xa]");go();assert pg.evaluate("S.habits.move.done")==[];pg.click("#tu");go();assert pg.evaluate("S.habits.move.done")==[day] and "40 min" in pg.inner_text("#acts")
        pg.click("[data-open=v]");pg.fill("#vs","7.5");pg.fill("#vr","54");pg.click("#fv .main");go();assert "7.5 h" in pg.inner_text("#hsum");shot("health",True)
        pg.click("[data-open=v]");assert pg.input_value("#vr")=="54";pg.click("#dv [data-x]")
        pg.evaluate("location.hash='projects'");go();pg.click("[data-open=p]");pg.fill("#pt","Paint the hallway");pg.fill("#pk","Buy paint\nTape trim");pg.fill("#pb","200");pg.fill("#pp","245.5");pg.click("#fp .main");go()
        pg.locator("[data-pt]").first.click();go();t=pg.inner_text("#plist");assert "In progress" in t and "$245.50 spent of $200" in t,t;shot("projects")
        pg.click("#n-review");go();assert "Chapters read" in pg.inner_text("#sum");pg.click("#n-me");go(50);pg.click("#dl");go(50);open("out/backup.json","w").write(pg.evaluate("SAVED.data"))
        for v in ["today","bible","health","projects","goals","review"]:
            pg.evaluate(f"location.hash='{v}'");go(50);assert pg.evaluate("document.documentElement.scrollWidth")<=w,v
        print(name,"ok",errs,"nav",pg.evaluate("[document.querySelector('nav').scrollWidth,document.querySelector('nav').clientWidth]"));assert not errs;c.close()
