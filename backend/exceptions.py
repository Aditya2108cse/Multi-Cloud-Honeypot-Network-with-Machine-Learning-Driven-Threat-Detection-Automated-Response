"""Persistent review notes for trusted networks; not a firewall bypass or detection filter."""
import ipaddress
import uuid
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,ConfigDict,Field
from .security import current_user,admin
from .storage import db
from .workspace import mode_header,iso,utcnow,audit

router=APIRouter(prefix="/api")

class Entry(BaseModel):
    model_config=ConfigDict(extra="forbid")
    network:str=Field(min_length=1,max_length=64)
    note:str=Field(min_length=1,max_length=300)

@router.get("/review-exceptions")
def list_entries(mode=Depends(mode_header),user=Depends(current_user)):
    with db() as c:
        return [dict(x) for x in c.execute("SELECT * FROM review_exceptions WHERE mode=? ORDER BY created_at DESC LIMIT 500",(mode,)).fetchall()]

@router.post("/review-exceptions",status_code=201)
def create_entry(body:Entry,mode=Depends(mode_header),user=Depends(admin)):
    try:network=str(ipaddress.ip_network(body.network.strip(),strict=True))
    except ValueError:raise HTTPException(422,"Enter a valid IP or canonical CIDR network")
    note=body.note.strip()
    if not note:raise HTTPException(422,"Reason required")
    iid=uuid.uuid4().hex
    with db() as c:
        result=c.execute("""INSERT INTO review_exceptions(id,mode,network,note,created_by,created_at)
                VALUES(?,?,?,?,?,?) ON CONFLICT(mode,network) DO NOTHING""",(iid,mode,network,note,user["username"],iso(utcnow())))
        if result.rowcount!=1:raise HTTPException(409,"Network already recorded in this workspace")
        audit(c,user["username"],"review_exception_added",mode,iid)
    return {"id":iid,"network":network}

@router.post("/review-exceptions/{iid}/remove")
def remove_entry(iid:str,mode=Depends(mode_header),user=Depends(admin)):
    with db() as c:
        result=c.execute("DELETE FROM review_exceptions WHERE id=? AND mode=?",(iid,mode))
        if result.rowcount!=1:raise HTTPException(404,"Review note not found")
        audit(c,user["username"],"review_exception_removed",mode,iid)
    return {"removed":True}
