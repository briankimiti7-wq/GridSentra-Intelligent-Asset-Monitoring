"""Persistent in-app escalation; never sends external messages automatically."""
import json,time
from sqlalchemy import select
from .db import *
from .service import authorize,log,uid
DEFAULT_POLICY={'Critical':{'ack_minutes':5,'response_minutes':15,'responsible':'Site Engineer','escalate_to':'Duty Manager'},'Warning':{'ack_minutes':30,'response_minutes':60,'responsible':'Maintenance Engineer','escalate_to':'Duty Supervisor'}}
def get_policy(store,site):
    rows=store.rows(escalation_policies,escalation_policies.c.site==site)
    return json.loads(rows[0]['body']) if rows else json.loads(json.dumps(DEFAULT_POLICY))
def save_policy(store,actor,site,body):
    authorize(actor,store.org,('admin','engineer'))
    if not store.rows(sites,sites.c.id==site):raise ValueError('Unknown substation')
    for sev in ('Critical','Warning'):
        r=body.get(sev,{})
        if not 1<=int(r.get('ack_minutes',0))<=int(r.get('response_minutes',0))<=10080:raise ValueError('Use 1–10080 minutes, with response deadline at or after acknowledgement')
        if not r.get('responsible','').strip() or not r.get('escalate_to','').strip():raise ValueError('Assign responsible and escalation recipients')
        if any(len(r[k])>100 for k in ('responsible','escalate_to')):raise ValueError('Recipient names must be up to 100 characters')
    with store.tx() as c:
        if c.execute(select(escalation_policies.c.site).where(escalation_policies.c.site==site)).first():c.execute(escalation_policies.update().where(escalation_policies.c.site==site).values(body=json.dumps(body)))
        else:c.execute(escalation_policies.insert().values(site=site,body=json.dumps(body)))
        log(c,actor['name'],'Update escalation policy',site,json.dumps(body))
def escalation_tick(store,now=None):
    now=now or time.time()
    for site in store.rows(sites):
        policy=get_policy(store,site['id']);ids={a['id'] for a in store.rows(assets,assets.c.site==site['id'])}
        with store.tx() as c:
            for a in c.execute(select(alerts).where(alerts.c.asset.in_(ids))).mappings():
                if a['status']=='Resolved':
                    c.execute(escalations.update().where(escalations.c.alert==a['id']).values(state='Closed'));continue
                rule=policy.get(a['severity'],policy['Warning']);ack=a['opened']+rule['ack_minutes']*60;response=a['opened']+rule['response_minutes']*60
                if not a['owner']:c.execute(alerts.update().where(alerts.c.id==a['id']).values(owner=rule['responsible']))
                conditions=[(1,ack,not a['acknowledged'],a['owner'] or rule['responsible']),(2,response,not a['finding'],rule['escalate_to'])]
                for level,deadline,pending,recipient in conditions:
                    event=c.execute(select(escalations).where(escalations.c.alert==a['id'],escalations.c.level==level)).mappings().first()
                    if event and not pending:c.execute(escalations.update().where(escalations.c.id==event['id']).values(state='Satisfied'))
                    elif now>=deadline and pending and not event:
                        c.execute(escalations.insert().values(id=uid(),alert=a['id'],level=level,recipient=recipient,deadline=deadline,created=now,state='Open'))
                        log(c,'escalation','Overdue acknowledgement' if level==1 else 'Overdue inspection',a['id'],recipient)
            put_state(c,'escalation_heartbeat',now)
def deadline_rows(store,site,now=None):
    now=now or time.time();p=get_policy(store,site);ids={a['id'] for a in store.rows(assets,assets.c.site==site)};out=[]
    for a in store.rows(alerts):
        if a['asset'] not in ids or a['status']=='Resolved':continue
        r=p.get(a['severity'],p['Warning']);ack=a['opened']+r['ack_minutes']*60;response=a['opened']+r['response_minutes']*60
        out.append({'alert':a['id'],'asset':a['asset'],'condition':a['title'],'responsible':a['owner'] or r['responsible'],'ack_due':ack,'inspection_due':response,'ack_status':'Acknowledged' if a['acknowledged'] else 'Overdue' if now>ack else 'Pending','response_status':'Inspection recorded' if a['finding'] else 'Overdue' if now>response else 'Pending','escalate_to':r['escalate_to']})
    return out
