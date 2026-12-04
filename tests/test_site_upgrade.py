import hashlib,io,json,sqlite3,time,zipfile
from pathlib import Path
from datetime import date,timedelta
import pytest
from PIL import Image
from sqlalchemy import select
from tecm.config import Config
from tecm.db import *
from tecm.service import seed,snapshot,alert_action
from tecm.asset_files import *
from tecm.limits import *
from tecm.topology import *
from tecm.escalation import *
from tecm.backups import *
from tecm.service_animations import WALKTHROUGHS,service_animation_html
from tecm.ui_assets import selected_photo
from manage import backup,restore
ACTOR={'name':'Test Engineer','role':'engineer','organisations':['KENGEN']}
VIEWER={**ACTOR,'role':'viewer'}
@pytest.fixture
def store(tmp_path):
    s=Store(Config(tmp_path),'KENGEN');seed(s);return s
@pytest.fixture
def photo():
    out=io.BytesIO();Image.new('RGB',(32,32),'blue').save(out,format='PNG');return out.getvalue()

def test_upgrade_additive_preserves_existing_data(tmp_path):
    s=Store(Config(tmp_path),'KENGEN');seed(s)
    with s.tx() as c:
        for table in (escalations,escalation_policies,backup_runs,attachments,asset_limits,calibrations,diagrams):table.drop(c)
        c.execute(state.update().where(state.c.key=='schema').values(value='1'))
    s.engine.dispose();reopened=Store(Config(tmp_path),'KENGEN')
    assert len(reopened.rows(assets))==370
    assert reopened.rows(state,state.c.key=='schema')[0]['value']=='2'
    assert list((tmp_path/'schema_backups').glob('*.sqlite3'))

def test_files_real_photo_and_scoping(store,photo):
    a=store.rows(assets)[0]
    identifier=upload_asset_file(store,ACTOR,a['id'],'Asset photo','../photo.png',photo)
    row,data=read_attachment(store,identifier);assert row['name']=='photo.png' and data==photo
    assert upload_asset_file(store,ACTOR,a['id'],'Asset photo','same.png',photo)==identifier
    assert actual_photo(store,a['id'])[0]['id']==identifier
    assert selected_photo(store,a)[1]=='Uploaded site photo'
    for kind,name,data in [('Manual','bad.exe',photo),('Asset photo','bad.png',b'not an image'),('Manual','bad.pdf',b'not a pdf')]:
        with pytest.raises(ValueError):upload_asset_file(store,ACTOR,a['id'],kind,name,data)
    with pytest.raises(PermissionError):upload_asset_file(store,VIEWER,a['id'],'Asset photo','photo.png',photo)
    with pytest.raises(ValueError):upload_asset_file(store,ACTOR,'KPLC-OTHER','Asset photo','photo.png',photo)
    other=Store(Config(store.config.data),'KPLC');seed(other)
    with pytest.raises(ValueError):read_attachment(other,identifier)

def test_attachment_tamper_detected(store,photo):
    a=store.rows(assets)[0];identifier=upload_asset_file(store,ACTOR,a['id'],'Nameplate scan','nameplate.png',photo)
    row=store.rows(attachments,attachments.c.id==identifier)[0];(file_root(store)/row['filename']).write_bytes(b'bad')
    with pytest.raises(ValueError):read_attachment(store,identifier)

def test_qr_identifier_and_site_link():
    assert qr_payload('KENGEN','TX1')=='TECM:KENGEN:TX1'
    assert qr_payload('KENGEN','TX1','https://tecm.example.test').endswith('/?org=KENGEN&asset=TX1')
    assert qr_png('KENGEN','TX1').startswith(b'\x89PNG')
    for url in ('javascript:alert(1)','https://user:password@site.test','https://site.test/?secret=x'):
        with pytest.raises(ValueError):qr_payload('KENGEN','TX1',url)

def test_limits_draft_approval_detection_recovery(store):
    p=next(p for p in store.rows(points) if p['id'].endswith('TRANSFORMER-001.top_oil'));now=time.time()
    rule=propose_limit(store,ACTOR,p['id'],'High',80,90,75,15,'Manufacturer manual reviewed by engineer')
    with store.tx() as c:c.execute(points.update().where(points.c.id==p['id']).values(value='95',observed=now,quality='Good'))
    evaluate_limits(store,now);assert not store.rows(alerts,alerts.c.rule=='limit:'+rule)
    with pytest.raises(PermissionError):approve_limit(store,VIEWER,rule)
    approve_limit(store,ACTOR,rule)
    evaluate_limits(store,now)
    with store.tx() as c:c.execute(points.update().where(points.c.id==p['id']).values(observed=now+16))
    evaluate_limits(store,now+16);aa=store.rows(alerts,alerts.c.rule=='limit:'+rule);assert len(aa)==1 and aa[0]['severity']=='Critical'
    al=aa[0];snap=json.loads(al['snapshot']);assert snap['approved_by']=='Test Engineer'
    alert_action(store,ACTOR,al['id'],'Acknowledge');alert_action(store,ACTOR,al['id'],'Inspect','Cooling repaired and checked by engineer')
    with pytest.raises(ValueError):alert_action(store,ACTOR,al['id'],'Resolve')
    with store.tx() as c:
        c.execute(points.update().where(points.c.id==p['id']).values(value='70',observed=now));c.execute(alerts.update().where(alerts.c.id==al['id']).values(recovery_since=now-61))
    alert_action(store,ACTOR,al['id'],'Resolve');assert store.rows(alerts,alerts.c.id==al['id'])[0]['status']=='Resolved'

def test_limit_validation_and_supersession(store):
    p=store.rows(points)[0]
    with pytest.raises(ValueError):propose_limit(store,ACTOR,p['id'],'High',90,80,95,15,'Manual engineering review')
    a=propose_limit(store,ACTOR,p['id'],'Low',60,50,70,15,'Manual engineering review');approve_limit(store,ACTOR,a)
    b=propose_limit(store,ACTOR,p['id'],'Low',55,45,65,15,'Updated manufacturer review');approve_limit(store,ACTOR,b)
    assert store.rows(asset_limits,asset_limits.c.id==a)[0]['status']=='Superseded'
    assert store.rows(asset_limits,asset_limits.c.id==b)[0]['version']==2

def test_calibration_reminders(store):
    p=store.rows(points)[0];today=date(2026,11,30)
    calibration_save(store,ACTOR,p['id'],today-timedelta(days=1),'Calibration engineer',today-timedelta(days=365),'CERT-001','Scheduled inspection')
    r=calibration_reminders(store,today=today);assert r[0]['reminder']=='Overdue'
    with pytest.raises(PermissionError):calibration_save(store,VIEWER,p['id'],today,'Viewer')

def test_clickable_diagram_approved_scope(store):
    ss=snapshot(store,'MAS');body=reference_topology(ss);save_topology(store,ACTOR,'MAS',body,True);record=get_topology(store,'MAS',ss)
    assert record['status']=='Approved'
    html=topology_html(record,ss);assert 'data-asset="KENGEN-MAS-TRANSFORMER-001"' in html
    body['nodes'].append({'id':'illegal','type':'asset','asset_id':'KPLC-OTHER','x':1,'y':1})
    with pytest.raises(ValueError):save_topology(store,ACTOR,'MAS',body)
    with pytest.raises(PermissionError):save_topology(store,VIEWER,'MAS',reference_topology(ss))

def test_escalation_deadlines_dedup_and_satisfaction(store):
    now=time.time();escalation_tick(store,now+7200);events=store.rows(escalations);assert events
    count=len(events);escalation_tick(store,now+7201);assert len(store.rows(escalations))==count
    al=store.rows(alerts)[0];alert_action(store,ACTOR,al['id'],'Acknowledge');alert_action(store,ACTOR,al['id'],'Inspect','An engineer inspected and recorded the evidence')
    escalation_tick(store,now+7202)
    assert all(r['state']=='Satisfied' for r in store.rows(escalations,escalations.c.alert==al['id']))
    assert deadline_rows(store,'MAS')
    with pytest.raises(PermissionError):save_policy(store,VIEWER,'MAS',DEFAULT_POLICY)

def test_scheduled_backup_full_restore_with_documents(store,photo,tmp_path):
    a=store.rows(assets)[0];identifier=upload_asset_file(store,ACTOR,a['id'],'Asset photo','site.png',photo)
    result=create_backup(store);assert result['status']=='Verified restore'
    destination=tmp_path/'restored';report=verify_backup(result['path'],destination);assert report['assets_restored']==370 and report['attachments_restored']==1
    restored=Store(Config(destination),'KENGEN');assert read_attachment(restored,identifier)[1]==photo
    assert scheduled_backup_tick(store) is None
    with pytest.raises(ValueError):verify_backup(result['path'],destination)
    save_backup_policy(store,ACTOR,False,24);assert scheduled_backup_tick(store,time.time()+1000000) is None

def test_backup_detects_corruption(store,tmp_path):
    result=create_backup(store);bad=tmp_path/'damaged.zip'
    with zipfile.ZipFile(result['path']) as src,zipfile.ZipFile(bad,'w') as out:
        for name in src.namelist():out.writestr(name,b'changed' if name.endswith('.sqlite3') else src.read(name))
    with pytest.raises(ValueError):verify_backup(bad)

def test_legacy_cli_backup_includes_uploaded_files(store,photo,tmp_path):
    a=store.rows(assets)[0];identifier=upload_asset_file(store,ACTOR,a['id'],'Asset photo','site.png',photo)
    file=backup(store.config,tmp_path/'all.zip');destination=restore(file,tmp_path/'all-restored');s=Store(Config(destination),'KENGEN')
    assert read_attachment(s,identifier)[1]==photo

@pytest.mark.parametrize('service',list(WALKTHROUGHS))
def test_service_animation(service):
    html=service_animation_html(service)
    assert 'requestAnimationFrame(frame)' in html and WALKTHROUGHS[service]['benefit'] in html
    assert '<button' not in html and 'no equipment command is sent' in html

def test_scheduled_snapshot_defaults_and_timing(store):
    result=scheduled_backup_tick(store)
    assert result['status']=='Verified restore'
    assert scheduled_backup_tick(store) is None
    assert store.rows(backup_runs)[0]['status']=='Verified restore'

def test_stale_approved_limit_recovery_cancels(store):
    p=store.rows(points)[0];now=time.time();rule=propose_limit(store,ACTOR,p['id'],'High',10,20,5,15,'Test engineering basis approved');approve_limit(store,ACTOR,rule)
    with store.tx() as c:
        c.execute(alerts.insert().values(id='stale-rule',asset=p['asset'],rule='limit:'+rule,severity='Warning',title='Review',status='Open',opened=now-100,finding='',recovery_since=now-70,snapshot=json.dumps({'code':p['code'],'direction':'High','recovery':5})))
        c.execute(points.update().where(points.c.id==p['id']).values(value='1',observed=now-500,quality='Good'))
    evaluate_limits(store,now)
    assert store.rows(alerts,alerts.c.id=='stale-rule')[0]['recovery_since'] is None

def test_topology_escapes_asset_labels(store):
    ss=snapshot(store,'MAS');ss['assets'][0]['name']='<script>bad()</script>'
    record={'body':json.dumps(reference_topology(ss)),'status':'Draft'}
    html=topology_html(record,ss)
    assert '&lt;script&gt;' in html and '<script>bad()</script>' not in html

def test_site_without_approved_limits_is_not_reported_healthy(tmp_path):
    s=Store(Config(tmp_path,mode='site',source='jsonl'),'KENGEN');seed(s);now=time.time()
    with s.tx() as c:c.execute(points.update().values(observed=now,value='1',quality='Good'))
    assert all(a['condition']=='Unknown' for a in snapshot(s,'MAS')['assets'])

def test_worker_gap_restarts_limit_persistence(store):
    p=store.rows(points)[0];now=time.time();rule=propose_limit(store,ACTOR,p['id'],'High',10,20,5,15,'Engineering basis for an outage test');approve_limit(store,ACTOR,rule)
    with store.tx() as c:
        c.execute(points.update().where(points.c.id==p['id']).values(value='30',observed=now,quality='Good'));put_state(c,'persist:'+rule,now-500);put_state(c,'approved_limits_heartbeat',now-500)
    evaluate_limits(store,now)
    assert not store.rows(alerts,alerts.c.rule=='limit:'+rule)
