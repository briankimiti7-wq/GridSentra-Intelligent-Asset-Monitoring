import time,json
from dataclasses import replace
import pytest
from sqlalchemy import select
from tecm.config import Config
from tecm.db import *
from tecm.service import *
from tecm.collector import jsonl_tick
from tecm.reports import pdf,xlsx
from manage import backup,restore

@pytest.fixture
def store(tmp_path):
    s=Store(Config(tmp_path),'KENGEN');seed(s);return s
ACTOR={'name':'Engineer','role':'engineer','organisations':['KENGEN']}
def test_inventory_counts_and_twenty_measured(store):
    assert len(store.rows(assets))==370
    for site in ('MAS','KAM','GIT','KIA','KIN'):
        ss=snapshot(store,site);assert len(ss['assets'])==74
        assert len([a for a in ss['assets'] if a['category']=='transformer'])==4
        for a in ss['assets']:
            if a['category']=='transformer':assert sum(p['kind']=='M' for p in a['points'])==20
    assert snapshot(store,'MAS')['kpis']==[74,2,5,3,4]
def test_seed_idempotent(store):
    n=len(store.rows(samples));seed(store);assert len(store.rows(samples))==n
    assert len(store.rows(assets))==370

def test_org_isolation(store):
    second=Store(store.config,'KPLC');seed(second)
    assert all(a['id'].startswith('KPLC-') for a in second.rows(assets))
    assert all(a['id'].startswith('KENGEN-') for a in store.rows(assets))
    with pytest.raises(PermissionError):alert_action(second,ACTOR,second.rows(alerts)[0]['id'],'Acknowledge')

def test_out_of_order_duplicate_and_validation(store):
    p=store.rows(points)[0];now=time.time()
    event=dict(event_id='event1',point=p['id'],observed=now,value=80,quality='Good')
    with store.tx() as c:
        assert ingest(c,event,'gateway');assert not ingest(c,event,'gateway')
        assert ingest(c,{**event,'event_id':'old','observed':now-20,'value':20},'gateway')
        for changes in ({'value':'NaN'},{'point':'OTHER.point'},{'observed':now+1000},{'quality':'fake'}):
            with pytest.raises(ValueError):ingest(c,{**event,**changes,'event_id':uid()},'gateway')
    assert store.rows(points,points.c.id==p['id'])[0]['value']=='80'

def test_stale_not_normal(store):
    ss=snapshot(store,'MAS');tx4=next(a for a in ss['assets'] if a['name']=='Masinga TX4')
    assert (tx4['condition'],tx4['quality'])==('Unknown','Stale')

def test_viewer_cannot_mutate(store):
    viewer={**ACTOR,'role':'viewer'}
    with pytest.raises(PermissionError):alert_action(store,viewer,store.rows(alerts)[0]['id'],'Acknowledge')
    with pytest.raises(PermissionError):work_action(store,viewer,store.rows(workorders)[0]['id'],'Complete','Test complete work')

def test_guarded_resolution_and_recurrence(store):
    al=next(a for a in store.rows(alerts) if a['rule']=='dc-low' and '-MAS-' in a['asset']);aid=al['id']
    with pytest.raises(ValueError):alert_action(store,ACTOR,aid,'Resolve')
    alert_action(store,ACTOR,aid,'Acknowledge')
    alert_action(store,ACTOR,aid,'Inspect','Charger restored and output verified')
    with pytest.raises(ValueError):alert_action(store,ACTOR,aid,'Resolve')
    now=time.time();pid=al['asset']+'.string_v'
    with store.tx() as c:
        c.execute(points.update().where(points.c.id==pid).values(value='124.8',observed=now,quality='Good'))
        c.execute(alerts.update().where(alerts.c.id==aid).values(recovery_since=now-61))
    alert_action(store,ACTOR,aid,'Resolve')
    assert store.rows(alerts,alerts.c.id==aid)[0]['status']=='Resolved'
    with store.tx() as c:
        c.execute(points.update().where(points.c.id==pid).values(value='104',observed=now,quality='Good'));put_state(c,'fault:'+al['asset']+':dc-low',now-31)
    evaluate(store,now)
    new=store.rows(alerts,alerts.c.asset==al['asset'],alerts.c.status!='Resolved');assert len(new)==1 and new[0]['id']!=aid
    evaluate(store,now+1);assert len(store.rows(alerts,alerts.c.asset==al['asset'],alerts.c.status!='Resolved'))==1

def test_stale_cancels_recovery(store):
    al=next(a for a in store.rows(alerts) if a['rule']=='dc-low')
    with store.tx() as c:
        c.execute(alerts.update().where(alerts.c.id==al['id']).values(recovery_since=time.time()-100))
        c.execute(points.update().where(points.c.id==al['asset']+'.string_v').values(observed=time.time()-1000,value='124'))
    evaluate(store);assert store.rows(alerts,alerts.c.id==al['id'])[0]['recovery_since'] is None

def test_jsonl_cursor_partial_and_quarantine(tmp_path):
    s=Store(Config(tmp_path,source='jsonl'),'KENGEN');seed(s)
    assert not s.rows(samples) and not s.rows(alerts)
    p=s.rows(points)[0];path=tmp_path/'inbox/kengen.jsonl';path.parent.mkdir()
    event=dict(event_id='one',point=p['id'],observed=time.time(),value=65,quality='Good')
    raw=json.dumps(event).encode();path.write_bytes(raw)
    jsonl_tick(s);assert not s.rows(samples)
    with path.open('ab') as f:f.write(b'\ninvalid json\n'+raw+b'\n')
    jsonl_tick(s);jsonl_tick(s);assert len(s.rows(samples))==1
    assert (path.parent/'kengen.rejected.jsonl').exists()
    assert any(x['action']=='Quarantine' for x in s.rows(audit))

def test_backup_restore(store,tmp_path):
    target=backup(store.config,tmp_path/'safe.zip');destination=restore(target,tmp_path/'restored')
    s=Store(replace(store.config,data=destination),'KENGEN');assert len(s.rows(assets))==370
    with pytest.raises(ValueError):restore(target,destination)
    with pytest.raises(ValueError):backup(store.config,target)

def test_reports(store):
    ss=snapshot(store,'MAS');assert pdf(ss,'Masinga','Illustrative').startswith(b'%PDF')
    assert xlsx(ss,'Masinga','Illustrative').startswith(b'PK')
    assert b"'=HYPERLINK" in export_csv([{'text':'=HYPERLINK("bad")'}])

def test_postgres_config_and_sql_compilation(tmp_path):
    from sqlalchemy.dialects import postgresql
    c=Config(tmp_path,database_url='postgresql+psycopg://user:secret@server/tecm_{organisation}')
    assert c.url('KENGEN').endswith('tecm_kengen')
    assert c.url('KPLC').endswith('tecm_kplc')
    for table in metadata.tables.values():
        from sqlalchemy.schema import CreateTable
        assert str(CreateTable(table).compile(dialect=postgresql.dialect()))
    with pytest.raises(ValueError):replace(c,database_url='postgresql+psycopg://a/b').url('KENGEN')

def test_work_order_persistence(store):
    w=store.rows(workorders)[0]
    with pytest.raises(ValueError):work_action(store,ACTOR,w['id'],'Complete','')
    work_action(store,ACTOR,w['id'],'Complete','Cooling fan connections repaired and verified')
    assert store.rows(workorders,workorders.c.id==w['id'])[0]['status']=='Complete'

def test_add_inventory_and_demo_recovery(store):
    aid=add_asset(store,ACTOR,'MAS','transformer',5,'Masinga TX5')
    assert len(snapshot(store,'MAS')['assets'])==75
    assert sum(p['kind']=='M' for p in store.rows(points,points.c.asset==aid))==20
    with pytest.raises(ValueError):add_asset(store,ACTOR,'MAS','transformer',5,'Duplicate')
    tx2=next(a for a in snapshot(store,'MAS')['assets'] if a['name']=='Masinga TX2')
    demo_recovery(store,ACTOR,tx2['id']);demo_tick(store)
    assert next(p for p in store.rows(points,points.c.asset==tx2['id']) if p['code']=='fan_rpm')['value']=='1450'

def test_site_profile_has_no_generated_measurements(tmp_path):
    s=Store(Config(tmp_path,mode='site',source='jsonl'),'KENGEN');seed(s)
    assert not s.rows(samples) and not s.rows(alerts) and not s.rows(workorders)
    assert all(a['condition']=='Unknown' for a in snapshot(s,'MAS')['assets'])
    with pytest.raises(PermissionError):demo_recovery(s,ACTOR,s.rows(assets)[0]['id'])

def test_password_auth_and_scope(tmp_path,monkeypatch):
    from tecm.auth import login
    from argon2 import PasswordHasher
    path=tmp_path/'users.json';path.write_text(json.dumps({'operator':{'name':'Operator','password_hash':PasswordHasher().hash('test-password-only'),'role':'viewer','organisations':['KPLC']}}))
    monkeypatch.setenv('TECM_USERS_FILE',str(path));cfg=Config(tmp_path,mode='site',source='jsonl')
    assert login(cfg,'operator','wrong') is None
    actor=login(cfg,'operator','test-password-only');assert actor['organisations']==['KPLC'] and actor['role']=='viewer'

def test_malformed_json_object_quarantined(tmp_path):
    s=Store(Config(tmp_path,source='jsonl'),'KENGEN');seed(s)
    p=tmp_path/'inbox/kengen.jsonl';p.parent.mkdir();p.write_text('[]\nnull\n{"event_id": []}\n')
    jsonl_tick(s)
    assert len([x for x in s.rows(audit) if x['action']=='Quarantine'])==3

def test_cooling_requires_command_and_rising_temperature(store):
    a=next(a for a in store.rows(assets) if a['name']=='Masinga TX1');now=time.time()
    with store.tx() as c:
        for code,val in [('fan_rpm','0'),('fan_command','OFF'),('top_oil','80')]:c.execute(points.update().where(points.c.id==a['id']+'.'+code).values(value=val,observed=now,quality='Good'))
        c.execute(samples.insert().values(id=uid(),point=a['id']+'.top_oil',observed=now-65,value='60',quality='Good',source='demo'))
        put_state(c,'fault:'+a['id']+':cooling',now-40)
    evaluate(store,now);assert not store.rows(alerts,alerts.c.asset==a['id'],alerts.c.rule=='cooling')
    with store.tx() as c:
        c.execute(points.update().where(points.c.id==a['id']+'.fan_command').values(value='ON'));put_state(c,'fault:'+a['id']+':cooling',now-40)
    evaluate(store,now);assert len(store.rows(alerts,alerts.c.asset==a['id'],alerts.c.rule=='cooling'))==1
