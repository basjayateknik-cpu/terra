#!/usr/bin/env python3
"""Menjalankan instalasi lokal yang sudah disiapkan. Hentikan dengan Ctrl+C."""
import os,pathlib,subprocess,sys,signal
root=pathlib.Path(__file__).resolve().parent
python=root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
if not python.exists(): sys.exit('Siapkan virtual environment dan dependensi sesuai README.md terlebih dahulu.')
if not (root/'.env').exists(): subprocess.check_call([sys.executable,'setup_tera.py'],cwd=root)
env={}
for line in (root/'.env').read_text().splitlines():
    if line and not line.startswith('#') and '=' in line:
        k,v=line.split('=',1);env[k]=v
runtime={**os.environ,**env}
subprocess.check_call([str(python),'manage.py','migrate','--noinput'],cwd=root/'backend',env=runtime)
subprocess.check_call([str(python),'manage.py','seed_demo','--no-demo','--password',env['SEED_PASSWORD']],cwd=root/'backend',env=runtime)
children=[]
try:
    children.append(subprocess.Popen([str(python),'manage.py','runserver','127.0.0.1:8000','--noreload'],cwd=root/'backend',env=runtime))
    npm_command=['cmd','/c','npm','run','dev'] if os.name=='nt' else ['npm','run','dev']
    children.append(subprocess.Popen(npm_command,cwd=root/'frontend',env=runtime))
    print('\nBuka http://localhost:3000. Tekan Ctrl+C untuk menghentikan TERA.\n',flush=True)
    children[-1].wait()
except KeyboardInterrupt: pass
finally:
    for p in children: p.terminate()
    for p in children:
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill()
