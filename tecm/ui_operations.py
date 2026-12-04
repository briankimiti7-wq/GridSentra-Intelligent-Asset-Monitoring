import json,time
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import select
from .config import ROOT
from .db import *
from .service import authorize,log
from .topology import get_topology,save_topology,topology_html
from .escalation import get_policy,save_policy,deadline_rows
from .limits import calibration_reminders
from .backups import backup_policy,save_backup_policy,create_backup,verify_backup,backup_folder

def eat(ts):return datetime.fromtimestamp(ts,ZoneInfo('Africa/Nairobi')).strftime('%d %b %Y %H:%M EAT')

def topology_ui(store,actor,site,snapshot,navigate):
    st.title('Electrical single-line diagram')
    record=get_topology(store,site,snapshot)
    if record['status']!='Approved':st.info('Reference / draft connectivity. An authorised engineer must verify it against the site drawing before it is used as the approved single-line diagram.')
    else:st.caption('Connectivity approved by '+record['approved_by']+' · '+eat(record['approved_at']))
    diagram_component=components.declare_component('tecm_single_line',path=str(ROOT/'frontend_sld'))
    event=diagram_component(html=topology_html(record,snapshot),key='sld-'+store.org+'-'+site,default=None)
    if event and event.get('event')!=st.session_state.get('last_sld_event'):
        st.session_state.last_sld_event=event.get('event')
        if event.get('id') in {a['id'] for a in snapshot['assets']}:navigate('Equipment',event['id'])
    st.download_button('Download topology mapping',record['body'],'tecm-'+site+'-single-line.json','application/json')
    with st.expander('Review or update site connectivity'):
        st.caption('Map nodes to existing asset IDs. A bus is a junction; each connection joins two node IDs. Coordinates use a 1200 × 580 drawing area. The downloadable mapping provides a starting template.')
        with st.form('topology-'+store.org+'-'+site):
            upload=st.file_uploader('Import a topology JSON mapping',type=['json']);text=st.text_area('Editable topology mapping',record['body'],height=330);approved=st.checkbox('I verified this connectivity against the approved site drawing.')
            if st.form_submit_button('Save reviewed connectivity',disabled=actor['role'] not in ('admin','engineer')):
                try:
                    body=json.loads(upload.getvalue().decode('utf-8') if upload else text);save_topology(store,actor,site,body,approved);st.rerun()
                except (ValueError,PermissionError,UnicodeError) as exc:st.error(str(exc))

def escalation_ui(store,site):
    rr=deadline_rows(store,site)
    st.subheader('Responsible staff & response deadlines')
    if rr:
        st.dataframe([{**r,'ack_due':eat(r['ack_due']),'inspection_due':eat(r['inspection_due'])} for r in rr],hide_index=True,width='stretch')
    else:st.info('No active alerts need a response.')
    ids={r['alert'] for r in rr};events=[e for e in store.rows(escalations) if e['alert'] in ids]
    if events:
        st.subheader('Escalation inbox')
        st.dataframe([{**e,'created':eat(e['created']),'deadline':eat(e['deadline'])} for e in events],hide_index=True,width='stretch')
    st.caption('Escalations are persistent in-app reminders. Level 1 flags an overdue acknowledgement; level 2 flags an overdue inspection. No external message is sent.')

def escalation_settings_ui(store,actor,site):
    policy=get_policy(store,site)
    with st.expander('Alert escalation policy'):
        with st.form('escalation-'+store.org+'-'+site):
            result={}
            cols=st.columns(2)
            for col,severity in zip(cols,('Critical','Warning')):
                with col:
                    st.subheader(severity)
                    r=policy[severity];result[severity]={'ack_minutes':int(st.number_input('Acknowledge within (minutes)',1,10080,r['ack_minutes'],key='ack-'+store.org+'-'+site+'-'+severity)), 'response_minutes':int(st.number_input('Inspect within (minutes)',1,10080,r['response_minutes'],key='response-'+store.org+'-'+site+'-'+severity)), 'responsible':st.text_input('Responsible staff / role',r['responsible'],key='responsible-'+store.org+'-'+site+'-'+severity),'escalate_to':st.text_input('Escalate overdue inspection to',r['escalate_to'],key='escalate-'+store.org+'-'+site+'-'+severity)}
            if st.form_submit_button('Save escalation policy',disabled=actor['role'] not in ('admin','engineer')):
                try:save_policy(store,actor,site,result);st.rerun()
                except (ValueError,PermissionError) as exc:st.error(str(exc))

def calibration_ui(store,site):
    st.subheader('Calibration reminders')
    rr=calibration_reminders(store,site)
    if rr:st.dataframe(rr,hide_index=True,width='stretch')
    else:st.info('No calibration dates are recorded for this substation. Add them in Equipment → Limits & calibration.')

def backups_ui(store,actor):
    st.subheader('Scheduled backups & restore verification')
    if actor['role'] not in ('admin','engineer'):st.info('Backups require engineer or admin access.');return
    policy=backup_policy(store)
    with st.form('backup-policy-'+store.org):
        enabled=st.checkbox('Enable scheduled organisation backups',policy['enabled']);hours=int(st.number_input('Backup every (hours)',1,720,policy['interval_hours']))
        if st.form_submit_button('Save backup schedule'):
            try:save_backup_policy(store,actor,enabled,hours);st.rerun()
            except (ValueError,PermissionError) as exc:st.error(str(exc))
    st.caption('The worker runs the schedule while TECM is running. SQLite archives include this organisation’s database and uploaded asset files. Each scheduled SQLite backup is restored into a temporary folder and checked without replacing your working data.')
    if st.button('Run backup and verification now',key='backup-now-'+store.org):
        authorize(actor,store.org,('admin','engineer'))
        try:
            with st.spinner('Creating the snapshot and checking recovery…'):result=create_backup(store)
            st.success(result['status']);st.rerun()
        except Exception as exc:st.error(str(exc) if isinstance(exc,ValueError) else 'Backup failed. See the recorded status and storage configuration.')
    runs=sorted(store.rows(backup_runs),key=lambda r:r['at'],reverse=True)
    if runs:
        st.dataframe([{**r,'at':eat(r['at'])} for r in runs[:30]],hide_index=True,width='stretch')
        good=[r for r in runs if r['status'] in ('Verified restore','Restore drill pending')]
        if good:
            identifier=st.selectbox('Stored snapshot',[r['id'] for r in good],format_func=lambda id:next(eat(r['at'])+' · '+r['status'] for r in good if r['id']==id),key='backup-select-'+store.org)
            row=next(r for r in good if r['id']==identifier);filename=row['filename']
            if Path(filename).name!=filename:st.error('Invalid archive reference');return
            path=backup_folder(store)/filename
            if path.is_file():
                st.download_button('Download organisation backup',path.read_bytes(),filename,'application/zip',key='backup-download-'+store.org)
                if st.button('Repeat isolated restore check',key='backup-verify-'+store.org):
                    try:
                        report=verify_backup(path)
                        with store.tx() as c:put_state(c,'last_restore_check',json.dumps({'at':time.time(),'report':report}));log(c,actor['name'],'Verify isolated restore',identifier,json.dumps(report))
                        st.success(report['restore_test']);st.json(report)
                    except (ValueError,OSError) as exc:st.error(str(exc))
    if store.config.database_url:st.info('PostgreSQL needs pg_dump and pg_restore on the server. Archive checks are recorded separately from a full isolated PostgreSQL restore drill. See SITE_UPGRADE.md.')
