"""Validated electrical topology; condition dots never imply circuit energisation."""
import json,math
from html import escape
from sqlalchemy import select
from .db import diagrams,assets
from .service import authorize,log

def reference_topology(snapshot):
    aa=snapshot['assets'];tx=[a for a in aa if a['category']=='transformer'][:4];cb=[a for a in aa if a['category']=='breakers'][:4]
    nodes=[dict(id='hv',type='bus',label='Incoming bus · verify rating',x=75,y=75,width=1050),dict(id='lv',type='bus',label='Outgoing bus · verify rating',x=75,y=505,width=1050)]
    edges=[]
    for i,a in enumerate(tx):
        x=190+i*270;cid='cb'+str(i);tid='tx'+str(i)
        if i<len(cb):nodes.append(dict(id=cid,type='asset',asset_id=cb[i]['id'],x=x,y=210));edges.extend([{'from':'hv','to':cid},{'from':cid,'to':tid}])
        else:edges.append({'from':'hv','to':tid})
        nodes.append(dict(id=tid,type='asset',asset_id=a['id'],x=x,y=355));edges.append({'from':tid,'to':'lv'})
    return {'title':'Substation electrical single-line','nodes':nodes,'edges':edges}

def validate_topology(body,asset_ids):
    if not isinstance(body,dict) or not isinstance(body.get('nodes'),list) or not isinstance(body.get('edges'),list):raise ValueError('Topology requires nodes and edges arrays')
    if not 1<=len(body['nodes'])<=150 or len(body['edges'])>300:raise ValueError('Use 1–150 nodes and at most 300 connections')
    ids=set()
    for n in body['nodes']:
        if not isinstance(n,dict) or not isinstance(n.get('id'),str) or not 1<=len(n['id'])<=60 or n['id'] in ids:raise ValueError('Each node needs a unique short text ID')
        ids.add(n['id'])
        if n.get('type') not in ('bus','asset','terminal'):raise ValueError('Node type must be bus, asset or terminal')
        if n['type']=='asset' and n.get('asset_id') not in asset_ids:raise ValueError('Every mapped asset must belong to this substation')
        for field,max_value in [('x',1200),('y',580)]:
            v=n.get(field)
            if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or not 0<=v<=max_value:raise ValueError('Node coordinates must be inside the 1200×580 drawing area')
        if n['type']=='bus' and not 0<float(n.get('width',100))<=1200-n['x']:raise ValueError('Bus width extends outside the drawing')
        if not isinstance(n.get('label',''),str) or len(n.get('label',''))>100:raise ValueError('Labels must be text up to 100 characters')
    for e in body['edges']:
        if not isinstance(e,dict) or e.get('from') not in ids or e.get('to') not in ids or e['from']==e['to']:raise ValueError('Connections need two different existing nodes')
    return body

def get_topology(store,site,snapshot):
    rr=store.rows(diagrams,diagrams.c.site==site)
    return rr[0] if rr else {'site':site,'body':json.dumps(reference_topology(snapshot)),'status':'Reference template','approved_by':'','approved_at':None}

def save_topology(store,actor,site,body,approve=False):
    authorize(actor,store.org,('admin','engineer'))
    scoped={a['id'] for a in store.rows(assets,assets.c.site==site)};validate_topology(body,scoped)
    import time
    values=dict(body=json.dumps(body),status='Approved' if approve else 'Draft',approved_by=actor['name'] if approve else '',approved_at=time.time() if approve else None)
    with store.tx() as c:
        if c.execute(select(diagrams.c.site).where(diagrams.c.site==site)).first():c.execute(diagrams.update().where(diagrams.c.site==site).values(**values))
        else:c.execute(diagrams.insert().values(site=site,**values))
        log(c,actor['name'],'Approve topology' if approve else 'Save topology draft',site)

def topology_html(record,snapshot):
    body=json.loads(record['body']);aa={a['id']:a for a in snapshot['assets']};validate_topology(body,set(aa));nodes={n['id']:n for n in body['nodes']};lines=[];symbols=[]
    for e in body['edges']:
        a,b=nodes[e['from']],nodes[e['to']];ax,ay=a['x'],a['y'];bx,by=b['x'],b['y']
        if a['type']=='bus':ax=bx
        if b['type']=='bus':bx=ax
        lines.append(f'<path d="M{ax} {ay}V{(ay+by)/2}H{bx}V{by}" fill="none" stroke="#7289A6" stroke-width="3"/>')
    for n in nodes.values():
        x,y=n['x'],n['y'];label=escape(n.get('label',''))
        if n['type']=='bus':symbols.append(f'<path d="M{x} {y}h{float(n.get("width",100))}" stroke="#526176" stroke-width="7"/><text x="{x}" y="{y-16}">{label}</text>');continue
        if n['type']=='terminal':symbols.append(f'<circle cx="{x}" cy="{y}" r="8" fill="#526176"/><text x="{x+15}" y="{y}">{label}</text>');continue
        a=aa[n['asset_id']];g=a['category'];condition=a['condition'];color={'Critical':'#C53030','Warning':'#BF7400','Normal':'#167442','Unknown':'#9aacc0'}.get(condition,'#9aacc0')
        symbol={'transformer':'<circle cy="-12" r="24"/><circle cy="16" r="24"/>','breakers':'<rect x="-20" y="-27" width="40" height="54"/><path d="M0 -38V-17 M0 17V38 M0 -17L0 17"/>','ctvt':'<circle r="24"/><path d="M0 -38V38"/>','arresters':'<path d="M0 -38V-25L-12 -12L12 0L-12 12L0 25V38 M-16 38H16 M-10 45H10"/>','dc':'<path d="M-20 -25H20 M-12 -12H12 M-20 2H20 M-12 15H12 M0 -38V-25 M0 15V38"/>','relays':'<rect x="-28" y="-24" width="56" height="48"/><text x="-8" y="6">R</text>','bushings':'<path d="M0 -38V38 M-16 -20H16 M-20 -7H20 M-23 7H23 M-26 20H26"/>','oltc':'<circle r="26"/><path d="M-16 16L16 -16 M-18 -15H18"/>'}[g]
        symbols.append(f'<g class="asset" tabindex="0" role="button" aria-label="Open {escape(a["name"],quote=True)}" data-asset="{escape(a["id"],quote=True)}" transform="translate({x} {y})"><rect x="-100" y="-58" width="200" height="126" rx="10" fill="#EDF3FF" stroke="#C6D3E5"/><g fill="none" stroke="#24466E" stroke-width="3">{symbol}</g><circle cx="72" cy="-37" r="7" fill="{color}"/><text text-anchor="middle" y="63">{escape(a["name"])}</text><title>{escape(a["name"]+" · "+condition+" · data "+a["quality"])}</title></g>')
    state=escape(record['status'])
    return '''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0;background:#F3F6FB;color:#18253B;font:14px system-ui}svg{width:100%;min-width:840px}text{fill:#18253B;font:15px system-ui}.asset{cursor:pointer;outline:none}.asset:hover>rect,.asset:focus>rect{stroke:#0755E9;stroke-width:3}.drawing{overflow:auto;border:1px solid #DCE4EF;border-radius:8px;background:#FFFFFF}p{color:#526176;margin:9px 0}</style></head><body><p>STATUS · STATE. Click an equipment symbol to open its information.</p><div class="drawing"><svg viewBox="0 0 1200 600" aria-label="Electrical single-line diagram">CONTENT</svg></div><p>Dots show equipment condition only. Lines do not indicate energisation. Reference connectivity must be reviewed against the site drawing.</p><script>let count=0;function openAsset(el){window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:setComponentValue',value:{page:'Equipment',id:el.dataset.asset,event:Date.now()+'-'+(++count)}},'*')}document.querySelectorAll('[data-asset]').forEach(el=>{el.addEventListener('click',()=>openAsset(el));el.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();openAsset(el)}})});window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:componentReady',apiVersion:1},'*');window.parent.postMessage({isStreamlitMessage:true,type:'streamlit:setFrameHeight',height:document.documentElement.scrollHeight},'*');</script></body></html>'''.replace('STATE',state).replace('CONTENT',''.join(lines+symbols))
