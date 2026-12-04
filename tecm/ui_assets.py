"""UI for real asset documents, identification, approved limits and calibration."""
import base64,json,os,time
from datetime import date
from io import BytesIO
import streamlit as st
from sqlalchemy import select
from .db import *
from .asset_files import *
from .limits import *
from .presentation import photo_data

def selected_photo(store,asset):
    try:actual=actual_photo(store,asset['id'])
    except (ValueError,OSError):return photo_data(asset['category']),'Uploaded photo unavailable · representative image'
    if actual:
        row,data=actual;mime='image/png' if row['filename'].lower().endswith('.png') else 'image/jpeg'
        return 'data:'+mime+';base64,'+base64.b64encode(data).decode(),'Uploaded site photo'
    return photo_data(asset['category']),'Representative equipment image'

def asset_files_ui(store,actor,asset):
    aid=asset['id'];st.subheader('Asset photographs, nameplate and documents')
    rows=store.rows(attachments,attachments.c.asset==aid)
    if rows:
        selected=st.selectbox('Stored asset file',[r['id'] for r in rows],format_func=lambda id:next(r['kind']+' · '+r['name'] for r in rows if r['id']==id),key='file-'+aid)
        try:
            row,data=read_attachment(store,selected)
            if row['filename'].lower().endswith(('.png','.jpg','.jpeg')):st.image(data,width=450)
            st.download_button('Download '+row['kind'].lower(),data,row['name'],key='download-'+row['id'])
            st.caption('Uploaded by '+row['actor']+' · SHA-256 '+row['sha256'][:16]+'…')
        except (OSError,ValueError) as exc:st.error(str(exc))
    else:st.info('No actual site files have been uploaded for this asset yet.')
    with st.form('asset-upload-'+aid,clear_on_submit=True):
        kind=st.selectbox('File category',KINDS);file=st.file_uploader('PNG / JPEG / PDF · maximum 15 MB',type=['png','jpg','jpeg','pdf'])
        if st.form_submit_button('Save asset file',disabled=actor['role']=='viewer'):
            try:
                if file is None:raise ValueError('Choose a file first')
                upload_asset_file(store,actor,aid,kind,file.name,file.getvalue());st.rerun()
            except (ValueError,PermissionError) as exc:st.error(str(exc))
    st.subheader('QR equipment identification')
    base=os.getenv('TECM_PUBLIC_URL','')
    try:payload=qr_payload(store.org,aid,base);png=qr_png(store.org,aid,base)
    except ValueError as exc:st.error(str(exc));return
    c1,c2=st.columns([1,3]);c1.image(png,width=150);c2.code(aid);c2.caption('Site link encoded.' if base else 'QR contains the permanent asset identifier. A site URL can be configured for direct browser opening.');c2.download_button('Download QR PNG',png,aid+'-QR.png','image/png',key='qr-'+aid)
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader,simpleSplit
    out=BytesIO();c=canvas.Canvas(out,pagesize=(90*mm,110*mm));c.setFont('Helvetica-Bold',12);c.drawCentredString(45*mm,100*mm,'TECM · EQUIPMENT ID');c.drawImage(ImageReader(BytesIO(png)),17*mm,34*mm,56*mm,56*mm);c.setFont('Helvetica',8)
    y=29*mm
    for line in simpleSplit(asset['name']+' | '+aid,'Helvetica',8,78*mm):c.drawCentredString(45*mm,y,line);y-=11
    c.showPage();c.save();c2.download_button('Download printable ID label',out.getvalue(),aid+'-label.pdf','application/pdf',key='qr-label-'+aid)

def asset_limits_ui(store,actor,asset):
    aid=asset['id'];numeric=[p for p in asset['points'] if p['kind']!='S'];pids={p['id'] for p in numeric}
    st.subheader('Approved operating limits')
    rules=[r for r in store.rows(asset_limits) if r['point'] in pids]
    if rules:st.dataframe(rules,hide_index=True,width='stretch')
    else:st.info('No asset-specific limits are approved. Enter the engineering basis and review a draft before activating it.')
    if numeric:
        with st.form('limits-'+aid):
            pid=st.selectbox('Numeric measurement',sorted(pids),format_func=lambda id:next(p['name']+' ['+p['unit']+']' for p in numeric if p['id']==id));direction=st.selectbox('Limit direction',['High','Low'])
            cols=st.columns(3);warn=cols[0].number_input('Warning limit',value=None);crit=cols[1].number_input('Critical limit',value=None);recovery=cols[2].number_input('Recovery threshold',value=None);persistence=int(st.number_input('Detection persistence (seconds)',min_value=15,max_value=86400,value=30));reason=st.text_area('Manufacturer / engineering basis and review reference')
            if st.form_submit_button('Save draft limits',disabled=actor['role'] not in ('admin','engineer')):
                try:
                    if any(x is None for x in (warn,crit,recovery)):raise ValueError('Enter all three thresholds in the displayed engineering units')
                    propose_limit(store,actor,pid,direction,warn,crit,recovery,persistence,reason);st.rerun()
                except (ValueError,PermissionError) as exc:st.error(str(exc))
        drafts=[r for r in rules if r['status']=='Draft']
        if drafts:
            chosen=st.selectbox('Draft for review',[r['id'] for r in drafts],format_func=lambda id:next(r['point']+' · version '+str(r['version']) for r in drafts if r['id']==id),key='draft-'+aid)
            confirmed=st.checkbox('I have verified the instrument units, manufacturer limits and engineering basis.',key='approval-'+aid)
            if st.button('Approve selected limits',disabled=not confirmed or actor['role'] not in ('admin','engineer'),key='approve-'+aid):
                try:approve_limit(store,actor,chosen);st.rerun()
                except (ValueError,PermissionError) as exc:st.error(str(exc))
    st.subheader('Calibration schedule')
    reminders=[r for r in calibration_reminders(store,asset['site']) if r['point'] in {p['id'] for p in asset['points']}]
    if reminders:st.dataframe(reminders,hide_index=True,width='stretch')
    with st.form('calibration-'+aid):
        pid=st.selectbox('Instrument point',[p['id'] for p in asset['points']],format_func=lambda id:next(p['name'] for p in asset['points'] if p['id']==id));due=st.date_input('Next calibration due',value=None);last=st.date_input('Last calibration completed',value=None);person=st.text_input('Responsible person');certificate=st.text_input('Calibration certificate reference');note=st.text_area('Calibration / verification note')
        if st.form_submit_button('Save calibration schedule',disabled=actor['role']=='viewer'):
            try:
                if due is None:raise ValueError('Choose the next calibration due date')
                calibration_save(store,actor,pid,due,person,last or '',certificate,note);st.rerun()
            except (ValueError,PermissionError) as exc:st.error(str(exc))
