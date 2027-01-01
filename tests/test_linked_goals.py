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
FAKE=re.search(r'FAKE = r"""(.*?)"""',open(CORE).read(),re.S).group(1)
E=lambda *a:(dt.date(*a)-dt.date(1970,1,1)).days
seed={"habits":{"bible":{"id":"bible","title":"Read the Bible","kind":"bible","morning":True,"order":1,"timesPerWeek":7,"created":20815,"done":[]},"move":{"id":"move","title":"Work out or ride on Zwift","kind":"move","morning":True,"order":2,"timesPerWeek":5,"created":20815,"done":[]},"pray":{"id":"pray","title":"Stretch","morning":False,"timesPerWeek":7,"created":20815,"done":[E(2027,1,2),E(2027,1,3)]}},
"goals":{"a":{"id":"a","title":"Read the whole Bible","source":"chapters","start":E(2027,1,1),"target":1189,"unit":"chapters","current":0,"created":20815,"deadline":E(2027,12,31),"milestones":[]},"b":{"id":"b","title":"Work out 5 days a week","source":"workouts","start":E(2027,1,1),"target":260,"unit":"workouts","current":0,"created":20815,"deadline":E(2027,12,31),"milestones":[]},"c":{"id":"c","title":"Finish 4 home projects","source":"projects","start":E(2027,1,1),"target":4,"unit":"projects","current":0,"created":20815,"deadline":E(2027,12,31),"milestones":[]}},"reviews":{},
"readings":{"old":{"id":"old","day":E(2026,12,29),"book":"Genesis","from":1,"to":9,"topic":"","notes":""}}}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for name,w,sch,date in [("dec",390,"light",(2026,12,28)),("jan",390,"light",(2027,1,5)),("jan-wide",1100,"dark",(2027,1,5))]:
        c=b.new_context(viewport={"width":w,"height":900},color_scheme=sch,timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.clock.install(time=dt.datetime(*date,12,0,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(seed));pg.goto(PAGE)
        go=lambda ms=250:(pg.clock.run_for(ms),pg.wait_for_timeout(60));T=lambda i:pg.inner_text(i)
        go();go();m=T("#morning");assert "Read the whole Bible" in m and "Work out 5 days" in m;assert "4 home projects" in T("#rest")
        if name=="dec":
            assert "Starts Jan 1" in m and "3.3 chapters a day" in m and "5 workouts a week" in m,m
        else:
            assert "0 of 1189" in m and "Behind" not in m,m
            pg.click("#am-b");pg.select_option("#bb","Genesis");pg.select_option("#b1","1");pg.select_option("#b2","4");pg.click("#fb .main");go()
            assert "4 of 1189 chapters, 4 today" in T("#morning"),T("#morning")
            pg.click("#am-z");pg.fill("#am","45");pg.click("#fa .main");go();assert "1 of 260 workouts, 1 today" in T("#morning"),T("#morning")
            pg.evaluate("location.hash='projects'");pg.click("[data-open=p]");pg.fill("#pt","Hall");pg.select_option("#ps","Done");pg.click("#fp .main");go()
            pg.click("#n-goals");go();g=T("#goals");assert "1 of 4 projects" in g and "morning routine" in g and "Projects tab" in g,g
            assert pg.locator("#l-a").count()==0
            pg.click("#addg"); pg.click("#tpl .tp >> nth=-1");pg.fill("#gt","Stretch 300 days");pg.select_option("#gs","habit:pray");pg.click("#fg .main");assert pg.is_visible("#gerr")
            pg.fill("#gn","300");pg.fill("#gf","2027-01-01");pg.screenshot(path=f"out/3{name}-edit.png");pg.click("#fg .main");go();assert "2 of 300 days" in T("#goals"),T("#goals")
            pg.click("#n-today");go();assert "Stretch 300" in T("#rest");pg.click("#eh-pray");pg.click("#hdel");go();pg.click("#n-goals");go();assert "2 of 300 days" in T("#goals") and "Log progress" in T("#goals")
            pg.click("#tu");go();assert "Log progress" not in T("#goals")
            pg.screenshot(path=f"out/3{name}-goals.png")
        pg.click("#n-today");go();pg.evaluate("document.querySelector('#toast').hidden=true");pg.screenshot(path=f"out/3{name}.png",full_page=True)
        for v in ["today","goals"]:
            pg.evaluate(f"location.hash='{v}'");go(50);assert pg.evaluate("document.documentElement.scrollWidth")<=w
        assert not errs,errs;print(name,"ok");c.close()
