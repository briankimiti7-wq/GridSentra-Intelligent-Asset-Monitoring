import argparse, json, sqlite3, zipfile, hashlib, tempfile, shutil
from pathlib import Path
from getpass import getpass
from argon2 import PasswordHasher
from tecm.config import Config
from tecm.db import Store
from tecm.service import seed,ORG_NAMES

def backup(cfg,target):
    if cfg.database_url:raise ValueError('Use PostgreSQL pg_dump for server databases. This command is for SQLite.')
    target=Path(target).resolve()
    if target.exists():raise ValueError('Backup path already exists; choose a new filename')
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp);manifest={}
        for org in ORG_NAMES:
            src=cfg.data/(org.lower()+'.sqlite3')
            if not src.exists():continue
            dst=folder/src.name
            with sqlite3.connect(src) as a,sqlite3.connect(dst) as b:a.backup(b)
            manifest[dst.name]=hashlib.sha256(dst.read_bytes()).hexdigest()
        if not manifest:raise ValueError('No databases found')
        asset_files=cfg.data/'files'
        if asset_files.exists():
            for source in asset_files.glob('*/*'):
                if source.is_file() and not source.is_symlink():
                    relative=source.relative_to(cfg.data);dest=folder/relative;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(source.read_bytes());manifest[str(relative)]=hashlib.sha256(dest.read_bytes()).hexdigest()
        (folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
        with zipfile.ZipFile(target,'x',zipfile.ZIP_DEFLATED) as z:
            for p in folder.rglob('*'):
                if p.is_file():z.write(p,str(p.relative_to(folder)))
    return target

def restore(archive,destination):
    dst=Path(destination).resolve()
    if dst.exists():raise ValueError('Restore requires a new destination directory')
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read('manifest.json'))
        if set(z.namelist())!=set(manifest)|{'manifest.json'}:raise ValueError('Unexpected backup files')
        contents={}
        for name,digest in manifest.items():
            parts=Path(name).parts
            allowed_db=name in {x.lower()+'.sqlite3' for x in ORG_NAMES}
            allowed_file=len(parts)==3 and parts[0]=='files' and parts[1] in {x.lower() for x in ORG_NAMES} and '..' not in parts
            if '\\' in name or not (allowed_db or allowed_file):raise ValueError('Invalid backup member')
            data=z.read(name)
            if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Backup checksum failed')
            contents[name]=data
        dst.mkdir(parents=True)
        try:
            for name,data in contents.items():
                p=dst/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
                if not name.endswith('.sqlite3'):continue
                with sqlite3.connect(p) as c:
                    if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('SQLite integrity check failed')
        except Exception:
            shutil.rmtree(dst);raise
    return dst
if __name__=='__main__':
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='command',required=True)
    s.add_parser('init');s.add_parser('password-hash');b=s.add_parser('backup');b.add_argument('output');r=s.add_parser('restore');r.add_argument('archive');r.add_argument('destination')
    v=s.add_parser('verify-operations-backup');v.add_argument('archive')
    r2=s.add_parser('restore-operations-backup');r2.add_argument('archive');r2.add_argument('destination')
    a=p.parse_args();cfg=Config.load()
    if a.command=='init':
        for org in ORG_NAMES:seed(Store(cfg,org))
        print('Organisation databases initialised')
    elif a.command=='password-hash':print(PasswordHasher().hash(getpass('New password: ')))
    elif a.command=='backup':print(backup(cfg,a.output))
    elif a.command=='restore':print(restore(a.archive,a.destination))
    elif a.command=='verify-operations-backup':
        from tecm.backups import verify_backup
        print(json.dumps(verify_backup(a.archive),indent=2))
    elif a.command=='restore-operations-backup':
        from tecm.backups import verify_backup
        print(json.dumps(verify_backup(a.archive,a.destination),indent=2))
