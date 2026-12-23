import datetime,json,re,urllib.error,urllib.parse,urllib.request
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from .models import AssignmentHistory,AttendanceSummary,AuditLog,Employee,WorkOrder

DEFAULT_PATH='/api/integrations/tera/work-orders'

def normalize_cmms_url(url):
    raw=str(url or '').strip()
    parts=urllib.parse.urlsplit(raw)
    if parts.scheme not in ('http','https') or not parts.netloc:
        raise ValueError('URL endpoint CMMS harus diawali http:// atau https://.')
    path=parts.path if parts.path and parts.path!='/' else DEFAULT_PATH
    return urllib.parse.urlunsplit((parts.scheme,parts.netloc,path.rstrip('/'),parts.query,''))

def parse_iso_date(value):
    if not value: return None
    s=str(value).strip()[:10]
    if not s: return None
    return datetime.date.fromisoformat(s)

def fetch_cmms_page(endpoint_url,token,auth_type='bearer',page=1,limit=200,updated_since=None,timeout=25):
    base=normalize_cmms_url(endpoint_url)
    parts=urllib.parse.urlsplit(base)
    params=dict(urllib.parse.parse_qsl(parts.query))
    params['page']=str(page)
    params['limit']=str(limit)
    if updated_since: params['updated_since']=updated_since
    url=urllib.parse.urlunsplit((parts.scheme,parts.netloc,parts.path,urllib.parse.urlencode(params),''))
    headers={'Accept':'application/json','User-Agent':'TERA/0.1'}
    if auth_type=='x-api-key': headers['X-API-Key']=token
    else: headers['Authorization']=f'Bearer {token}'
    req=urllib.request.Request(url,headers=headers,method='GET')
    try:
        with urllib.request.urlopen(req,timeout=timeout) as resp:
            data=json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        detail=e.read().decode('utf-8',errors='replace')[:300]
        try:
            parsed=json.loads(detail)
            detail=parsed.get('error') or parsed.get('detail') or detail
        except Exception:
            pass
        raise RuntimeError(f'CMMS HTTP {e.code}: {detail}')
    except urllib.error.URLError as e:
        raise RuntimeError(f'Gagal terhubung ke CMMS: {e.reason}')
    if not isinstance(data,dict) or not isinstance(data.get('items'),list):
        raise RuntimeError('Format response CMMS tidak sesuai (harus berupa JSON dengan daftar items).')
    return data

def test_cmms_connection(endpoint_url,token,auth_type='bearer'):
    data=fetch_cmms_page(endpoint_url,token,auth_type=auth_type,page=1,limit=1,timeout=15)
    return {
        'ok':True,
        'source_system':str(data.get('source_system') or 'CMMS'),
        'total':int(data.get('total',len(data['items']))),
        'sample_count':len(data['items']),
    }

def sync_cmms_workorders(cfg,actor=None,full_sync=False):
    if not cfg.endpoint_url or not cfg.api_token.strip():
        raise ValueError('Endpoint URL dan token CMMS wajib diisi sebelum sinkronisasi.')
    if not cfg.enabled:
        raise ValueError('Sinkronisasi API CMMS sedang dinonaktifkan.')
    sync_started=timezone.now()
    updated_since=None
    if not full_sync and cfg.last_sync_at:
        updated_since=cfg.last_sync_at.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    created=updated=skipped=fetched=0
    errors=[]
    page=1
    limit=200
    while page<=50:
        data=fetch_cmms_page(cfg.endpoint_url,cfg.api_token.strip(),auth_type=cfg.auth_type,page=page,limit=limit,updated_since=updated_since)
        items=data['items']
        source_default=str(data.get('source_system') or cfg.source_system or 'CMMS').strip()[:80] or 'CMMS'
        if not items: break
        fetched+=len(items)
        with transaction.atomic():
            for idx,item in enumerate(items,1):
                ext_id=str(item.get('external_id') or '').strip()[:100]
                nrp=str(item.get('nrp') or item.get('nik') or '').strip()
                raw_nrps=[]
                if nrp: raw_nrps.append(nrp)
                if isinstance(item.get('nrps'),list):
                    for x in item['nrps']:
                        s=str(x or '').strip()
                        if s and s not in raw_nrps: raw_nrps.append(s)
                title=str(item.get('title') or '').strip()[:250] or str(item.get('asset') or '').strip()[:250] or ext_id
                status_val=str(item.get('status') or '').strip()[:60]
                if not ext_id or not raw_nrps or not status_val:
                    skipped+=1
                    if len(errors)<20: errors.append(f'Hal {page} #{idx}: field wajib (external_id/nrp/status) kosong.')
                    continue
                emp_map={e.nik:e for e in Employee.objects.filter(nik__in=raw_nrps,active=True)}
                matched_emps=[emp_map[code] for code in raw_nrps if code in emp_map]
                if not matched_emps:
                    skipped+=1
                    if len(errors)<20: errors.append(f'{ext_id}: NRP/NIK "{", ".join(raw_nrps)}" tidak ditemukan atau tidak aktif di TERA.')
                    continue
                emp=emp_map.get(nrp) or matched_emps[0]
                site=str(item.get('site') or '').strip()[:150]
                if cfg.strict_site:
                    if site and site!=emp.site:
                        skipped+=1
                        if len(errors)<20: errors.append(f'{ext_id}: lokasi "{site}" berbeda dengan penugasan "{emp.site}".')
                        continue
                    site=site or emp.site
                else:
                    site=site or emp.site
                try:
                    due_date=parse_iso_date(item.get('due_date'))
                    accepted_date=parse_iso_date(item.get('accepted_date'))
                except ValueError:
                    skipped+=1
                    if len(errors)<20: errors.append(f'{ext_id}: format tanggal tidak valid.')
                    continue
                source_sys=str(item.get('source_system') or source_default).strip()[:80] or source_default
                defaults={
                    'employee':emp,
                    'site':site,
                    'asset':str(item.get('asset') or '').strip()[:150],
                    'title':title,
                    'status':status_val,
                    'due_date':due_date,
                    'accepted_date':accepted_date,
                }
                wo,is_new=WorkOrder.objects.update_or_create(source_system=source_sys,external_id=ext_id,defaults=defaults)
                wo.employees.set(matched_emps)
                created+=int(is_new)
                updated+=int(not is_new)
        total=int(data.get('total') or 0)
        if len(items)<limit or (total and page*limit>=total):
            break
        page+=1
    cfg.last_sync_at=sync_started
    cfg.last_sync_status=f'Ditarik {fetched}: +{created} baru, {updated} diperbarui, {skipped} dilewati.'
    cfg.save(update_fields=['last_sync_at','last_sync_status'])
    AuditLog.objects.create(actor=actor,action='cmms.api_sync',object_type='WorkOrder',detail={'fetched':fetched,'created':created,'updated':updated,'skipped':skipped,'full_sync':full_sync})
    return {
        'fetched':fetched,
        'created':created,
        'updated':updated,
        'skipped':skipped,
        'errors':errors,
        'last_sync_at':cfg.last_sync_at,
        'note':'Sinkronisasi idempoten berdasarkan source_system dan external_id; tidak mengubah kompetensi.',
    }

def derive_employees_url(cfg):
    explicit=str(cfg.employees_endpoint_url or '').strip()
    if explicit: return explicit
    wo_url=str(cfg.endpoint_url or '').strip()
    if not wo_url: return ''
    parts=urllib.parse.urlsplit(wo_url)
    path=parts.path.rstrip('/')
    if path.endswith('/work-orders'):
        path=path[:-len('/work-orders')]+'/employees'
    else:
        path='/api/integrations/tera/employees'
    return urllib.parse.urlunsplit((parts.scheme,parts.netloc,path,'',''))

def unique_username(nrp):
    base=re.sub(r'[^a-zA-Z0-9._-]','_',nrp).strip('_') or 'emp'
    candidate=base[:150]
    if not User.objects.filter(username=candidate).exists(): return candidate
    i=1
    while User.objects.filter(username=f'{base[:140]}_{i}').exists(): i+=1
    return f'{base[:140]}_{i}'

def _extract_site(item):
    raw=item.get('site') or item.get('site_name') or item.get('lokasi') or item.get('location') or ''
    if isinstance(raw,dict):
        raw=raw.get('name') or raw.get('site') or raw.get('title') or ''
    return str(raw or '').strip()[:150]

def _fetch_wo_sites_by_nrp(cfg):
    if not cfg.endpoint_url:
        return {}
    counts={}
    latest={}
    page=1
    limit=200
    while page<=50:
        data=fetch_cmms_page(cfg.endpoint_url,cfg.api_token.strip(),auth_type=cfg.auth_type,page=page,limit=limit)
        items=data['items']
        if not items: break
        for item in items:
            site=_extract_site(item)
            if not site: continue
            updated_at=str(item.get('updated_at') or item.get('due_date') or '')
            raw_nrps=[]
            nrp=str(item.get('nrp') or item.get('nik') or '').strip()[:40]
            if nrp: raw_nrps.append(nrp)
            if isinstance(item.get('nrps'),list):
                for x in item['nrps']:
                    s=str(x or '').strip()[:40]
                    if s and s not in raw_nrps: raw_nrps.append(s)
            for code in raw_nrps:
                counts.setdefault(code,{})
                counts[code][site]=counts[code].get(site,0)+1
                prev_ts,_=latest.get(code,('',''))
                if updated_at>=prev_ts:
                    latest[code]=(updated_at,site)
        total=int(data.get('total') or 0)
        if len(items)<limit or (total and page*limit>=total):
            break
        page+=1
    result={}
    for code,site_counts in counts.items():
        _,latest_site=latest.get(code,('',''))
        result[code]=max(site_counts.items(),key=lambda kv:(kv[1],kv[0]==latest_site))[0]
    return result

def sync_cmms_employees(cfg,actor=None):
    emp_url=derive_employees_url(cfg)
    if not emp_url or not cfg.api_token.strip():
        raise ValueError('Endpoint karyawan CMMS dan token CMMS wajib diisi.')
    if not cfg.enabled:
        raise ValueError('Sinkronisasi API CMMS sedang dinonaktifkan.')
    created=updated=skipped=fetched=0
    errors=[]
    all_items=[]
    page=1
    limit=200
    while page<=50:
        data=fetch_cmms_page(emp_url,cfg.api_token.strip(),auth_type=cfg.auth_type,page=page,limit=limit)
        items=data['items']
        if not items: break
        all_items.append((page,items))
        fetched+=len(items)
        total=int(data.get('total') or 0)
        if len(items)<limit or (total and page*limit>=total):
            break
        page+=1
    wo_sites_by_nrp=None
    for page,items in all_items:
        with transaction.atomic():
            for idx,item in enumerate(items,1):
                nrp=str(item.get('nrp') or item.get('nik') or '').strip()[:40]
                nama=str(item.get('nama') or item.get('name') or '').strip()[:150]
                if not nrp or not nama:
                    skipped+=1
                    if len(errors)<20: errors.append(f'Hal {page} #{idx}: nrp dan nama wajib diisi.')
                    continue
                site=_extract_site(item)
                if not site:
                    if wo_sites_by_nrp is None:
                        try:
                            wo_sites_by_nrp=_fetch_wo_sites_by_nrp(cfg)
                        except Exception:
                            wo_sites_by_nrp={}
                    site=wo_sites_by_nrp.get(nrp,'')
                pos=str(item.get('jabatan') or item.get('position') or '').strip()[:100]
                active=bool(item.get('active',True))
                existing=Employee.objects.select_related('user').filter(nik=nrp).first()
                if existing:
                    old={k:getattr(existing,k) for k in ['position','site','field','manager_id']}
                    existing.name=nama
                    if site: existing.site=site
                    if pos: existing.position=pos
                    existing.active=active
                    existing.save()
                    if existing.user.is_active!=active:
                        existing.user.is_active=active
                        existing.user.save(update_fields=['is_active'])
                    if any(old[k]!=getattr(existing,k) for k in old):
                        AssignmentHistory.objects.create(employee=existing,data={'before':old,'after':{k:getattr(existing,k) for k in old}},changed_by=actor)
                    updated+=1
                else:
                    u=User(username=unique_username(nrp),is_active=active)
                    u.set_unusable_password()
                    u.save()
                    Employee.objects.create(user=u,nik=nrp,name=nama,position=pos or 'Teknisi',field='HVAC',site=site or 'Gedung A',role='employee',active=active)
                    created+=1
    AuditLog.objects.create(actor=actor,action='cmms.employees_sync',object_type='Employee',detail={'fetched':fetched,'created':created,'updated':updated,'skipped':skipped})
    return {'fetched':fetched,'created':created,'updated':updated,'skipped':skipped,'errors':errors,'endpoint_url':emp_url}

DEFAULT_ATTENDANCE_PATH='/api/integrations/tera/attendance'

def normalize_attendance_url(url):
    raw=str(url or '').strip()
    parts=urllib.parse.urlsplit(raw)
    if parts.scheme not in ('http','https') or not parts.netloc:
        raise ValueError('URL endpoint API Absensi harus diawali http:// atau https://.')
    path=parts.path if parts.path and parts.path!='/' else DEFAULT_ATTENDANCE_PATH
    return urllib.parse.urlunsplit((parts.scheme,parts.netloc,path.rstrip('/'),parts.query,''))

def fetch_attendance_page(endpoint_url,token,auth_type='bearer',page=1,limit=200,period=None,timeout=25):
    base=normalize_attendance_url(endpoint_url)
    parts=urllib.parse.urlsplit(base)
    params=dict(urllib.parse.parse_qsl(parts.query))
    params['page']=str(page)
    params['limit']=str(limit)
    if period and period!='all': params['period']=str(period)
    url=urllib.parse.urlunsplit((parts.scheme,parts.netloc,parts.path,urllib.parse.urlencode(params),''))
    headers={'Accept':'application/json','User-Agent':'TERA/0.1'}
    if auth_type=='x-api-key': headers['X-API-Key']=token
    else: headers['Authorization']=f'Bearer {token}'
    req=urllib.request.Request(url,headers=headers,method='GET')
    try:
        with urllib.request.urlopen(req,timeout=timeout) as resp:
            data=json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        detail=e.read().decode('utf-8',errors='replace')[:300]
        try:
            parsed=json.loads(detail)
            detail=parsed.get('error') or parsed.get('detail') or detail
        except Exception:
            pass
        raise RuntimeError(f'API Absensi HTTP {e.code}: {detail}')
    except urllib.error.URLError as e:
        raise RuntimeError(f'Gagal terhubung ke API Absensi: {e.reason}')
    if not isinstance(data,dict) or not isinstance(data.get('items'),list):
        raise RuntimeError('Format response API Absensi tidak sesuai (harus berupa JSON dengan daftar items).')
    return data

def test_attendance_connection(endpoint_url,token,auth_type='bearer',period=None):
    data=fetch_attendance_page(endpoint_url,token,auth_type=auth_type,page=1,limit=1,period=period,timeout=15)
    return {
        'ok':True,
        'source_system':str(data.get('source_system') or 'CMMS Absensi'),
        'total':int(data.get('total',len(data['items']))),
        'sample_count':len(data['items']),
    }

def _int_field(item,*keys,default=0):
    for k in keys:
        if k in item and item[k] is not None and item[k]!='':
            return int(item[k])
    return default

def sync_attendance_api(cfg,period=None,actor=None):
    if not cfg.endpoint_url or not cfg.api_token.strip():
        raise ValueError('Endpoint URL dan token API Absensi wajib diisi sebelum sinkronisasi.')
    if not cfg.enabled:
        raise ValueError('Sinkronisasi API Absensi sedang dinonaktifkan.')
    sync_started=timezone.now()
    req_period=str(period or '').strip()
    if req_period=='all': req_period=''
    if req_period and not re.match(r'^\d{4}-(0[1-9]|1[0-2])$',req_period):
        raise ValueError('Format periode harus YYYY-MM.')
    created=updated=skipped=fetched=0
    errors=[]
    page=1
    limit=200
    while page<=50:
        data=fetch_attendance_page(cfg.endpoint_url,cfg.api_token.strip(),auth_type=cfg.auth_type,page=page,limit=limit,period=req_period or None)
        items=data['items']
        source_default=str(data.get('source_system') or cfg.source_system or 'API Absensi').strip()[:80] or 'API Absensi'
        if not items: break
        fetched+=len(items)
        with transaction.atomic():
            for idx,item in enumerate(items,1):
                nrp=str(item.get('nrp') or item.get('nik') or '').strip()[:40]
                item_period=str(item.get('period') or req_period or '').strip()
                if not nrp or not re.match(r'^\d{4}-(0[1-9]|1[0-2])$',item_period):
                    skipped+=1
                    if len(errors)<20: errors.append(f'Hal {page} #{idx}: nrp/nik atau period (YYYY-MM) tidak valid.')
                    continue
                emp=Employee.objects.filter(nik=nrp).first()
                if not emp:
                    skipped+=1
                    if len(errors)<20: errors.append(f'{nrp} ({item_period}): NIK/NRP tidak ditemukan di TERA.')
                    continue
                try:
                    working=_int_field(item,'working_days','hari_kerja',default=0)
                    present=_int_field(item,'present_days','hadir',default=0)
                    late=_int_field(item,'late_days','terlambat','telat',default=0)
                    leave=_int_field(item,'leave_days','izin','cuti',default=0)
                    sick=_int_field(item,'sick_days','sakit',default=0)
                    absent=_int_field(item,'absent_days','alpha',default=0)
                except (TypeError,ValueError):
                    skipped+=1
                    if len(errors)<20: errors.append(f'{nrp} ({item_period}): nilai hari absensi harus bilangan bulat.')
                    continue
                if working<=0 or present<0 or present>working or late<0 or late>present or min(leave,sick,absent)<0:
                    skipped+=1
                    if len(errors)<20: errors.append(f'{nrp} ({item_period}): angka absensi tidak valid (hadir {present}/{working}, telat {late}).')
                    continue
                notes=str(item.get('notes') or item.get('catatan') or '').strip()[:500]
                _,is_new=AttendanceSummary.objects.update_or_create(
                    employee=emp,period=item_period,
                    defaults={
                        'working_days':working,'present_days':present,'late_days':late,
                        'leave_days':leave,'sick_days':sick,'absent_days':absent,
                        'source':source_default,'notes':notes,'updated_by':actor,
                    }
                )
                created+=int(is_new); updated+=int(not is_new)
        total=int(data.get('total') or 0)
        if len(items)<limit or (total and page*limit>=total):
            break
        page+=1
    cfg.last_sync_at=sync_started
    cfg.last_sync_status=f'Ditarik {fetched}: +{created} baru, {updated} diperbarui, {skipped} dilewati.'
    cfg.save(update_fields=['last_sync_at','last_sync_status'])
    AuditLog.objects.create(actor=actor,action='attendance.api_sync',object_type='AttendanceSummary',detail={'fetched':fetched,'created':created,'updated':updated,'skipped':skipped,'period':req_period or 'all'})
    return {'fetched':fetched,'created':created,'updated':updated,'skipped':skipped,'errors':errors,'last_sync_at':cfg.last_sync_at,'period':req_period or 'all'}
