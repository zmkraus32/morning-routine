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
T0=(dt.date(2027,1,14)-dt.date(1970,1,1)).days # Thursday; Mon = T0-3
wk=T0-10
days={f"d{d}":{"id":f"d{d}","day":d,"sweets":{"candy":1,"soda":0,"dessert":0}} for d in range(wk,wk+7)}
seed={"habits":{"sweets":{"id":"sweets","title":"Log yesterday's sweets","kind":"sweets","morning":True,"order":5.5,"timesPerWeek":7,"created":20815,"done":[]}},"goals":{"g":{"id":"g","title":"Keep sweets in check","source":"sweets","start":20819,"target":40,"unit":"weeks","current":0,"created":20815,"deadline":21183,"milestones":[]}},"reviews":{},"days":days}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for w in(390,1000):
        c=b.new_context(viewport={"width":w,"height":900},timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2027,1,14,12,0,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(seed));pg.goto(PAGE)
        go=lambda ms=250:(pg.clock.run_for(ms),pg.wait_for_timeout(60));T=pg.inner_text;go();go()
        assert "0 of 40 weeks" in T("#morning")
        pg.click("#c-sweets");assert T("#dst")=="How was yesterday?" and pg.input_value("#sy")=="2027-01-13"
        for _ in range(2):pg.click("[data-n=sc][data-by='1']")
        pg.click("[data-n=ss][data-by='1']");pg.click("[data-n=sd][data-by='-1']");pg.fill("#sl","8");pg.screenshot(path=f"out/8{w}d.png");pg.click("#fs .main");go()
        m=T("#morning");assert "Sweets: 3 (2 candy, 1 soda)" in m and "3 of 8" in m and "5 left" in m and "All done" in m and "1 of 40 weeks" in m,m
        assert pg.evaluate(f"S.days.d{T0-1}.sweets")=={"candy":2,"soda":1,"dessert":0}
        pg.click("#c-sweets");assert pg.input_value("#sc")=="2" and pg.input_value("#sl")=="8";pg.fill("#sd","7");pg.click("#fs .main");go();assert "2 over your limit" in T("#morning") and "7 desserts" in T("#morning")
        pg.screenshot(path=f"out/8{w}.png",full_page=True)
        pg.evaluate("location.hash='health'");go();assert "10 of 8" in T("#hsum").replace("\n"," "),T("#hsum");pg.select_option("#metric","sweets");go();assert "From 1 to 10" in T("#cnote")
        pg.click("#v-health [data-open=s]");pg.fill("#sc","x");pg.click("#fs .main");assert pg.is_visible("#serr");pg.click("#ds [data-x]")
        pg.click("#n-review");go();assert "10 of 8" in T("#sum")
        assert not errs and pg.evaluate("document.documentElement.scrollWidth")<=w,errs;print(w,"ok")
