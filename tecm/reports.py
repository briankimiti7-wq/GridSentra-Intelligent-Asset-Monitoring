from io import BytesIO
from datetime import datetime,timezone
from xml.sax.saxutils import escape
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4,landscape
from openpyxl import Workbook

def rows(snapshot):
    return [dict(Equipment=a['name'],Asset_ID=a['id'],Category=a['category'],Condition=a['condition'],Data_quality=a['quality'],Sample_age_s=a['age']) for a in snapshot['assets']]
def xlsx(snapshot,site,source):
    b=BytesIO();w=Workbook();s=w.active;s.title='Equipment condition';s.append(['TECM',site,source,datetime.now(timezone.utc).isoformat()]);rr=rows(snapshot)
    if rr:s.append(list(rr[0]));[s.append([("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for v in r.values()]) for r in rr]
    s.freeze_panes='A3'
    for col,width in zip('ABCDEF',[28,47,20,18,18,20]):s.column_dimensions[col].width=width
    w.save(b);return b.getvalue()
def pdf(snapshot,site,source):
    b=BytesIO();styles=getSampleStyleSheet();doc=SimpleDocTemplate(b,pagesize=landscape(A4),leftMargin=25,rightMargin=25);story=[Paragraph('TECM | Substation condition report',styles['Title']),Paragraph(escape(site+' · '+source+' · '+datetime.now(timezone.utc).isoformat()),styles['Normal']),Spacer(1,14)]
    rr=rows(snapshot);data=[['Equipment','Asset ID','Condition','Data quality','Age (s)']]+[[r['Equipment'],r['Asset_ID'],r['Condition'],r['Data_quality'],str(r['Sample_age_s'] or '—')] for r in rr]
    table=Table(data,repeatRows=1,colWidths=[145,285,90,90,70]);table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#183960')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('FONTSIZE',(0,0),(-1,-1),8),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#eef3f8'),colors.white]),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.append(table);doc.build(story);return b.getvalue()
