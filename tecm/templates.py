"""Reviewed site names; equipment and readings are explicitly simulated."""
from copy import deepcopy
KET='https://www.ketraco.co.ke/sites/default/files/tenders/TENDER%20DOCUMENT%20FOR%20CLEANING%20SERVICES.pdf'
KPL='https://www.kplc.co.ke/storage/01KD5DBSQQFMG1FX5EV7N27RRE.pdf'
KPL2='https://kplc.co.ke/storage/01JTJ2EHCWC9E435GM68HG483T.pdf'
KEN='https://www.kengen.co.ke/our-business/energy-generation/hydro/'
COAST='https://newsroom.kplc.co.ke/articles/kenya-power-set-to-strengthen-reliability-and-quality-of-electricity-supply-in-kwale-and-kilifi-counties-with-two-new-substations'
TEMPLATES={
 'KENGEN':[(n,c,'Seven Forks / Tana River','Generating-station site',KEN) for n,c in [('Masinga','MAS'),('Kamburu','KAM'),('Gitaru','GIT'),('Kiambere','KIA'),('Kindaruma','KIN')]],
 'KETRACO':[(n,c,loc,'Transmission substation',KET) for n,c,loc in [('Suswa','SUS','Suswa / Rift Valley'),('Isinya','ISI','Isinya / Kajiado'),('Rabai','RAB','Rabai / Coast'),('Garissa','GAR','Garissa / North Eastern'),('Awendo','AWE','Awendo / Western Kenya')]],
 'KPLC':[('Nairobi West','NAW','Nairobi','Distribution substation',KPL2),('Bamburi','BAM','Mombasa / Coast','Distribution substation',COAST),('Mamboleo','MAM','Kisumu / Western Kenya','Distribution substation',KPL),('Elgon View','ELG','Eldoret / North Rift','Distribution substation',KPL),('Kiganjo','KIG','Nyeri / Mt Kenya','Distribution substation',KPL2)]}


def preview(code):
    return [dict(name=n,code=c,location=l,site_type=t,source_url=u,reviewed_on='2026-11-16',include=True) for n,c,l,t,u in TEMPLATES.get(code.upper(),[])]


def validate_sites(sites):
    import re
    selected=[dict(r) for r in sites if r.get('include',True)]
    for r in selected:
        for field in ['name','code','location','site_type','source_url','reviewed_on']:
            value=r.get(field,'')
            if not isinstance(value,str):raise ValueError('Site fields must be text; remove incomplete rows.')
            r[field]=value.strip()
        r['code']=r['code'].upper()
        if not re.fullmatch(r'[A-Z0-9-]{1,30}',r['code']):raise ValueError('Site codes require 1–30 letters, numbers or hyphens.')
        if not r['name'] or not r['location']:raise ValueError('Site names and locations are required.')
    if len({r['code'] for r in selected})!=len(selected):raise ValueError('Site codes must be unique.')
    return selected
