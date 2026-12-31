"""Send an authorized OpenCanary log snapshot to SafeNet Sentinel.

Only normalized observations are transmitted; no raw log messages/credentials.
Supply a registered sensor token through SENTINEL_SENSOR_TOKEN (not arguments).
"""
import argparse
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import URLError, HTTPError

# Common OpenCanary service ports; unmatched services remain 'other'.
PORTS = {21:"ftp",22:"ssh",23:"telnet",80:"http",443:"https",445:"smb",3306:"mysql",6379:"redis"}


def normalize(raw, source_id):
    try:
        row=json.loads(raw)
        if not isinstance(row,dict):
            return None
        data=row.get("logdata")
        data=data if isinstance(data,dict) else {}
        src=data.get("SRC_IP") or row.get("src_ip") or row.get("src_host") or row.get("src")
        if not isinstance(src,str):
            return None
        ip=str(ipaddress.ip_address(src))
        timestamp=row.get("utc_time")
        if not isinstance(timestamp,str):
            return None
        dt=datetime.fromisoformat(timestamp.replace("Z","+00:00"))
        if dt.tzinfo is None:
            dt=dt.replace(tzinfo=timezone.utc)
        try:
            service=PORTS.get(int(row.get("dst_port",data.get("DST_PORT",0))),"other")
        except (TypeError,ValueError):
            service="other"
        return {"source_event_id":source_id,"source_ip":ip,
                "timestamp":dt.astimezone(timezone.utc).isoformat(),
                "event_type":"service_interaction","service":service}
    except (ValueError,TypeError,OverflowError):
        return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the sensor credential to a redirected destination.
        return None


def send(url,token,batch):
    req=Request(url,data=json.dumps({"events":batch}).encode(),
                headers={"Content-Type":"application/json","Authorization":"Bearer "+token},method="POST")
    with build_opener(NoRedirect()).open(req,timeout=15) as response:
        result=json.load(response)
    return result["inserted"],result["duplicates"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    parser.add_argument("--api",default="http://127.0.0.1:8000/api")
    args=parser.parse_args()
    token=os.environ.get("SENTINEL_SENSOR_TOKEN")
    if not token:
        parser.error("SENTINEL_SENSOR_TOKEN is required")
    parts=urlsplit(args.api)
    if parts.scheme!="https" and not (parts.scheme=="http" and parts.hostname in ("localhost","127.0.0.1","::1")):
        parser.error("Use HTTPS for remote ingestion; HTTP is allowed only on loopback")
    if parts.username or parts.password or parts.query or parts.fragment:
        parser.error("Invalid API URL")
    endpoint=args.api.rstrip("/")+"/events/ingest"
    inserted=duplicates=skipped=0
    batch=[]
    try:
        with args.log.open("rb") as source:
            stat=os.fstat(source.fileno())
            while True:
                offset=source.tell()
                line=source.readline()
                if not line:
                    break
                # Stable for repeated reads of the same file/inode; avoids sending raw data.
                event_id=hashlib.sha256(f"{stat.st_dev}:{stat.st_ino}:{offset}:".encode()+line).hexdigest()
                event=normalize(line,event_id)
                if event is None:
                    skipped+=1
                    continue
                batch.append(event)
                if len(batch)==100:
                    a,b=send(endpoint,token,batch);inserted+=a;duplicates+=b;batch=[]
            if batch:
                a,b=send(endpoint,token,batch);inserted+=a;duplicates+=b
    except (OSError,URLError,HTTPError,ValueError,KeyError):
        print("Import interrupted; accepted batches are retained. Retry with the same file to deduplicate.",file=sys.stderr)
        return 1
    print(f"Accepted: {inserted}; duplicate: {duplicates}; skipped: {skipped}")
    return 0


if __name__=="__main__":
    sys.exit(main())
