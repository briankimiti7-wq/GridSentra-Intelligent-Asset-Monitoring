"""Validated, organisation-scoped equipment documents and QR identification."""
from pathlib import Path
import hashlib,io,json,re,time,uuid
from PIL import Image,UnidentifiedImageError
from sqlalchemy import select
from .db import attachments,assets,audit
from .service import authorize,log,uid
MAX_BYTES=15*1024*1024
KINDS=('Asset photo','Nameplate scan','Manual','Drawing','Calibration certificate')
def file_root(store):return store.config.data/'files'/store.org.lower()
def upload_asset_file(store,actor,asset_id,kind,name,data):
    authorize(actor,store.org,('admin','engineer','technician'))
    if kind not in KINDS:raise ValueError('Choose a document category')
    if not isinstance(data,bytes) or not data or len(data)>MAX_BYTES:raise ValueError('Upload a non-empty file up to 15 MB')
    clean=Path(name.replace('\\','/')).name
    if len(clean)>180:raise ValueError('Filename is too long')
    ext=Path(clean).suffix.lower()
    if ext not in ('.png','.jpg','.jpeg','.pdf'):raise ValueError('Only PNG, JPEG and PDF are accepted')
    if kind=='Asset photo' and ext=='.pdf':raise ValueError('An asset photo must be PNG or JPEG')
    if ext=='.pdf':
        if not data.startswith(b'%PDF-'):raise ValueError('Invalid PDF header')
    else:
        try:
            with Image.open(io.BytesIO(data)) as im:
                if im.format not in ('PNG','JPEG') or im.width*im.height>32_000_000:raise ValueError('Use a PNG/JPEG image up to 32 megapixels')
                im.verify()
        except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as exc:raise ValueError('Image validation failed') from exc
    digest=hashlib.sha256(data).hexdigest();filename=uid()+ext;folder=file_root(store);folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    target=folder/filename
    with store.tx() as c:
        if not c.execute(select(assets.c.id).where(assets.c.id==asset_id)).first():raise ValueError('Asset is outside this organisation')
        previous=c.execute(select(attachments.c.id).where(attachments.c.asset==asset_id,attachments.c.kind==kind,attachments.c.sha256==digest)).scalar()
        if previous:return previous
        target.write_bytes(data)
        target.chmod(0o600)
        try:
            identifier=uid();c.execute(attachments.insert().values(id=identifier,asset=asset_id,kind=kind,name=clean,filename=filename,sha256=digest,size=len(data),uploaded=time.time(),actor=actor['name']))
            log(c,actor['name'],'Upload '+kind,asset_id,clean)
        except Exception:
            target.unlink(missing_ok=True);raise
    return identifier

def read_attachment(store,identifier):
    rows=store.rows(attachments,attachments.c.id==identifier)
    if not rows:raise ValueError('Document was not found in this organisation')
    row=rows[0];filename=row['filename']
    if Path(filename).name!=filename:raise ValueError('Invalid document reference')
    path=file_root(store)/filename
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=row['sha256']:raise ValueError('Document checksum failed')
    return row,data

def actual_photo(store,asset_id):
    with store.engine.connect() as c:
        row=c.execute(select(attachments).where(attachments.c.asset==asset_id,attachments.c.kind=='Asset photo').order_by(attachments.c.uploaded.desc()).limit(1)).mappings().first()
    if not row:return None
    return read_attachment(store,row['id'])

def qr_payload(org,asset_id,base_url=''):
    from urllib.parse import urlencode,urlsplit
    params=urlencode({'org':org,'asset':asset_id})
    if not base_url:return 'TECM:'+org+':'+asset_id
    url=urlsplit(base_url)
    if url.scheme not in ('http','https') or not url.netloc or url.query or url.fragment or url.username:raise ValueError('QR base URL must be an http(s) address without credentials, query or fragment')
    return base_url.rstrip('/')+'/?'+params

def qr_png(org,asset_id,base_url=''):
    import qrcode
    qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,box_size=8,border=4)
    qr.add_data(qr_payload(org,asset_id,base_url));qr.make(fit=True);out=io.BytesIO();qr.make_image(fill_color='black',back_color='white').save(out,format='PNG');return out.getvalue()
