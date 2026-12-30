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
seed={"habits":{"bible":{"id":"bible","title":"Read the Bible","kind":"bible","morning":True,"order":1,"timesPerWeek":5,"created":20815,"done":[]}},"goals":{"n":{"id":"n","title":"Read the New Testament","source":"nt","start":20819,"target":260,"unit":"chapters","current":0,"created":20815,"deadline":21183,"milestones":[]}},"reviews":{}}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome");c=b.new_context(viewport={"width":390,"height":900},timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.clock.install(time=dt.datetime(2027,1,1,12,0,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(seed));pg.goto(PAGE)
    go=lambda ms=250:(pg.clock.run_for(ms),pg.wait_for_timeout(60));T=pg.inner_text
    go();go();assert pg.evaluate("NTSUM=1") and "Next: Matthew 1" in T("#morning") and "About 5 chapters a week" in T("#morning"),T("#morning")
    pg.click("#am-b");assert pg.input_value("#bb")=="Matthew" and pg.input_value("#b1")=="1"
    pg.fill("#bn","Genealogy");pg.fill("#bp","Thank you <b>Lord</b>\nfor today");pg.screenshot(path="out/4e.png");pg.click("#fb .main");go()
    assert "prayer saved" in T("#morning") and "1 of 260 chapters, 1 today" in T("#morning"),T("#morning")
    pg.evaluate("location.hash='bible'");go();pg.select_option("#kbook","Genesis");go();pg.click("#ch-1");pg.click("#fb .main");go()
    pg.fill("#bq","lord");go();assert pg.locator("#blist article").count()==1 and "Thank you <b>Lord</b>" in T("#blist");pg.fill("#bq","");go();pg.screenshot(path="out/4b.png")
    pg.click("[data-open=b]");pg.select_option("#bb","");pg.fill("#bp","Only a prayer");pg.click("#fb .main");go();assert "Only a prayer" in T("#blist")
    pg.click("#n-goals");go();assert "1 of 260 chapters" in T("#goals"),T("#goals")
    assert not errs;print("ok")
