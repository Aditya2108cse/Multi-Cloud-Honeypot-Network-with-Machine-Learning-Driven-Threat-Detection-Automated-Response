import os, subprocess, sys, tempfile,time,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
from backend.security import create_user
with tempfile.TemporaryDirectory() as temp:
    os.environ["SENTINEL_DB_PATH"]=str(Path(temp)/"smoke.db")
    os.environ["SENTINEL_DATABASE_URL"]=""
    os.environ["SENTINEL_WEB_ROOT"]=str(Path("frontend/dist").resolve())
    create_user("smoke_admin","test-only-password","admin")
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port","18807"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen("http://127.0.0.1:18807/api/ready",timeout=1);break
            except OSError:time.sleep(.2)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),headless=True,args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1440,"height":900})
            errors=[]
            page.on("pageerror",lambda err:errors.append(str(err)))
            page.goto("http://127.0.0.1:18807")
            page.get_by_label("Username").fill("smoke_admin")
            page.get_by_label("Password").fill("test-only-password")
            page.get_by_role("button",name="Sign in").click()
            page.get_by_role("heading",name="Security overview").wait_for(timeout=15000)
            page.get_by_role("button",name="Generate events").click()
            page.get_by_text("80 events stored").wait_for()
            page.get_by_role("link",name="Detections",exact=True).click()
            page.get_by_role("heading",name="Behavioral detections").wait_for()
            page.get_by_role("link",name="Global Intelligence",exact=True).click()
            page.get_by_role("heading",name="Global threat intelligence").wait_for()
            page.locator(".soc-case-button").filter(has_text="Equifax").wait_for()
            page.get_by_label("Region").select_option("Europe")
            page.locator(".soc-case-button").filter(has_text="WannaCry").wait_for()
            page.get_by_role("button",name="CISA KEV catalog").click()
            page.get_by_text("No validated CISA cache",exact=False).wait_for()
            page.get_by_role("link",name="Incident Review").click()
            page.get_by_role("heading",name="Incident review").wait_for()
            page.set_viewport_size({"width":390,"height":844})
            page.get_by_role("button",name="Open navigation").click()
            page.get_by_role("link",name="Dashboard",exact=True).click()
            page.get_by_role("heading",name="Security overview").wait_for()
            page.wait_for_timeout(500)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),"mobile page horizontal overflow"
            page.get_by_role("button",name="Dark theme").click()
            assert page.locator("html").evaluate("el=>el.classList.contains('dark')")
            page.get_by_role("button",name="Sign out").click()
            page.get_by_label("Username").wait_for()
            assert not errors,errors
            print("PASS desktop/mobile browser: login, generation, detection, intelligence filter, empty feed, incident navigation, mobile menu, theme, logout; no page errors.")
            browser.close()
    finally:proc.terminate();proc.wait(timeout=10)
