from dataclasses import dataclass
from pathlib import Path
import json, os
from dotenv import load_dotenv
ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/'.env', override=False)
@dataclass(frozen=True)
class Config:
    data: Path
    mode: str='laptop'
    source: str='demo'
    database_url: str=''
    stale_seconds: int=90
    @classmethod
    def load(cls):
        c=cls(Path(os.getenv('TECM_DATA_DIR',str(ROOT/'data'))).resolve(), os.getenv('TECM_MODE','laptop'), os.getenv('TECM_SOURCE','demo'),os.getenv('TECM_DATABASE_URL',''),int(os.getenv('TECM_STALE_SECONDS','90')))
        if c.mode not in ('laptop','site') or c.source not in ('demo','jsonl'):raise ValueError('Invalid TECM_MODE or TECM_SOURCE')
        if c.mode=='site' and c.source=='demo':raise ValueError('Site mode requires TECM_SOURCE=jsonl; no generated readings are permitted.')
        if c.stale_seconds<10:raise ValueError('Stale interval must be at least 10 seconds')
        return c
    def url(self,org):
        if org not in ('KENGEN','KETRACO','KPLC'):raise ValueError('Unknown organisation')
        if self.database_url:
            if '{organisation}' not in self.database_url:raise ValueError('TECM_DATABASE_URL must contain {organisation} to isolate organisation databases')
            if not self.database_url.startswith('postgresql+psycopg://'):raise ValueError('Use postgresql+psycopg:// for a server database')
            return self.database_url.replace('{organisation}',org.lower())
        self.data.mkdir(parents=True,exist_ok=True)
        return 'sqlite:///'+str(self.data/(org.lower()+'.sqlite3'))
    def users(self):
        path=os.getenv('TECM_USERS_FILE','')
        return json.loads(Path(path).read_text()) if path else {}
