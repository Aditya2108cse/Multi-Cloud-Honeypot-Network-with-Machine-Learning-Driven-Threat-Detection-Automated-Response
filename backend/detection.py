"""Bounded, explainable behavioral detection; no network or response actions."""
from collections import defaultdict
from datetime import timedelta
from statistics import median
from fastapi import APIRouter, Depends, Query
from .security import current_user
from .storage import db
from .workspace import mode_header, iso, utcnow

router = APIRouter(prefix="/api")
VERSION = "robust-baseline-v1"

def analyze(mode, minutes=15, now=None):
    now = now or utcnow()
    start = now - timedelta(minutes=minutes)
    history = start - timedelta(minutes=minutes * 24)
    with db() as c:
        rows = c.execute("""SELECT source_ip,provider,event_type,service,observed_at
            FROM events WHERE mode=? AND observed_at>=? AND observed_at<=?
            AND source_ip<>'unknown' ORDER BY observed_at DESC LIMIT 50001""",
            (mode, iso(history), iso(now))).fetchall()
    truncated = len(rows) > 50000
    current, past = defaultdict(list), defaultdict(int)
    from datetime import datetime
    for row in rows[:50000]:
        t = datetime.fromisoformat(row["observed_at"])
        if t >= start:
            current[row["source_ip"]].append(row)
        else:
            past[(row["source_ip"], int((start-t).total_seconds()//(minutes*60)))]+=1
    baseline = list(past.values())
    learned = len(baseline) >= 20 and not truncated
    center = median(baseline) if learned else None
    mad = median(abs(x-center) for x in baseline) if learned else None
    threshold = max(8, center + 6 * max(1, mad)) if learned else None
    findings = []
    for ip, events in current.items():
        count = len(events)
        services = sorted({e["service"] for e in events if e["service"]!="other"})
        providers = sorted({e["provider"] for e in events})
        logins = sum(e["event_type"]=="login_attempt" for e in events)
        reasons, score = [], 0
        if logins >= 5:
            reasons.append("Repeated login attempts"); score += 45
        if len(services) >= 3:
            reasons.append("Multiple distinct services"); score += 30
        if len(providers) >= 2:
            reasons.append("Observed across providers"); score += 25
        if count >= 10:
            reasons.append("High interaction volume"); score += 25
        if learned and count >= threshold:
            reasons.append("Above learned historical activity baseline"); score += 25
        if reasons:
            score = min(100, score)
            findings.append({"ip":ip,"events":count,"providers":providers,"services":services,
                "last_seen":max(e["observed_at"] for e in events),"score":score,
                "severity":"high" if score>=70 else "medium" if score>=40 else "low",
                "reasons":reasons})
    findings.sort(key=lambda f:(-f["score"],-f["events"],f["ip"]))
    return {"mode":mode,"version":VERSION,"window_minutes":minutes,"as_of":iso(now),
            "truncated":truncated,"baseline":{"status":"learned" if learned else "insufficient",
            "sample_count":len(baseline),"median":center,"threshold":threshold},"findings":findings}

@router.get("/detections")
def detections(minutes:int=Query(15,ge=5,le=60), mode=Depends(mode_header), user=Depends(current_user)):
    result = analyze(mode, minutes)
    result["total_findings"] = len(result["findings"])
    result["findings"] = result["findings"][:500]
    return result
