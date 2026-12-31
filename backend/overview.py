"""Read-only telemetry summary, bounded report data, and provenance-aware aggregates."""
from collections import Counter
from datetime import timedelta
import json
from fastapi import APIRouter, Depends, Query
from .security import current_user
from .storage import db
from .workspace import mode_header, iso, utcnow
from .detection import analyze

router=APIRouter(prefix="/api")

@router.get("/overview")
def overview(hours:int=Query(24,ge=1,le=168),mode=Depends(mode_header),user=Depends(current_user)):
    now=utcnow()
    start=now-timedelta(hours=hours)
    with db() as c:
        totals=c.execute("""SELECT COUNT(*) AS events,COUNT(DISTINCT source_ip) AS sources
            FROM events WHERE mode=? AND observed_at>=? AND observed_at<=?""",(mode,iso(start),iso(now))).fetchone()
        def grouped(field):
            return [dict(r) for r in c.execute(f"""SELECT {field} AS label,COUNT(*) AS count FROM events
                WHERE mode=? AND observed_at>=? AND observed_at<=? GROUP BY {field} ORDER BY count DESC,label""",
                (mode,iso(start),iso(now))).fetchall()]
        providers=grouped("provider");services=grouped("service");types=grouped("event_type")
        rows=c.execute("""SELECT source_ip,provider,service,event_type,observed_at,sensor_id FROM events
            WHERE mode=? AND observed_at>=? AND observed_at<=? ORDER BY observed_at DESC,id DESC LIMIT 12""",
            (mode,iso(start),iso(now))).fetchall()
        incidents=[dict(r) for r in c.execute("SELECT status,COUNT(*) AS count FROM incidents WHERE mode=? GROUP BY status",(mode,)).fetchall()]
        sensors=c.execute("SELECT COUNT(*) AS count FROM sensors WHERE mode=? AND revoked=0",(mode,)).fetchone()["count"]
        timeline=c.execute("""SELECT SUBSTR(observed_at,1,13) AS bucket,COUNT(*) AS count FROM events
            WHERE mode=? AND observed_at>=? AND observed_at<=? GROUP BY SUBSTR(observed_at,1,13) ORDER BY bucket""",(mode,iso(start),iso(now))).fetchall()
    timeline_counts={x["bucket"]:x["count"] for x in timeline}
    first=start.replace(minute=0,second=0,microsecond=0)
    chart=[{"time":iso(first+timedelta(hours=i)),"events":timeline_counts.get((first+timedelta(hours=i)).strftime("%Y-%m-%dT%H"),0)} for i in range(hours+1)]
    detected=analyze(mode,15,now)
    findings=detected["findings"]
    return {"mode":mode,"as_of":iso(now),"hours":hours,"events":totals["events"],"sources":totals["sources"],
        "providers":providers,"services":services,"event_types":types,"timeline":chart,"recent":[dict(r) for r in rows],
        "findings":len(findings),"severity":dict(Counter(f["severity"] for f in findings)),
        "top_findings":findings[:6],"baseline":detected["baseline"],"analysis_truncated":detected["truncated"],
        "incident_counts":{r["status"]:r["count"] for r in incidents},"registered_sensors":sensors,
        "firewall_verified":None}

@router.get("/report-data")
def report(hours:int=Query(24,ge=1,le=168),mode=Depends(mode_header),user=Depends(current_user)):
    summary=overview(hours,mode,user)
    end=summary["as_of"]
    from datetime import datetime
    start=iso(datetime.fromisoformat(end)-timedelta(hours=hours))
    with db() as c:
        rows=c.execute("""SELECT id,source_ip,provider,event_type,service,observed_at,sensor_id,mode FROM events
            WHERE mode=? AND observed_at>=? AND observed_at<=? ORDER BY observed_at DESC,id DESC LIMIT 1001""",(mode,start,end)).fetchall()
        cases=c.execute("SELECT id,source_ip,severity,status,created_at,updated_at FROM incidents WHERE mode=? ORDER BY created_at DESC LIMIT 200",(mode,)).fetchall()
    return {"summary":summary,"events":[dict(r) for r in rows[:1000]],"events_truncated":len(rows)>1000,
            "recent_incident_records":[dict(r) for r in cases]}
