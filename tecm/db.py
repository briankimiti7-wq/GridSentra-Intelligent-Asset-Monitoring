from contextlib import contextmanager
from sqlalchemy import create_engine, MetaData, Table, Column, String, Float, Integer, Text, ForeignKey, UniqueConstraint, Index, event, select, inspect
from sqlalchemy.pool import NullPool
metadata=MetaData()
sites=Table('sites',metadata,Column('id',String(30),primary_key=True),Column('name',String(100),nullable=False))
assets=Table('assets',metadata,Column('id',String(100),primary_key=True),Column('site',ForeignKey('sites.id'),nullable=False),Column('name',String(140),nullable=False),Column('category',String(30),nullable=False),Column('passport',Text,nullable=False,default='{}'))
points=Table('points',metadata,Column('id',String(160),primary_key=True),Column('asset',ForeignKey('assets.id'),nullable=False),Column('code',String(50),nullable=False),Column('name',String(100)),Column('kind',String(1)),Column('unit',String(30)),Column('baseline',String(100)),Column('observed',Float),Column('value',String(100)),Column('quality',String(20)),Column('source',String(40)),Column('note',Text),UniqueConstraint('asset','code'))
samples=Table('samples',metadata,Column('id',String(180),primary_key=True),Column('point',ForeignKey('points.id'),nullable=False),Column('observed',Float,nullable=False),Column('value',String(100),nullable=False),Column('quality',String(20),nullable=False),Column('source',String(40),nullable=False))
alerts=Table('alerts',metadata,Column('id',String(100),primary_key=True),Column('asset',ForeignKey('assets.id'),nullable=False),Column('rule',String(80),nullable=False),Column('severity',String(20),nullable=False),Column('title',String(160)),Column('status',String(30),nullable=False),Column('owner',String(100)),Column('opened',Float),Column('acknowledged',Float),Column('finding',Text),Column('recovery_since',Float),Column('resolved',Float),Column('snapshot',Text))
workorders=Table('workorders',metadata,Column('id',String(100),primary_key=True),Column('asset',ForeignKey('assets.id')),Column('title',String(160)),Column('owner',String(100)),Column('due',String(30)),Column('status',String(30)),Column('finding',Text))
audit=Table('audit',metadata,Column('id',String(100),primary_key=True),Column('at',Float),Column('actor',String(100)),Column('action',String(80)),Column('target',String(160)),Column('detail',Text))
state=Table('state',metadata,Column('key',String(180),primary_key=True),Column('value',Text,nullable=False))
attachments=Table('attachments',metadata,Column('id',String(100),primary_key=True),Column('asset',ForeignKey('assets.id'),nullable=False),Column('kind',String(30)),Column('name',String(180)),Column('filename',String(160)),Column('sha256',String(64)),Column('size',Integer),Column('uploaded',Float),Column('actor',String(100)))
asset_limits=Table('asset_limits',metadata,Column('id',String(100),primary_key=True),Column('point',ForeignKey('points.id'),nullable=False),Column('direction',String(10)),Column('warning',Float),Column('critical',Float),Column('recovery',Float),Column('persistence',Integer),Column('status',String(20)),Column('version',Integer),Column('reason',Text),Column('created_by',String(100)),Column('approved_by',String(100)),Column('approved_at',Float))
calibrations=Table('calibrations',metadata,Column('point',ForeignKey('points.id'),primary_key=True),Column('due',String(10)),Column('responsible',String(100)),Column('last_done',String(10)),Column('certificate',String(180)),Column('note',Text))
diagrams=Table('diagrams',metadata,Column('site',ForeignKey('sites.id'),primary_key=True),Column('body',Text),Column('status',String(20)),Column('approved_by',String(100)),Column('approved_at',Float))
escalation_policies=Table('escalation_policies',metadata,Column('site',ForeignKey('sites.id'),primary_key=True),Column('body',Text))
escalations=Table('escalations',metadata,Column('id',String(100),primary_key=True),Column('alert',ForeignKey('alerts.id')),Column('level',Integer),Column('recipient',String(100)),Column('deadline',Float),Column('created',Float),Column('state',String(30)),UniqueConstraint('alert','level'))
backup_runs=Table('backup_runs',metadata,Column('id',String(100),primary_key=True),Column('at',Float),Column('status',String(40)),Column('filename',String(180)),Column('detail',Text))
Index('uq_approved_limit_point',asset_limits.c.point,unique=True,sqlite_where=asset_limits.c.status=='Approved',postgresql_where=asset_limits.c.status=='Approved')
Index('ix_samples_point_observed',samples.c.point,samples.c.observed)
Index('ix_assets_site',assets.c.site)
Index('ix_points_asset',points.c.asset)
Index('ix_alerts_asset_status',alerts.c.asset,alerts.c.status)
class Store:
    def __init__(self,config,org):
        self.config,self.org=config,org
        url=config.url(org)
        kwargs={'pool_pre_ping':True}
        if url.startswith('sqlite:'):kwargs.update(connect_args={'timeout':30,'check_same_thread':False},poolclass=NullPool)
        self.engine=create_engine(url,**kwargs)
        if self.engine.dialect.name=='sqlite':
            @event.listens_for(self.engine,'connect')
            def setup(dbapi,record):
                dbapi.execute('PRAGMA foreign_keys=ON'); dbapi.execute('PRAGMA journal_mode=WAL');dbapi.execute('PRAGMA busy_timeout=30000')
        existing=inspect(self.engine).has_table('state')
        with self.engine.connect() as c:v=c.execute(select(state.c.value).where(state.c.key=='schema')).scalar() if existing else None
        if v and v not in ('1','2'):raise ValueError('Database schema requires the matching application version.')
        if v=='1' and self.engine.dialect.name=='sqlite':
            import sqlite3,time
            folder=config.data/'schema_backups';folder.mkdir(parents=True,exist_ok=True)
            path=folder/(org.lower()+'-before-v2-'+str(time.time_ns())+'.sqlite3')
            with sqlite3.connect(self.engine.url.database) as source,sqlite3.connect(path) as target:source.backup(target)
        # Version 2 adds tables only. No existing columns or records are rewritten.
        metadata.create_all(self.engine)
        with self.engine.begin() as c:
            if v=='1':
                c.execute(state.update().where(state.c.key=='schema').values(value='2'))
                c.execute(state.insert().values(key='upgrade_1_to_2',value='Additive asset files, rules, calibration, topology, escalation and backup tables')) if not c.execute(select(state.c.key).where(state.c.key=='upgrade_1_to_2')).first() else None
            elif not v:c.execute(state.insert().values(key='schema',value='2'))
    @contextmanager
    def tx(self):
        with self.engine.begin() as c:yield c
    def rows(self,table,*conditions):
        with self.engine.connect() as c:return [dict(x) for x in c.execute(select(table).where(*conditions)).mappings()]

def put_state(c,key,value):
    if c.execute(select(state.c.key).where(state.c.key==key)).first():c.execute(state.update().where(state.c.key==key).values(value=str(value)))
    else:c.execute(state.insert().values(key=key,value=str(value)))
def get_state(c,key,default=None):
    x=c.execute(select(state.c.value).where(state.c.key==key)).scalar()
    return default if x is None else x
