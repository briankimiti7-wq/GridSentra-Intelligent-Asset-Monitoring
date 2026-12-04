"""Browser-independent read-only collector. JSONL gateway events are durable on disk."""
import json, time, os
from pathlib import Path
from sqlalchemy import select, delete
from .db import *
from .service import seed, demo_tick, evaluate, ingest, log

def jsonl_tick(store):
    path=store.config.data/'inbox'/(store.org.lower()+'.jsonl')
    path.parent.mkdir(parents=True,exist_ok=True)
    with store.tx() as c:
        offset=int(get_state(c,'inbox_offset','0'))
        if path.exists():
            if path.stat().st_size<offset:raise ValueError('Gateway file was truncated. Archive it and reset its cursor explicitly before reuse.')
            with path.open('rb') as f:
                f.seek(offset)
                for _ in range(2000):
                    raw=f.readline()
                    if not raw or not raw.endswith(b'\n'):break
                    try:
                        event=json.loads(raw)
                        ingest(c,event,'gateway')
                    except (ValueError,TypeError,KeyError,json.JSONDecodeError,UnicodeError) as exc:
                        log(c,'collector','Quarantine',store.org,str(exc)[:300])
                        with (path.parent/(store.org.lower()+'.rejected.jsonl')).open('ab') as rejected:rejected.write(raw)
                    offset=f.tell()
            put_state(c,'inbox_offset',offset)
        put_state(c,'collector_heartbeat',time.time());put_state(c,'collector_source','gateway file')
    evaluate(store)

def tick(store):
    if store.config.source=='demo':demo_tick(store)
    else:jsonl_tick(store)
    from .limits import evaluate_limits
    from .escalation import escalation_tick
    evaluate_limits(store);escalation_tick(store)
    # Bound local history. Site retention can be configured explicitly in days.
    days=int(os.getenv('TECM_RETENTION_DAYS','7'))
    if days<1:raise ValueError('Retention must be at least one day')
    with store.tx() as c:
        last=float(get_state(c,'last_retention','0'))
        if time.time()-last>3600:
            c.execute(delete(samples).where(samples.c.observed<time.time()-days*86400));put_state(c,'last_retention',time.time())
