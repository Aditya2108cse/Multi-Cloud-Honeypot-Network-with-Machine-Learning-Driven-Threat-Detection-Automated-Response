"""Temporary SQLite benchmark; writes synthetic data only."""
import os
import tempfile
from pathlib import Path
from time import perf_counter
from backend.storage import db
from backend.workspace import insert_event,iso,utcnow
from backend.detection import analyze

def main():
    with tempfile.TemporaryDirectory() as d:
        os.environ["SENTINEL_DB_PATH"]=str(Path(d)/"benchmark.db")
        os.environ.pop("SENTINEL_DATABASE_URL",None)
        now=utcnow()
        start=perf_counter()
        with db() as c:
            for i in range(10000):
                insert_event(c,"simulation","benchmark",str(i),"AWS",f"192.0.2.{i%250+1}","login_attempt","ssh",iso(now))
        inserted=perf_counter()-start
        start=perf_counter()
        result=analyze("simulation",now=now)
        elapsed=perf_counter()-start
        print(f"10,000 synthetic events: insert {inserted:.3f}s, analysis {elapsed:.3f}s, findings {len(result['findings'])}")
if __name__=="__main__":main()
