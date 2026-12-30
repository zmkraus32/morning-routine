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
T0=(dt.date(2027,1,14)-dt.date(1970,1,1)).days
g=lambda i,s,n,u:{"id":i,"title":"Goal "+i,"source":s,"start":20819,"target":n,"unit":u,"current":0,"created":20815,"deadline":21183,"milestones":[]}
seed={"habits":{"sweets":{"id":"sweets","title":"Check in on yesterday","kind":"sweets","morning":True,"order":5.5,"timesPerWeek":7,"created":20815,"done":[]}},"goals":{"b":g("b","books",12,"books"),"s":g("s","screen",300,"days")},"reviews":{}}
csv='Book Id,Title,Author,Author l-f,ISBN,My Rating,Date Read,Date Added,Bookshelves,Exclusive Shelf,My Review\n1,"Dune, Part One",Frank Herbert,"Herbert, Frank","=""0441013597""",5,2027/01/05,2026/11/01,,read,"Great, ""really"""\n2,Old One,A,A,,4,2019/03/01,2018/01/01,,read,\n3,Reading Now,B,B,,0,,2026/12/01,currently-reading,currently-reading,\n4,Someday <i>x</i>,C,C,,0,,2026/12/02,to-read,to-read,\n'
f=lambda t,n:{"name":n,"mimeType":"text/csv","buffer":t.encode()}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for w in(390,1000):
        c=b.new_context(viewport={"width":w,"height":900},timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.clock.install(time=dt.datetime(2027,1,14,12,0,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(seed));pg.goto(PAGE)
        go=lambda ms=250:(pg.clock.run_for(ms),pg.wait_for_timeout(60));T=pg.inner_text;go();go()
        nav=pg.evaluate("[document.querySelector('nav').scrollWidth,document.querySelector('nav').clientWidth]");assert nav[0]<=nav[1],nav
        pg.click("#c-sweets");pg.fill("#sh","3");pg.fill("#sm","75");pg.click("#fs .main");assert pg.is_visible("#serr");pg.fill("#sm","10");pg.fill("#sx","2.5");pg.screenshot(path=f"out/9{w}d.png");pg.click("#fs .main");go()
        m=T("#morning");assert "3 h 10 min of 2 h 30 min" in m and "40 min over your limit" in m and "0 of 300 days" in m,m
        pg.click("#c-sweets");assert pg.input_value("#sm")=="10" and pg.input_value("#sx")=="2.5";pg.fill("#sh","2");pg.click("#fs .main");go();assert "Within your limit" in T("#morning") and "1 of 300 days" in T("#morning")
        pg.click("#c-sweets");pg.fill("#sh","");pg.fill("#sm","");pg.click("#fs .main");go();assert "screen" not in pg.evaluate(f"S.days.d{T0-1}")
        pg.click("#c-sweets");pg.fill("#sh","2");pg.click("#fs .main");go()
        pg.evaluate("location.hash='bible'");go();pg.click("#sg-books");go();assert pg.get_attribute("#n-track","aria-current")=="page" and T("#title")=="Books"
        for ti,st in (("Reading Now","Reading"),("Someday <i>x</i>","Want to read"),("Dune","Finished")):
            pg.click("#v-books [data-open=k]");pg.fill("#kt",ti);pg.select_option("#ks",st);pg.click("#fk .main");go()
        assert "1 finished in 2027, 1 in progress" in T("#sub") and "Someday <i>x</i>" in T("#kwant")
        pg.click("#know [data-f=kp]");pg.fill("#kp","140");pg.click("#fk .main");assert pg.is_visible("#kerr");pg.fill("#kp","45");pg.click("#fk .main");go();assert "45% read" in T("#know")
        pg.click("#kwant [data-st]");go();pg.screenshot(path=f"out/9{w}.png",full_page=True);pg.click("#know [data-fi] >> nth=0");go();assert "2 finished in 2027" in T("#sub")
        pg.click("#n-goals");go();assert "2 of 12 books" in T("#goals") and "Books list" in T("#goals")
        pg.evaluate("location.hash='health'");go();pg.select_option("#metric","screen");go();assert "From 2 to 2" in T("#cnote") and "2 h" in T("#hsum"),T("#cnote")
        pg.click("#n-review");go();assert "Phone, daily average" in T("#sum") and "Books finished" in T("#sum")
        for v in("books","health"):
            pg.evaluate(f"location.hash='{v}'");go(50);assert pg.evaluate("document.documentElement.scrollWidth")<=w,v
        assert not errs,errs;print(w,"ok",nav)
