import json, math, time, uuid, csv, io
from datetime import datetime, timezone
from sqlalchemy import select, and_, delete
from .db import *
from .catalogue import PARAMETERS, KINDS
from .templates import TEMPLATES
CATEGORIES={'transformer':('TX',4),'bushings':('Bushing',10),'oltc':('OLTC',10),'breakers':('Circuit Breaker',10),'ctvt':('CT / VT',10),'arresters':('Surge Arrester',10),'relays':('IED',10),'dc':('DC System',10)}
ORG_NAMES={'KENGEN':'KenGen','KETRACO':'KETRACO','KPLC':'KPLC'}
def uid():return uuid.uuid4().hex
def log(c,actor,action,target,detail=''):
    c.execute(audit.insert().values(id=uid(),at=time.time(),actor=actor,action=action,target=target,detail=detail))
def authorize(actor,org,roles=('admin','engineer','technician')):
    if not actor or org not in actor.get('organisations',[]) or actor.get('role') not in roles:raise PermissionError('Your role or organisation scope does not permit this action.')
def seed(store):
    """Idempotent reference inventory; site source seeds no measurements or alerts."""
    now=time.time()
    with store.tx() as c:
        if get_state(c,'seeded'):return
        for name,site,*_ in TEMPLATES[store.org]:
            c.execute(sites.insert().values(id=site,name=name))
            for group,(label,count) in CATEGORIES.items():
                for number in range(1,count+1):
                    aid=f'{store.org}-{site}-{group.upper()}-{number:03}'
                    aname=f'{name} TX{number}' if group=='transformer' else f'{label} {number}'
                    c.execute(assets.insert().values(id=aid,site=site,name=aname,category=group,passport=json.dumps({'verification':'Reference inventory — confirm installed equipment','manufacturer':'','serial_number':'','rating':'','commissioned':''})))
                    catalogue=list(PARAMETERS)
                    if group=='transformer':catalogue.append(dict(code='fan_command',group='transformer',name='Cooling-fan command',kind='S',unit='',value='ON',note='Command state from cooling controller; not counted as a measured quantity.'))
                    if group=='relays':
                        catalogue.extend([dict(code='cabinet_temperature',group='relays',name='Cabinet air temperature RTD',kind='M',unit='°C',value=28.5,note='Cabinet-mounted RTD through transmitter to RTU analogue input.'),dict(code='cabinet_humidity',group='relays',name='Cabinet relative humidity',kind='M',unit='%RH',value=48.0,note='Cabinet humidity sensor through transmitter to RTU analogue input.')])
                    for p in catalogue:
                        if p['group']!=group:continue
                        value=str(p['value']); pid=aid+'.'+p['code']
                        if group=='transformer' and number==2:
                            value=str({'top_oil':94.2,'winding':111.0,'fan_rpm':0}.get(p['code'],p['value']))
                        if group=='transformer' and number==3 and p['code']=='top_oil':value='91.0'
                        if group=='bushings' and number==2 and p['code']=='bushing_leak':value='16.0'
                        if group=='oltc' and number==4 and p['code']=='oltc_temp':value='70.0'
                        if group=='arresters' and number==1 and p['code']=='resistive_leak':value='125.0'
                        if group=='dc' and number==2 and p['code']=='string_v':value='104.0'
                        if group=='breakers' and number==3 and p['code']=='sf6_density':value='29.0'
                        c.execute(points.insert().values(id=pid,asset=aid,code=p['code'],name=p['name'],kind=p['kind'],unit=p['unit'],baseline=value,value=None,observed=None,quality='Missing',source=store.config.source,note=p['note']))
            if store.config.source=='demo':
                entries=[('transformer',2,'cooling','Critical','Cooling feedback lost'),('dc',2,'dc-low','Critical','Low DC bus voltage'),('breakers',3,'sf6','Warning','Gas density review'),('transformer',3,'thermal','Warning','Temperature above review level'),('bushings',2,'bushing-review','Warning','Bushing leakage review'),('oltc',4,'oltc-review','Warning','OLTC inspection required'),('arresters',1,'arrester-review','Warning','Leakage trend review')]
                for idx,(g,n,r,sev,title) in enumerate(entries):
                    aid=f'{store.org}-{site}-{g.upper()}-{n:03}'
                    c.execute(alerts.insert().values(id=uid(),asset=aid,rule=r,severity=sev,title=title,status='Open',owner='Engineer' if idx<3 else '',opened=now-(8+idx*2)*60,finding='',snapshot=json.dumps({'version':1,'source':'demo','review':'Illustrative rule; site engineer must approve thresholds'})))
                for n,(g,i,title,due) in enumerate([('transformer',2,'Inspect TX2 cooling','Today'),('dc',2,'Verify DC2 charger','Today'),('breakers',3,'Review CB3 gas density','Planned'),('transformer',3,'Check TX3 temperature','Tomorrow')]):
                    c.execute(workorders.insert().values(id=uid(),asset=f'{store.org}-{site}-{g.upper()}-{i:03}',title=title,owner='Engineer',due=due,status='Open',finding=''))
        put_state(c,'seeded','1')
        log(c,'system','Initialise',store.org,store.config.source)
    if store.config.source=='demo':demo_tick(store,now,history=True)

def ingest(c,event,expected_source):
    if not isinstance(event,dict):raise ValueError('Sample must be a JSON object')
    required=('event_id','point','observed','value','quality')
    if any(k not in event for k in required):raise ValueError('Sample requires event_id, point, observed, value and quality')
    if not isinstance(event['event_id'],str) or not event['event_id'].strip() or not isinstance(event['point'],str):raise ValueError('Event ID and point must be non-empty text')
    if event['quality'] not in ('Good','Bad','Uncertain'):raise ValueError('Quality must be Good, Bad or Uncertain')
    observed=float(event['observed'])
    if not math.isfinite(observed) or observed>time.time()+60 or observed<0:raise ValueError('Invalid UTC epoch timestamp')
    p=c.execute(select(points).where(points.c.id==event['point'])).mappings().first()
    if not p:raise ValueError('Point is not mapped to this organisation')
    value=str(event['value'])
    if len(value)>100 or len(str(event['event_id']))>180:raise ValueError('Sample value or event ID is too long')
    if p['kind']!='S' and not math.isfinite(float(value)):raise ValueError('Numeric point requires a finite number')
    if c.execute(select(samples.c.id).where(samples.c.id==str(event['event_id']))).first():return False
    c.execute(samples.insert().values(id=str(event['event_id']),point=p['id'],observed=observed,value=value,quality=event['quality'],source=expected_source))
    if p['observed'] is None or observed>p['observed']:
        c.execute(points.update().where(points.c.id==p['id']).values(observed=observed,value=value,quality=event['quality'],source=expected_source))
    return True

def demo_tick(store,now=None,history=False):
    now=now or time.time()
    with store.tx() as c:
        for p in c.execute(select(points)).mappings():
            aid=p['asset']; stale=aid.endswith(('TRANSFORMER-004','RELAYS-005','CTVT-010'))
            if stale and p['observed'] is not None:continue
            offset=360 if stale else 0
            if history and p['code'] in ('top_oil','winding'):
                for i in range(60):
                    val= float(p['baseline'])-(60-i)*(.48 if p['code']=='top_oil' else .5)
                    ingest(c,dict(event_id=uid(),point=p['id'],observed=now-(60-i)*60-offset,value=round(val,1),quality='Good'),'demo')
            val=p['baseline']
            if p['kind']=='M' and p['code'] not in ('fan_rpm','string_v','sf6_density'):
                val=round(float(val)+math.sin(now/90)*.08,2)
            ingest(c,dict(event_id=f"demo-{p['id']}-{int(now)}",point=p['id'],observed=now-offset,value=val,quality='Good'),'demo')
        put_state(c,'collector_heartbeat',now)
        put_state(c,'collector_source','demo')
    evaluate(store,now)

def quality(ps,now,stale_seconds):
    if not ps or any(p['observed'] is None for p in ps):return 'Missing'
    if any(p['quality']!='Good' for p in ps):return 'Invalid'
    if any(now-p['observed']>stale_seconds for p in ps):return 'Stale'
    return 'Fresh'

def snapshot(store,site):
    now=time.time(); aa=store.rows(assets,assets.c.site==site); ids={a['id'] for a in aa}
    pp=[p for p in store.rows(points) if p['asset'] in ids]
    al=[a for a in store.rows(alerts) if a['asset'] in ids and a['status']!='Resolved']
    ww=[w for w in store.rows(workorders) if w['asset'] in ids and w['status']!='Complete']
    for a in aa:
        ps=[p for p in pp if p['asset']==a['id']]; q=quality(ps,now,store.config.stale_seconds)
        conditions=[x['severity'] for x in al if x['asset']==a['id']]
        a.update(quality=q,condition='Critical' if 'Critical' in conditions else 'Warning' if 'Warning' in conditions else 'Normal' if q=='Fresh' else 'Unknown',age=None if not ps or any(p['observed'] is None for p in ps) else round(max(now-p['observed'] for p in ps)),points=ps)
    if store.config.source!='demo':
        approved={r['point'] for r in store.rows(asset_limits,asset_limits.c.status=='Approved')}
        for a in aa:
            if a['condition']=='Normal' and not any(p['id'] in approved for p in a['points']):a['condition']='Unknown';a['assessment']='No approved asset limits'
    byid={a['id']:a for a in aa}
    for x in al:x['equipment']=byid[x['asset']]['name'];x['age']=round((now-x['opened'])/60)
    al.sort(key=lambda x:(0 if x['severity']=='Critical' else 1,x['opened']))
    with store.tx() as c:heartbeat=float(get_state(c,'collector_heartbeat','0'))
    return dict(assets=aa,points=pp,alerts=al,workorders=ww,kpis=[len(aa),sum(a['severity']=='Critical' for a in al),sum(a['severity']=='Warning' for a in al),sum(a['quality']!='Fresh' for a in aa),len(ww)],heartbeat=heartbeat,now=now)

# Configured review thresholds, versioned in each alert. These are defaults requiring site approval.
RULES={'cooling':('Cooling feedback lost','Critical','fan_rpm',lambda v:v<100,lambda v:v>500),'dc-low':('Low DC bus voltage','Critical','string_v',lambda v:v<110,lambda v:v>115),'sf6':('Gas density review','Warning','sf6_density',lambda v:v<30,lambda v:v>32),'thermal':('Temperature above review level','Warning','top_oil',lambda v:v>90,lambda v:v<85),'bushing-review':('Bushing leakage review','Warning','bushing_leak',lambda v:v>14,lambda v:v<13),'oltc-review':('OLTC inspection required','Warning','oltc_temp',lambda v:v>65,lambda v:v<60),'arrester-review':('Leakage trend review','Warning','resistive_leak',lambda v:v>110,lambda v:v<100)}
def evaluate(store,now=None):
    if store.config.source!='demo':return
    now=now or time.time()
    with store.tx() as c:
        previous=float(get_state(c,'evaluator_heartbeat',str(now)))
        if now-previous>store.config.stale_seconds:
            for key in c.execute(select(state.c.key).where(state.c.key.like('fault:%'))).scalars():put_state(c,key,'')
            c.execute(alerts.update().where(alerts.c.status!='Resolved').values(recovery_since=None))
        for a in c.execute(select(assets)).mappings():
            ps={p['code']:p for p in c.execute(select(points).where(points.c.asset==a['id'])).mappings()}
            for rule,(title,sev,code,fault,recover) in RULES.items():
                p=ps.get(code)
                if not p:continue
                fresh=p['observed'] is not None and p['quality']=='Good' and now-p['observed']<=store.config.stale_seconds
                current=c.execute(select(alerts).where(alerts.c.asset==a['id'],alerts.c.rule==rule,alerts.c.status!='Resolved')).mappings().first()
                key=f'fault:{a["id"]}:{rule}'; since=get_state(c,key)
                if rule=='thermal' and not current and c.execute(select(alerts.c.id).where(alerts.c.asset==a['id'],alerts.c.rule=='cooling',alerts.c.status!='Resolved')).first():continue
                if not fresh:
                    put_state(c,key,'')
                    if current:c.execute(alerts.update().where(alerts.c.id==current['id']).values(recovery_since=None))
                    continue
                val=float(p['value'])
                # Cooling evidence requires commanded-on state and a rising temperature trend.
                bad=fault(val)
                if rule=='cooling':
                    temp=ps.get('top_oil'); command=ps.get('fan_command')
                    hist=c.execute(select(samples.c.value).where(samples.c.point==a['id']+'.top_oil',samples.c.observed<=now-60,samples.c.observed>=now-180,samples.c.quality=='Good').order_by(samples.c.observed.desc()).limit(1)).scalar()
                    bad=bad and bool(command and command['value']=='ON' and command['quality']=='Good' and now-(command['observed'] or 0)<=store.config.stale_seconds and temp and hist is not None and temp['quality']=='Good' and now-(temp['observed'] or 0)<=store.config.stale_seconds and float(temp['value'])>float(hist)+.2)
                if bad:
                    if not since:put_state(c,key,now)
                    if not current and since and now-float(since)>=30 and p['observed']>=float(since)+30:
                        c.execute(alerts.insert().values(id=uid(),asset=a['id'],rule=rule,severity=sev,title=title,status='Open',owner='',opened=now,finding='',snapshot=json.dumps({'version':1,'code':code,'value':val,'persistence_seconds':30,'recovery_seconds':60,'source':store.config.source})))
                        log(c,'evaluator','Detect',a['id'],rule)
                    if current:c.execute(alerts.update().where(alerts.c.id==current['id']).values(recovery_since=None))
                else:
                    put_state(c,key,'')
                    if current:
                        recovery=current['recovery_since'] or now if recover(val) else None
                        c.execute(alerts.update().where(alerts.c.id==current['id']).values(recovery_since=recovery))
        put_state(c,'evaluator_heartbeat',now)

def alert_action(store,actor,aid,action,text=''):
    authorize(actor,store.org)
    with store.tx() as c:
        a=c.execute(select(alerts).where(alerts.c.id==aid)).mappings().first()
        if not a or a['status']=='Resolved':raise ValueError('Select an active alert')
        values={}
        if action=='Assign':
            if not text.strip():raise ValueError('Enter an assignee')
            values={'owner':text.strip()}
        elif action=='Acknowledge':values={'acknowledged':time.time(),'status':'Acknowledged'}
        elif action=='Inspect':
            if not a['acknowledged']:raise ValueError('Acknowledge the alert first')
            if len(text.strip())<10:raise ValueError('Record a meaningful inspection finding (at least 10 characters)')
            values={'finding':text.strip(),'status':'Inspected'}
        elif action=='Resolve':
            ps=[dict(p) for p in c.execute(select(points).where(points.c.asset==a['asset'])).mappings()]
            if not a['acknowledged'] or not a['finding'] or not a['recovery_since'] or time.time()-a['recovery_since']<60 or quality(ps,time.time(),store.config.stale_seconds)!='Fresh':raise ValueError('Resolution requires acknowledgement, an inspection finding and at least 60 seconds of fresh, sustained recovery.')
            if a['rule'].startswith('limit:'):
                from .limits import limit_recovered
                snap=json.loads(a['snapshot']);code=snap['code'];recover=lambda value:limit_recovered(snap,value)
            elif a['rule'] in RULES:_,_,code,_,recover=RULES[a['rule']]
            else:raise ValueError('This alert requires an approved recovery rule.')
            p=next((p for p in ps if p['code']==code),None)
            if not p or not recover(float(p['value'])) or p['observed']<a['recovery_since']+60:raise ValueError('Recovery requires successive samples spanning at least 60 seconds')
            values={'status':'Resolved','resolved':time.time()}
        else:raise ValueError('Unsupported action')
        c.execute(alerts.update().where(alerts.c.id==aid).values(**values));log(c,actor['name'],action,aid,text)

def work_action(store,actor,wid,status,finding):
    authorize(actor,store.org)
    if status not in ('Open','In progress','Complete'):raise ValueError('Invalid work-order state')
    if status=='Complete' and len(finding.strip())<10:raise ValueError('Record the work performed before completing it')
    with store.tx() as c:
        if not c.execute(select(workorders.c.id).where(workorders.c.id==wid)).first():raise ValueError('Unknown work order')
        c.execute(workorders.update().where(workorders.c.id==wid).values(status=status,finding=finding));log(c,actor['name'],'Work order '+status,wid,finding)

def export_csv(rows):
    out=io.StringIO(); fields=list(rows[0]) if rows else ['No records'];w=csv.DictWriter(out,fieldnames=fields);w.writeheader()
    for row in rows:
        # Avoid spreadsheet formula execution from user-entered fields.
        w.writerow({k:("'"+str(v) if isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for k,v in row.items()})
    return out.getvalue().encode('utf-8-sig')

def demo_recovery(store,actor,asset_id):
    authorize(actor,store.org,('admin','engineer'))
    if store.config.mode!='laptop' or store.config.source!='demo':raise PermissionError('Fixture recovery is only available for laptop demo data')
    defaults={p['code']:str(p['value']) for p in PARAMETERS}
    with store.tx() as c:
        pp=list(c.execute(select(points).where(points.c.asset==asset_id)).mappings())
        if not pp:raise ValueError('Unknown asset')
        for p in pp:
            if p['code'] in defaults:c.execute(points.update().where(points.c.id==p['id']).values(baseline=defaults[p['code']]))
        log(c,actor['name'],'Demo fixture recovery',asset_id,'Changes only the local illustrative source. No equipment command sent.')

def add_asset(store,actor,site,category,number,name):
    authorize(actor,store.org,('admin','engineer'))
    if category not in CATEGORIES or not isinstance(number,int) or number<1:raise ValueError('Select a category and positive asset number')
    if not 1<=len(name.strip())<=140:raise ValueError('Enter an asset name up to 140 characters')
    aid=f'{store.org}-{site}-{category.upper()}-{number:03}'
    with store.tx() as c:
        if not c.execute(select(sites.c.id).where(sites.c.id==site)).first():raise ValueError('Unknown substation')
        if c.execute(select(assets.c.id).where(assets.c.id==aid)).first():raise ValueError('That asset number already exists in this category')
        c.execute(assets.insert().values(id=aid,site=site,category=category,name=name.strip(),passport=json.dumps({'verification':'New asset — verify nameplate and instrument availability'})))
        catalogue=[p for p in PARAMETERS if p['group']==category]
        if category=='transformer':catalogue.append(dict(code='fan_command',name='Cooling-fan command',kind='S',unit='',value='ON',note='Cooling-controller state'))
        for p in catalogue:c.execute(points.insert().values(id=aid+'.'+p['code'],asset=aid,code=p['code'],name=p['name'],kind=p['kind'],unit=p['unit'],baseline=str(p['value']),value=None,observed=None,quality='Missing',source=store.config.source,note=p['note']))
        log(c,actor['name'],'Add asset',aid,name)
    return aid
