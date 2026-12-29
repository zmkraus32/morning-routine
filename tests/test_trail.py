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
S=20819
def seed(done,ch):
    g=lambda i,t,s,n,u:{"id":i,"title":t,"source":s,"start":S,"target":n,"unit":u,"current":0,"created":20815,"deadline":21183,"milestones":[]}
    r={};k=0
    from itertools import chain
    B=[("Matthew",28),("Mark",16),("Luke",24),("John",21),("Acts",28),("Romans",16)]
    for b,n in B:
        t=min(n,ch-k)
        if t>0:r[b]={"id":b,"day":S,"book":b,"from":1,"to":t,"topic":"","notes":""};k+=t
    return {"habits":{"move":{"id":"move","title":"Work out","kind":"move","morning":True,"order":1,"timesPerWeek":5,"created":20815,"done":list(range(S,S+done))}},"goals":{"a":g("a","NT","nt",260,"chapters"),"b":g("b","Work out","workouts",260,"workouts"),"c":g("c","4 projects","projects",4,"projects")},"reviews":{},"readings":r}
with sync_playwright() as p:
    b=p.chromium.launch(channel="chrome")
    for n,w,sch,date,sd in [("a",390,"light",(2026,12,28),seed(0,0)),("b",390,"light",(2027,6,1),seed(130,128)),("c",390,"dark",(2027,6,1),seed(60,80)),("d",1100,"light",(2027,6,1),seed(110,100)),("e",390,"light",(2027,1,1),{"habits":{},"goals":{},"reviews":{}})]:
        c=b.new_context(viewport={"width":w,"height":800},color_scheme=sch,timezone_id="America/New_York");pg=c.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.clock.install(time=dt.datetime(*date,15,0,tzinfo=dt.timezone.utc));pg.add_init_script("window.keep=()=>{};"+FAKE%json.dumps(sd));pg.goto(PAGE)
        for _ in range(3):pg.clock.run_for(200);pg.wait_for_timeout(50)
        print(n,"|",pg.inner_text("#cl1"),"|",pg.inner_text("#cl2"));pg.screenshot(path=f"out/7{n}.png")
        pg.click("#n-review");pg.wait_for_timeout(80);assert pg.is_visible("#grid") and not pg.is_visible("#climb");pg.screenshot(path=f"out/7{n}r.png",full_page=True)
        assert pg.evaluate("document.documentElement.scrollWidth")<=w and not errs,errs
    print("ok")
