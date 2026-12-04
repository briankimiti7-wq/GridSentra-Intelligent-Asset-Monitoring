"""Asset-scoped presentation metadata. Never invent a value for an unmapped tag."""
import base64
from pathlib import Path
from .config import ROOT

EQUIPMENT={
 'transformer':{'label':'Power transformers','facts':[('top_oil','Top-oil'),('winding','Winding'),('fan_rpm','Fan feedback')],'trend':['top_oil','winding'],'operation':'Electromagnetic induction transfers energy between windings; oil and cooling equipment remove heat.'},
 'bushings':{'label':'Bushings','facts':[('bushing_leak','Leakage current'),('bushing_temp','Surface temperature'),('tan_delta','Tan δ')],'trend':['bushing_leak'],'operation':'An insulated conductor passes through the grounded transformer enclosure while the bushing insulation controls the electric field.'},
 'oltc':{'label':'On-load tap changers','facts':[('oltc_temp','Oil temperature'),('oltc_current','Motor current'),('tap_position','Tap position')],'trend':['oltc_temp'],'operation':'A motor drives the selector and diverter sequence to change the transformer ratio under load through a transition path.'},
 'breakers':{'label':'Circuit breakers','facts':[('sf6_density','Gas density'),('sf6_pressure','Gas pressure'),('breaker_position','Position')],'trend':['sf6_density'],'operation':'The operating mechanism separates contacts; the interrupter extinguishes the arc so current can cease at an AC current zero.'},
 'ctvt':{'label':'Current / voltage transformers','facts':[('secondary_i','Secondary current'),('secondary_v','Secondary voltage'),('terminal_temp','Terminal temperature')],'trend':['secondary_i'],'operation':'Instrument transformers provide scaled, isolated current or voltage signals for metering and protection.'},
 'arresters':{'label':'Surge arresters','facts':[('total_leak','Total leakage'),('resistive_leak','Resistive component'),('surge_count','Surge count')],'trend':['total_leak'],'operation':'Metal-oxide elements conduct during an overvoltage to divert surge current toward earth, then return to low leakage.'},
 'relays':{'label':'Protection relays / IEDs','facts':[('self_test','Self-test'),('ied_link','Communication'),('cabinet_temperature','Cabinet temperature')],'trend':['cabinet_temperature'],'operation':'The IED receives CT/VT signals, evaluates its configured protection logic and issues a trip signal to the breaker when required.'},
 'dc':{'label':'Batteries / DC systems','facts':[('string_v','DC bus voltage'),('string_i','String current'),('cell_temp','Cell temperature')],'trend':['string_v'],'operation':'The charger supplies the DC bus and maintains the station battery. The battery supports protection and control loads during charger or AC-supply loss.'},
}

def photo_path(category):
    if category not in EQUIPMENT:raise ValueError('Unknown equipment category')
    return ROOT/'media/equipment'/f'{category}.png'

def photo_data(category):return 'data:image/png;base64,'+base64.b64encode(photo_path(category).read_bytes()).decode()

def select_overview_asset(asset_rows,requested=None):
    if not asset_rows:return None
    if requested:
        match=next((a for a in asset_rows if a['id']==requested),None)
        if match:return match
    return next((a for a in asset_rows if a['category']=='transformer' and a['id'].endswith('-002')),asset_rows[0])

def selected_presentation(asset):
    if not asset:return {'facts':[],'trend':[],'unit':'','legend':[]}
    meta=EQUIPMENT[asset['category']];bycode={p['code']:p for p in asset['points']}
    available=[code for code in meta['trend'] if code in bycode]
    return {'facts':[{'code':code,'label':label} for code,label in meta['facts']],
            'trend':available,'unit':bycode[available[0]]['unit'] if available else '',
            'legend':[{'code':code,'label':bycode[code]['name'],'color':'#0755E9' if i==0 else '#6941C6'} for i,code in enumerate(available)],
            'category_label':meta['label']}
