"""Sourced historical cases and a separately labeled public vulnerability feed."""
import json
import os
from pathlib import Path
from datetime import datetime, timezone
import re
from fastapi import APIRouter, Depends
from .security import current_user

router = APIRouter(prefix="/api")
KEV_SOURCE = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
HISTORY = [
    {"id":"wannacry","year":2017,"region":"Europe","victim":"UK NHS (global campaign)","type":"Ransomware","origin":"Exact source unknown; UK NCSC assessed North Korean actors highly likely responsible.","impact":"Disrupted healthcare services and appointments.","prevention":["Patch supported systems","Segment networks","Test offline backups"],"source":"https://www.ncsc.gov.uk/files/ncsc_nca_report.pdf"},
    {"id":"equifax","year":2017,"region":"North America","victim":"Equifax and affected consumers","type":"Data breach","origin":"Physical attack origin not established in this source.","impact":"Personal information of approximately 147 million people exposed.","prevention":["Verify vulnerability remediation","Isolate sensitive databases","Monitor access; enable credit monitoring where appropriate"],"source":"https://www.ftc.gov/enforcement/refunds/equifax-data-breach-settlement"},
    {"id":"pipeline","year":2021,"region":"North America","victim":"US pipeline operator","type":"Ransomware","origin":"DarkSide identified; physical origin not established by advisory.","impact":"Critical infrastructure business disruption.","prevention":["Require MFA for remote access","Separate IT and operational networks","Maintain tested isolated backups"],"source":"https://www.cisa.gov/sites/default/files/publications/AA21-131A_Darkside_Ransomware.pdf"},
]

def normalize(payload):
    if not isinstance(payload,dict) or not isinstance(payload.get("vulnerabilities"),list):
        raise ValueError("Invalid KEV catalog")
    rows=payload["vulnerabilities"]
    if not 0<len(rows)<=20000 or payload.get("count")!=len(rows):
        raise ValueError("Invalid KEV count")
    out=[]
    for row in rows:
        if not isinstance(row,dict) or not re.fullmatch(r"CVE-\d{4}-\d{4,}",str(row.get("cveID",""))):
            raise ValueError("Invalid CVE entry")
        item={k:str(row.get(k,""))[:2000] for k in ("cveID","vendorProject","product","vulnerabilityName","dateAdded","requiredAction","knownRansomwareCampaignUse")}
        datetime.strptime(item["dateAdded"],"%Y-%m-%d")
        out.append(item)
    return sorted(out,key=lambda r:(r["dateAdded"],r["cveID"]),reverse=True)

def cache_path():
    return Path(os.environ.get("SENTINEL_KEV_CACHE",str(Path(__file__).parent/"data"/"kev.json")))

@router.get("/intelligence")
def intelligence(user=Depends(current_user)):
    feed={"status":"unavailable","source":KEV_SOURCE,"entries":[],"count":None,"retrieved_at":None}
    try:
        path=cache_path()
        if path.stat().st_size>32*1024*1024: raise ValueError("Cache too large")
        cache=json.loads(path.read_text())
        entries=normalize(cache["payload"])
        stamp=datetime.fromisoformat(cache["retrieved_at"])
        if stamp.tzinfo is None or stamp>datetime.now(timezone.utc): raise ValueError("Invalid timestamp")
        feed.update(status="stale" if (datetime.now(timezone.utc)-stamp).total_seconds()>86400 else "cached",
                    entries=entries[:100],count=len(entries),retrieved_at=stamp.isoformat())
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return {"historical_cases":HISTORY,"kev":feed}
