"""Approved per-asset limits and dated instrument calibration records."""
import json,math,time
from datetime import date
from sqlalchemy import select
from .db import *
from .service import authorize,log,uid,quality

def propose_limit(store,actor,point_id,direction,warning,critical,recovery,persistence,reason):
    authorize(actor,store.org,('admin','engineer'))
    if direction not in ('High','Low'):raise ValueError('Choose High or Low')
    if not all(math.isfinite(float(x)) for x in (warning,critical,recovery)):raise ValueError('All limits must be finite numbers')
    if not (recovery<warning<=critical if direction=='High' else critical<=warning<recovery):raise ValueError('High: recovery < warning ≤ critical. Low: critical ≤ warning < recovery.')
    if not 15<=int(persistence)<=86400:raise ValueError('Persistence must be 15–86400 seconds')
    if len(reason.strip())<10:raise ValueError('Record the manufacturer or engineering basis (at least 10 characters)')
    with store.tx() as c:
        p=c.execute(select(points).where(points.c.id==point_id)).mappings().first()
        if not p or p['kind']=='S':raise ValueError('Select a numeric point in this organisation')
        versions=list(c.execute(select(asset_limits.c.version).where(asset_limits.c.point==point_id)).scalars())
        identifier=uid();c.execute(asset_limits.insert().values(id=identifier,point=point_id,direction=direction,warning=warning,critical=critical,recovery=recovery,persistence=int(persistence),status='Draft',version=max(versions,default=0)+1,reason=reason.strip(),created_by=actor['name']))
        log(c,actor['name'],'Propose asset limits',identifier,point_id)
    return identifier

def approve_limit(store,actor,identifier):
    authorize(actor,store.org,('admin','engineer'))
    with store.tx() as c:
        row=c.execute(select(asset_limits).where(asset_limits.c.id==identifier)).mappings().first()
        if not row or row['status']!='Draft':raise ValueError('Select a draft limit for approval')
        c.execute(asset_limits.update().where(asset_limits.c.point==row['point'],asset_limits.c.status=='Approved').values(status='Superseded'))
        c.execute(asset_limits.update().where(asset_limits.c.id==identifier).values(status='Approved',approved_by=actor['name'],approved_at=time.time()))
        log(c,actor['name'],'Approve asset limits',identifier,row['reason'])

def calibration_save(store,actor,point_id,due,responsible,last_done='',certificate='',note=''):
    authorize(actor,store.org,('admin','engineer','technician'))
    date.fromisoformat(str(due))
    if last_done:
        if date.fromisoformat(str(last_done))>date.fromisoformat(str(due)):raise ValueError('Next due date must follow the completed calibration')
    if not responsible.strip():raise ValueError('Assign a responsible person')
    with store.tx() as c:
        if not c.execute(select(points.c.id).where(points.c.id==point_id)).first():raise ValueError('Unknown instrument point')
        values=dict(due=str(due),responsible=responsible.strip(),last_done=str(last_done),certificate=certificate,note=note)
        if c.execute(select(calibrations.c.point).where(calibrations.c.point==point_id)).first():c.execute(calibrations.update().where(calibrations.c.point==point_id).values(**values))
        else:c.execute(calibrations.insert().values(point=point_id,**values))
        log(c,actor['name'],'Record calibration',point_id,json.dumps(values))

def calibration_reminders(store,site=None,today=None):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    today=today or datetime.now(ZoneInfo('Africa/Nairobi')).date();rr=[]
    with store.engine.connect() as c:
        q=select(calibrations,points.c.name.label('instrument'),assets.c.name.label('equipment'),assets.c.site).join(points,calibrations.c.point==points.c.id).join(assets,points.c.asset==assets.c.id)
        if site:q=q.where(assets.c.site==site)
        for r in c.execute(q).mappings():
            days=(date.fromisoformat(r['due'])-today).days
            rr.append({**dict(r),'days_remaining':days,'reminder':'Overdue' if days<0 else 'Due soon' if days<=30 else 'Scheduled'})
    return rr

def limit_recovered(snapshot,value):
    return value<snapshot['recovery'] if snapshot['direction']=='High' else value>snapshot['recovery']

def evaluate_limits(store,now=None):
    now=now or time.time()
    with store.tx() as c:
        previous=float(get_state(c,'approved_limits_heartbeat',str(now)))
        if now-previous>store.config.stale_seconds:
            for key in list(c.execute(select(state.c.key).where(state.c.key.like('persist:%'))).scalars()):put_state(c,key,'')
            c.execute(alerts.update().where(alerts.c.rule.like('limit:%'),alerts.c.status!='Resolved').values(recovery_since=None))
        put_state(c,'approved_limits_heartbeat',now)
        for rule in c.execute(select(asset_limits).where(asset_limits.c.status=='Approved')).mappings():
            p=c.execute(select(points).where(points.c.id==rule['point'])).mappings().first()
            key='limit:'+rule['id'];timer='persist:'+rule['id']
            active=c.execute(select(alerts).where(alerts.c.asset==p['asset'],alerts.c.rule==key,alerts.c.status!='Resolved')).mappings().first()
            fresh=p['observed'] is not None and p['quality']=='Good' and now-p['observed']<=store.config.stale_seconds
            if not fresh:
                put_state(c,timer,'')
                if active:c.execute(alerts.update().where(alerts.c.id==active['id']).values(recovery_since=None))
                continue
            value=float(p['value']);bad=value>=rule['warning'] if rule['direction']=='High' else value<=rule['warning'];severe=value>=rule['critical'] if rule['direction']=='High' else value<=rule['critical']
            since=get_state(c,timer,'')
            if bad:
                if not since:put_state(c,timer,now)
                if not active and since and now-float(since)>=rule['persistence'] and p['observed']>=float(since)+rule['persistence']:
                    snap={**dict(rule),'code':p['code'],'unit':p['unit'],'observed':p['observed'],'value':value,'source':p['source'],'rule_type':'approved_asset_limit'}
                    c.execute(alerts.insert().values(id=uid(),asset=p['asset'],rule=key,severity='Critical' if severe else 'Warning',title=(p['name']+' '+rule['direction'].lower()+' limit')[:160],status='Open',owner='',opened=now,finding='',snapshot=json.dumps(snap)))
                    log(c,'evaluator','Detect approved limit',p['asset'],rule['id'])
                elif active:c.execute(alerts.update().where(alerts.c.id==active['id']).values(recovery_since=None,severity='Critical' if severe else active['severity']))
            else:
                put_state(c,timer,'')
                if active:c.execute(alerts.update().where(alerts.c.id==active['id']).values(recovery_since=(active['recovery_since'] or now) if limit_recovered(rule,value) else None))
        # Open alerts retain their approved rule snapshot after a newer limit is approved.
        for al in c.execute(select(alerts).where(alerts.c.rule.like('limit:%'),alerts.c.status!='Resolved')).mappings():
            snap=json.loads(al['snapshot']);p=c.execute(select(points).where(points.c.asset==al['asset'],points.c.code==snap['code'])).mappings().first()
            fresh=p and p['observed'] is not None and p['quality']=='Good' and now-p['observed']<=store.config.stale_seconds
            recovery=(al['recovery_since'] or now) if fresh and limit_recovered(snap,float(p['value'])) else None
            c.execute(alerts.update().where(alerts.c.id==al['id']).values(recovery_since=recovery))
