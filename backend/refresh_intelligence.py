"""Explicit offline-cache refresh of the fixed public CISA feed. Never sends sensor data."""
import json
import os
import tempfile
from datetime import datetime, timezone
from urllib.request import build_opener, HTTPRedirectHandler, Request
from .intelligence import KEV_SOURCE, normalize, cache_path

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def refresh():
    with build_opener(NoRedirect()).open(Request(KEV_SOURCE,headers={"User-Agent":"SafeNet-Sentinel/1.4"}),timeout=20) as response:
        raw=response.read(32*1024*1024+1)
    if len(raw)>32*1024*1024: raise ValueError("Feed too large")
    payload=json.loads(raw)
    normalize(payload)
    dest=cache_path()
    dest.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=dest.parent)
    try:
        with os.fdopen(fd,"w") as f:
            json.dump({"retrieved_at":datetime.now(timezone.utc).isoformat(),"payload":payload},f)
        os.replace(tmp,dest)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    print("Validated KEV cache refreshed.")

if __name__=="__main__": refresh()
