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
H=lambda i,t,o,k=None:{"id":i,"title":t,"morning":True,"order":o,"timesPerWeek":5,"created":20815,"done":[],**({"kind":k} if k else {})}
seed={"habits":{x["id"]:x for x in [H("wake","Wake up",1),H("coffee","Coffee",2),H("bible","Read the Bible",3,"bible"),H("move","Work out or ride on Zwift",4,"move"),H("eat","Supplements and breakfast",5)]},"goals":{"n":{"id":"n","title":"Read the New Testament","source":"nt","start":20819,"target":260,"unit":"chapters","current":0,"created":20815,"deadline":21183,"milestones":[]}},"reviews":{}}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for w in (390,1000):
        c=b.new_context(viewport={"width":w,"height":900},timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2027,1,1,12,0,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(seed));pg.goto(PAGE)
        go=lambda ms=250:(pg.clock.run_for(ms),pg.wait_for_timeout(60));T=lambda:pg.inner_text("#morning");go();go()
        assert [t.strip() for t in pg.locator("#morning .am>div>p>b").all_inner_texts()]==["Wake up","Coffee","Read the Bible","Work out or ride on Zwift","Supplements and breakfast"]
        pg.click("#c-wake");pg.click("#c-coffee");go();assert "2 of 5" in T();pg.click("#c-coffee");go();assert "1 of 5" in T();pg.click("#c-coffee");go()
        pg.click("#c-bible");assert pg.input_value("#bb")=="Matthew";pg.click("#fb .main");go();assert "3 of 5" in T()
        pg.locator("#morning").screenshot(path=f"out/5{w}.png")
        pg.click("#c-bible");assert pg.inner_text("#dbt")=="Edit entry";pg.click("#db [data-x]")
        pg.click("#c-move");pg.fill("#am","30");pg.click("#fa .main");go();pg.click("#c-eat");go();assert "All done" in T()
        pg.click("#c-move");go();assert pg.is_visible("#v-health")
        assert pg.evaluate("document.documentElement.scrollWidth")<=w and not errs;print(w,"ok")
