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
H=lambda i,t,o,k=None,sh=False:{"id":i,"title":t,"morning":True,"order":o,"timesPerWeek":5,"created":20815,"done":[],"short":sh,**({"kind":k} if k else {})}
seed={"habits":{x["id"]:x for x in [H("wake","Wake up",1),H("coffee","Coffee",2),H("dog","Walk the dog",2.5,None,True),H("bible","Read the Bible",3,"bible",True),H("move","Work out or ride on Zwift",4,"move"),H("eat","Supplements and breakfast",5,None,True),H("focus","Pick one main thing for today",6,"focus")]},"goals":{"n":{"id":"n","title":"Read the New Testament","source":"nt","start":20819,"target":260,"unit":"chapters","current":0,"created":20815,"deadline":21183,"milestones":[]}},"reviews":{},"readings":{"r1":{"id":"r1","day":20819,"book":"Matthew","from":1,"to":4,"topic":"","notes":"n","prayer":""}},"projects":{"p":{"id":"p","title":"Hall","status":"Planned","tasks":[{"title":"Buy paint","done":False}],"created":1,"spent":0,"notes":""}}}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for w,sch in ((390,"light"),(1000,"dark")):
        c=b.new_context(viewport={"width":w,"height":900},color_scheme=sch,timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2027,1,4,12,0,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(seed));pg.goto(PAGE)
        go=lambda ms=250:(pg.clock.run_for(ms),pg.wait_for_timeout(60));T=pg.inner_text;go();go()
        assert "0 of 7" in T("#morning") and "7 habits left" in T("#sub")
        pg.click("#c-coffee");go();pg.click("#rough");go();m=T("#morning")
        assert "Short morning" in m and "1 of 4 done" in m and "Skipping today: Wake up, Work out" in m,m
        assert "3 habits left" in T("#sub"),T("#sub")
        pg.screenshot(path=f"out/6{w}t.png",full_page=True)
        pg.click("#c-dog");pg.click("#c-eat");pg.click("#c-bible");assert pg.input_value("#bb")=="Matthew" and pg.input_value("#b1")=="5";pg.click("#fb .main");go();assert "All done" in T("#morning")
        pg.click("#rough");go();assert "4 of 7" in T("#morning")
        pg.click("#c-focus");assert pg.locator("#fol option").count()==1;pg.fill("#fo","Ship <b>it</b>");pg.click("#ff .main");go()
        assert "Ship <b>it</b>" in T("#one") and "5 of 7" in T("#morning");pg.click("#one-t");go();assert "done" in T("#one")
        pg.evaluate("location.hash='bible'");go();assert "5 of 260 New Testament" in T("#sub") and "Matthew 6" in T("#upnext") and pg.locator("#chap .rd").count()==5
        assert pg.input_value("#kbook")=="Matthew";pg.screenshot(path=f"out/6{w}b.png")
        pg.click("#ch-2");assert T("#dbt")=="Edit entry";pg.click("#db [data-x]");pg.click("#ch-9");assert pg.input_value("#b1")=="9";pg.click("#db [data-x]")
        pg.click("#kprev");go();assert pg.input_value("#kbook")=="Malachi";pg.select_option("#kbook","Psalms");go();assert pg.locator("#chap .chs button").count()==30;pg.click("#rg-4");go();assert pg.is_visible("#ch-150")
        pg.click("#up-go");assert pg.input_value("#b1")=="6";pg.click("#fb .main");go();assert "Matthew 7" in T("#upnext") and pg.input_value("#kbook")=="Matthew"
        pg.click("#n-review");go();assert "Main things finished" in T("#sum")
        pg.click("#n-today");go();pg.click("#eh-dog");assert pg.is_checked("#hs");pg.click("#dh [data-x]")
        for v in("today","bible"):
            pg.evaluate(f"location.hash='{v}'");go(50);assert pg.evaluate("document.documentElement.scrollWidth")<=w
        assert not errs,errs;print(w,"ok")
