import logging, time, os
from tecm.config import Config
from tecm.db import Store
from tecm.service import seed, ORG_NAMES
from tecm.collector import tick
from tecm.backups import scheduled_backup_tick

def main():
    cfg=Config.load();cfg.data.mkdir(parents=True,exist_ok=True)
    lock=(cfg.data/'collector.lock').open('a+b')
    try:
        if os.name=='nt':
            import msvcrt
            lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except OSError:
        print('A collector is already running for this data folder.');return
    logging.basicConfig(filename=cfg.data/'collector.log',level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    stores={}
    while True:
        for org in ORG_NAMES:
            try:
                if org not in stores:stores[org]=Store(cfg,org);seed(stores[org])
                tick(stores[org])
                try:scheduled_backup_tick(stores[org])
                except Exception as exc:logging.error('%s backup failed (%s); see Settings backup history.',org,type(exc).__name__)
            except Exception as exc:
                # Do not log connection strings, credentials or raw gateway payloads.
                logging.error('%s collector failed (%s). Check configuration and database availability.',org,type(exc).__name__)
        time.sleep(15)
if __name__=='__main__':main()
