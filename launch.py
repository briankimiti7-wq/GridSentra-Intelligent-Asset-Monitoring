"""Start the local dashboard and independent collector without first-run prompts."""
import subprocess,sys,os,time,webbrowser,urllib.request
from pathlib import Path
from tecm.config import Config
ROOT=Path(__file__).resolve().parent
if __name__=='__main__':
    os.chdir(ROOT);cfg=Config.load()
    host='127.0.0.1' if cfg.mode=='laptop' else os.getenv('TECM_HOST','127.0.0.1')
    if cfg.mode=='site' and not cfg.users():raise SystemExit('Site mode requires TECM_USERS_FILE before starting. See DEPLOYMENT.md.')
    from tecm.db import Store
    from tecm.service import seed,ORG_NAMES
    for org in ORG_NAMES:seed(Store(cfg,org))
    worker=subprocess.Popen([sys.executable,str(ROOT/'worker.py')],cwd=ROOT,stdin=subprocess.DEVNULL)
    ui=None
    try:
        ui=subprocess.Popen([sys.executable,'-m','streamlit','run','app.py','--server.address',host,'--server.port','8520','--server.headless','true','--browser.gatherUsageStats','false'],cwd=ROOT,stdin=subprocess.DEVNULL)
        url='http://localhost:8520';opener=urllib.request.build_opener(urllib.request.ProxyHandler({}));ready=False
        for _ in range(40):
            if ui.poll() is not None:break
            try:
                if opener.open('http://127.0.0.1:8520/_stcore/health',timeout=1).status==200:ready=True;break
            except (OSError,urllib.error.URLError):pass
            time.sleep(.5)
        if not ready:raise RuntimeError('Dashboard did not start. Check the error above and whether port 8520 is already in use.')
        print('TECM Operations: '+url+' — keep this terminal open.',flush=True)
        if cfg.mode=='laptop' and os.getenv('TECM_OPEN_BROWSER','1')=='1':webbrowser.open(url)
        ui.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in (ui,worker):
            if process is not None and process.poll() is None:
                process.terminate()
                try:process.wait(timeout=10)
                except subprocess.TimeoutExpired:process.kill();process.wait()
