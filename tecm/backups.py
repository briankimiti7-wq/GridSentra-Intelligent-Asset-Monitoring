"""Scheduled per-organisation snapshots and non-destructive SQLite restore drills."""
import hashlib,json,os,sqlite3,subprocess,tempfile,time,zipfile,uuid
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.engine import make_url
from .db import backup_runs,state,get_state,put_state
from .service import log,uid,authorize
DEFAULT_BACKUP={'enabled':True,'interval_hours':24}
def backup_folder(store):return Path(os.getenv('TECM_BACKUP_DIR',str(store.config.data/'backups'))).resolve()/store.org.lower()
def backup_policy(store):
    with store.tx() as c:return json.loads(get_state(c,'backup_policy',json.dumps(DEFAULT_BACKUP)))
def save_backup_policy(store,actor,enabled,interval_hours):
    authorize(actor,store.org,('admin','engineer'))
    if not 1<=int(interval_hours)<=720:raise ValueError('Backup interval must be 1–720 hours')
    body={'enabled':bool(enabled),'interval_hours':int(interval_hours)}
    with store.tx() as c:put_state(c,'backup_policy',json.dumps(body));log(c,actor['name'],'Configure scheduled backups',store.org,json.dumps(body))

def _sqlite_copy(source,destination):
    with sqlite3.connect(str(source)) as a,sqlite3.connect(str(destination)) as b:a.backup(b)

def archive_contents(store,folder):
    files=[]
    root=store.config.data/'files'/store.org.lower()
    if root.exists():
        for file in root.iterdir():
            if file.is_file() and not file.is_symlink():
                target=folder/'files'/store.org.lower()/file.name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(file.read_bytes());files.append(target)
    return files

def _pg_env(store):
    u=make_url(store.config.url(store.org));env={**os.environ,'PGPASSWORD':u.password or ''}
    for key in ('sslmode','sslrootcert','sslcert','sslkey'):
        if key in u.query:env['PG'+key.upper()]=str(u.query[key])
    return u,env

def create_backup(store):
    folder=backup_folder(store);folder.mkdir(parents=True,exist_ok=True);run=uid();name=time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'-'+run[:8]+'.zip';target=folder/name
    with store.tx() as c:c.execute(backup_runs.insert().values(id=run,at=time.time(),status='Running',filename=name,detail='Snapshot in progress'))
    try:
        with tempfile.TemporaryDirectory() as tmp:
            temp=Path(tmp);files=[];backend='postgresql' if store.config.database_url else 'sqlite'
            if backend=='sqlite':
                db=temp/(store.org.lower()+'.sqlite3');_sqlite_copy(store.config.data/db.name,db);files.append(db)
            else:
                u,env=_pg_env(store);db=temp/(store.org.lower()+'.dump')
                command=[os.getenv('TECM_PG_DUMP','pg_dump'),'--format=custom','--no-owner','--no-acl','--host',u.host or 'localhost','--port',str(u.port or 5432),'--username',u.username or '', '--file',str(db),'--dbname',u.database]
                r=subprocess.run(command,env=env,capture_output=True,timeout=600)
                if r.returncode:raise ValueError('pg_dump failed; check PostgreSQL tools and the protected connection settings')
                files.append(db)
            files.extend(archive_contents(store,temp));manifest={'format':2,'organisation':store.org,'backend':backend,'created_utc':time.time(),'files':{str(p.relative_to(temp)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
            with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as z:
                for p in files:z.write(p,str(p.relative_to(temp)))
                z.writestr('manifest.json',json.dumps(manifest,indent=2))
            report=verify_backup(target)
            if backend=='postgresql':
                r=subprocess.run([os.getenv('TECM_PG_RESTORE','pg_restore'),'--list',str(db)],capture_output=True,timeout=60)
                if r.returncode:raise ValueError('pg_restore could not read the dump archive')
                status='Restore drill pending';detail='Checksums and pg_restore archive listing passed. Restore into an isolated PostgreSQL database is still required.'
            else:status='Verified restore';detail=json.dumps(report)
        with store.tx() as c:
            c.execute(backup_runs.update().where(backup_runs.c.id==run).values(status=status,detail=detail));put_state(c,'last_backup_success',time.time());put_state(c,'last_backup_attempt',time.time());log(c,'backup','Scheduled snapshot',store.org,status)
        return {'id':run,'path':str(target),'status':status,'report':report}
    except Exception as exc:
        with store.tx() as c:
            c.execute(backup_runs.update().where(backup_runs.c.id==run).values(status='Failed',detail=type(exc).__name__+': '+str(exc)[:300] if isinstance(exc,ValueError) else type(exc).__name__+'; check backup storage and configured tools'));put_state(c,'last_backup_attempt',time.time())
        raise

def verify_backup(archive,destination=None):
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read('manifest.json'))
        if manifest.get('format')!=2 or manifest.get('organisation') not in ('KENGEN','KETRACO','KPLC') or manifest.get('backend') not in ('sqlite','postgresql'):raise ValueError('Unsupported operations backup')
        expected=manifest['files'];names=z.namelist()
        if set(names)!=set(expected)|{'manifest.json'} or len(names)!=len(set(names)):raise ValueError('Backup contents do not match the manifest')
        org=manifest['organisation'].lower();dbname=org+('.sqlite3' if manifest['backend']=='sqlite' else '.dump')
        if dbname not in expected:raise ValueError('Backup has no organisation database')
        for name,digest in expected.items():
            parts=Path(name).parts
            if '\\' in name or Path(name).is_absolute() or '..' in parts or (name!=dbname and not (len(parts)==3 and parts[:2]==('files',org))):raise ValueError('Unsafe backup path')
            if z.getinfo(name).file_size>2*1024**3:raise ValueError('Backup member exceeds verification size limit')
            if hashlib.sha256(z.read(name)).hexdigest()!=digest:raise ValueError('Backup checksum failed')
        with tempfile.TemporaryDirectory() as temp:
            staging=Path(temp)
            for name in expected:
                p=staging/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(name))
            report={'organisation':manifest['organisation'],'files_checked':len(expected),'backend':manifest['backend']}
            if manifest['backend']=='sqlite':
                with sqlite3.connect(staging/dbname) as c:
                    if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('Restored database integrity failed')
                    rows=c.execute('select id,asset,filename,sha256 from attachments').fetchall()
                    for _,_,filename,digest in rows:
                        if Path(filename).name!=filename or '\\' in filename:raise ValueError('Unsafe attachment reference in restored database')
                        file=staging/'files'/org/filename
                        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=digest:raise ValueError('Restored attachment is missing or damaged')
                    report['assets_restored']=c.execute('select count(*) from assets').fetchone()[0];report['samples_restored']=c.execute('select count(*) from samples').fetchone()[0];report['attachments_restored']=len(rows)
                    if c.execute("select value from state where key='schema'").fetchone()[0]!='2':raise ValueError('Unexpected restored schema')
            if destination is not None:
                dst=Path(destination).resolve()
                if dst.exists():raise ValueError('Restore destination must be a new directory')
                import shutil
                shutil.copytree(staging,dst)
            report['restore_test']='Isolated SQLite restore passed' if manifest['backend']=='sqlite' else 'Checksums passed; PostgreSQL restore drill pending'
            return report

def scheduled_backup_tick(store,now=None):
    now=now or time.time();policy=backup_policy(store)
    if not policy['enabled']:return None
    with store.tx() as c:last=float(get_state(c,'last_backup_success','0'));attempt=float(get_state(c,'last_backup_attempt','0'))
    if now-last>=policy['interval_hours']*3600 and now-attempt>=300:return create_backup(store)
    return None
