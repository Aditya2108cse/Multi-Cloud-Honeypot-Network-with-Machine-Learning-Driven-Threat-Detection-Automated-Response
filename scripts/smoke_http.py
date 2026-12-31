import os, subprocess, sys, tempfile,time,urllib.request,json
from pathlib import Path
from backend.security import create_user
with tempfile.TemporaryDirectory() as temp:
    os.environ["SENTINEL_DB_PATH"]=str(Path(temp)/"smoke.db")
    os.environ["SENTINEL_DATABASE_URL"]=""
    os.environ["SENTINEL_WEB_ROOT"]=str(Path("frontend/dist").resolve())
    create_user("smoke_admin","test-only-password","admin")
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","backend.main:app","--host","127.0.0.1","--port","18807"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        def req(path, body=None, token=None):
            headers={"Content-Type":"application/json","X-Sentinel-Mode":"simulation"}
            if token: headers["Authorization"]="Bearer "+token
            return urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18807"+path, data=json.dumps(body).encode() if body is not None else None,headers=headers),timeout=4).read()
        for _ in range(50):
            try: req("/api/ready");break
            except OSError:time.sleep(.2)
        assert b"SafeNet Sentinel" in req("/")
        assert b"SafeNet Sentinel" in req("/detections")
        assert b"<svg" in req("/favicon.svg")
        html=req("/").decode()
        import re
        for path in re.findall(r'(?:src|href)="(/assets/[^"]+)"',html):
            assert len(req(path))>100
        token=json.loads(req("/api/auth/login",{"username":"smoke_admin","password":"test-only-password"}))["access_token"]
        assert json.loads(req("/api/simulation/generate",{"count":100},token))["inserted"]==100
        assert json.loads(req("/api/detections",token=token))["total_findings"]>0
        assert json.loads(req("/api/overview",token=token))["events"]==100
        assert len(json.loads(req("/api/report-data",token=token))["events"])==100
        assert len(json.loads(req("/api/intelligence",token=token))["historical_cases"])==13
        assert json.loads(req("/api/incidents",token=token))==[]
        print("PASS production HTTP smoke: SPA deep link, favicon, compiled assets, login, 100 persisted demo events, detections, intelligence, incident list.")
    finally:proc.terminate();proc.wait(timeout=10)
