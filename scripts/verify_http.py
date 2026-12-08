"""Uji integrasi frontend-proxy-backend dengan server sementara dalam satu proses kerja."""
import subprocess,pathlib,os,time,urllib.request,urllib.error,http.cookiejar,json,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
PYTHON=ROOT/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
env={**os.environ,'NEXT_TELEMETRY_DISABLED':'1'}
for line in (ROOT/'.env').read_text().splitlines():
    if line and not line.startswith('#') and '=' in line:
        k,v=line.split('=',1);env[k]=v
logs=[];children=[]
def start(args,cwd,name):
    f=open(ROOT.parent/('tera_qa_'+name+'.log'),'w');logs.append(f)
    children.append(subprocess.Popen(args,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT))
try:
    start([str(PYTHON),'manage.py','runserver','127.0.0.1:8000','--noreload'],ROOT/'backend','backend')
    start(['node','node_modules/next/dist/bin/next','start','--hostname','127.0.0.1','--port','3000'],ROOT/'frontend','frontend')
    jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(jar))
    origin='http://127.0.0.1:3000'
    def request(path,data=None):
        headers={'Content-Type':'application/json','Origin':origin,'Referer':origin+'/'}
        if data is not None: headers['X-CSRFToken']=next((c.value for c in jar if c.name=='csrftoken'),'')
        req=urllib.request.Request(origin+path,headers=headers,data=json.dumps(data).encode() if data is not None else None)
        with opener.open(req,timeout=20) as response:
            body=response.read()
            return response.status,json.loads(body) if 'json' in response.headers.get('Content-Type','') else body
    for i in range(40):
        try:
            status,html=request('/');assert status==200
            status,_=request('/api/auth/csrf/');assert status==200;break
        except Exception:
            if i==39:raise
            time.sleep(.25)
    status,_=request('/api/auth/csrf/');assert status==200
    status,me=request('/api/auth/login/',{'username':'karyawan','password':env['SEED_PASSWORD']});assert me['role']=='employee'
    status,dash=request('/api/dashboard/');assert not dash['manager_view']
    status,employees=request('/api/employees/');assert len(employees)==1
    status,courses=request('/api/courses/');assert len(courses)>=3 and 'answer' not in courses[0]['quiz_questions'][0]
    status,_=request('/api/auth/logout/',{});assert status==200
    request('/api/auth/csrf/')
    status,me=request('/api/auth/login/',{'username':'admin','password':env['SEED_PASSWORD']});assert me['role']=='admin'
    status,dash=request('/api/dashboard/');assert dash['manager_view']
    status,competencies=request('/api/competencies/');assert len(competencies)>=43
    status,materials=request('/api/materials/');assert len(materials)>=53
    print(json.dumps({'frontend_http':200,'csrf_login_logout':'passed','employee_scope':'passed','admin_dashboard':'passed','competencies':len(competencies),'candidate_materials':len(materials),'result':'PASS'},indent=2))
finally:
    for p in children:p.terminate()
    for p in children:
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill()
    for f in logs:f.close()
