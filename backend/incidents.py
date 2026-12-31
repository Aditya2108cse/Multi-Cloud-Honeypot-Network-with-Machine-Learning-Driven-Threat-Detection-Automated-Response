"""Human-reviewed defensive incident plans; never modifies a real firewall."""
import ipaddress
import json
import uuid
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .security import current_user, operator, admin
from .storage import db
from .workspace import mode_header, audit, iso, utcnow
from .detection import analyze

router=APIRouter(prefix="/api")

class Proposal(BaseModel):
    model_config=ConfigDict(extra="forbid")
    source_ip:str=Field(max_length=64)
    minutes:int=Field(default=15,ge=5,le=60)

class Transition(BaseModel):
    model_config=ConfigDict(extra="forbid")
    action:Literal["approve","reject","simulate","rollback"]

@router.get("/incidents")
def list_incidents(mode=Depends(mode_header), user=Depends(current_user)):
    with db() as c:
        rows=c.execute("SELECT * FROM incidents WHERE mode=? ORDER BY created_at DESC LIMIT 200",(mode,)).fetchall()
    return [{**dict(row),"evidence":json.loads(row["evidence"])} for row in rows]

@router.post("/incidents",status_code=201)
def propose(payload:Proposal,mode=Depends(mode_header),user=Depends(operator)):
    try: ip=str(ipaddress.ip_address(payload.source_ip))
    except ValueError: raise HTTPException(422,"Invalid IP")
    finding=next((x for x in analyze(mode,payload.minutes)["findings"] if x["ip"]==ip),None)
    if not finding: raise HTTPException(409,"No matching current detection")
    iid=uuid.uuid4().hex
    now=iso(utcnow())
    with db() as c:
        c.execute("""INSERT INTO incidents(id,mode,source_ip,severity,evidence,status,created_by,created_at,updated_at)
            VALUES(?,?,?,?,?,'pending',?,?,?)""",(iid,mode,ip,finding["severity"],json.dumps(finding),user["username"],now,now))
        audit(c,user["username"],"incident_proposed",mode,iid)
    return {"id":iid,"status":"pending","mode":mode}

@router.post("/incidents/{iid}/transition")
def transition(iid:str,payload:Transition,mode=Depends(mode_header),user=Depends(admin)):
    transitions={"approve":("pending","approved"),"reject":("pending","rejected"),
                 "simulate":("approved","simulated"),"rollback":("simulated","rolled_back")}
    old,new=transitions[payload.action]
    with db() as c:
        row=c.execute("SELECT * FROM incidents WHERE id=? AND mode=?",(iid,mode)).fetchone()
        if not row: raise HTTPException(404,"Incident not found")
        if payload.action in ("simulate","rollback") and mode!="simulation":
            raise HTTPException(409,"Execution disabled for real workspaces; approval records review only")
        if row["status"]!=old: raise HTTPException(409,"Invalid incident state")
        if payload.action=="approve" and row["created_by"]==user["username"] and mode!="simulation":
            raise HTTPException(409,"Real workspace plans require an independent administrator")
        result=c.execute("UPDATE incidents SET status=?,updated_at=?,reviewed_by=? WHERE id=? AND mode=? AND status=?",
                         (new,iso(utcnow()),user["username"],iid,mode,old))
        if result.rowcount!=1: raise HTTPException(409,"Incident changed; reload")
        audit(c,user["username"],"incident_"+payload.action,mode,iid)
    return {"id":iid,"status":new,"mode":mode,"firewall_changed":False}
