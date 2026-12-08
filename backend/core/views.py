import csv,io,json,datetime
from django.contrib.auth import authenticate,login,logout,update_session_auth_hash
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse,FileResponse,HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie,csrf_protect
from django.views.decorators.http import require_POST,require_GET
from rest_framework import viewsets,status
from rest_framework.decorators import action,api_view
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError,PermissionDenied
from .models import *
from .serializers import *
from .permissions import *
from .tasks import analyze_material,call_sumopod
from .cmms import derive_employees_url,sync_cmms_employees,sync_cmms_workorders,test_cmms_connection

@ensure_csrf_cookie
@require_GET
def csrf(request): return JsonResponse({'ok':True})

@require_POST
@csrf_protect
def login_view(request):
    ip=request.META.get('REMOTE_ADDR','unknown');key='login:'+ip
    if cache.get(key,0)>=15: return JsonResponse({'detail':'Terlalu banyak percobaan. Tunggu 15 menit.'},status=429)
    try: data=json.loads(request.body)
    except (ValueError,UnicodeDecodeError): return JsonResponse({'detail':'Data tidak valid.'},status=400)
    if not isinstance(data,dict): return JsonResponse({'detail':'Data tidak valid.'},status=400)
    user=authenticate(request,username=data.get('username',''),password=data.get('password',''))
    if not user or not hasattr(user,'employee') or not user.employee.active:
        cache.set(key,cache.get(key,0)+1,900)
        return JsonResponse({'detail':'Username atau kata sandi tidak sesuai.'},status=401)
    cache.delete(key);login(request,user);audit(user,'login',user.employee)
    return JsonResponse(EmployeeSerializer(user.employee).data)

@require_POST
@csrf_protect
def logout_view(request): logout(request);return JsonResponse({'ok':True})

@api_view(['GET'])
def me(request): return Response(EmployeeSerializer(profile(request.user)).data)

@api_view(['POST'])
def change_password(request):
    old=str(request.data.get('old_password',''));new=str(request.data.get('new_password',''))
    if not request.user.check_password(old): raise ValidationError('Kata sandi lama tidak sesuai.')
    from django.contrib.auth.password_validation import validate_password
    try: validate_password(new,request.user)
    except Exception as e: raise ValidationError(list(e.messages))
    request.user.set_password(new);request.user.save();update_session_auth_hash(request,request.user)
    audit(request.user,'password.change',profile(request.user))
    return Response({'ok':True})

class EmployeeViewSet(viewsets.ModelViewSet):
    serializer_class=EmployeeSerializer
    http_method_names=['get','post','patch','head','options']
    def get_queryset(self): return employee_scope(self.request.user).select_related('user','manager').order_by('name')
    def perform_create(self,s): require_admin(self.request.user);audit(self.request.user,'employee.create',s.save())
    def perform_update(self,s): require_admin(self.request.user);audit(self.request.user,'employee.update',s.save())
    @action(detail=True)
    def history(self,request,pk=None):
        obj=self.get_object()
        return Response(list(obj.assignmenthistory_set.values('data','changed_at')))
    @action(detail=False,methods=['post'])
    def sync_cmms(self,request):
        require_admin(request.user)
        cfg=get_cmms_setting()
        try:
            return Response(sync_cmms_employees(cfg,actor=request.user))
        except Exception as e:
            raise ValidationError(str(e))

class AdminWriteViewSet(viewsets.ModelViewSet):
    def perform_create(self,s): require_admin(self.request.user);audit(self.request.user,'create',s.save())
    def perform_update(self,s): require_admin(self.request.user);audit(self.request.user,'update',s.save())
    def perform_destroy(self,obj): require_admin(self.request.user);audit(self.request.user,'delete',obj);obj.delete()

class CompetencyViewSet(AdminWriteViewSet):
    serializer_class=CompetencySerializer
    queryset=Competency.objects.all().prefetch_related('standard_set').order_by('code')

class StandardViewSet(AdminWriteViewSet):
    serializer_class=StandardSerializer
    queryset=Standard.objects.all()

class MaterialViewSet(viewsets.ModelViewSet):
    serializer_class=MaterialSerializer
    http_method_names=['get','post','patch','delete','head','options']
    def get_queryset(self):
        q=Material.objects.prefetch_related('mappings__competency').order_by('-created_at')
        if is_admin(self.request.user): return q
        return q.filter(Q(status='published')|Q(created_by=self.request.user))
    def perform_create(self,s):
        if profile(self.request.user).role not in ['admin','hr','manager']: raise PermissionDenied('Unggah materi memerlukan peran pengelola.')
        obj=s.save(created_by=self.request.user);audit(self.request.user,'material.upload',obj)
        analyze_material.delay(obj.id)
    def perform_update(self,s):
        obj=s.instance
        if not is_admin(self.request.user) and obj.created_by_id!=self.request.user.id: raise PermissionDenied()
        s.save();analyze_material.delay(obj.id);audit(self.request.user,'material.update',obj)
    def perform_destroy(self,obj):
        require_admin(self.request.user)
        if obj.course_set.exists(): raise ValidationError('Materi sudah dipakai pelatihan. Arsipkan melalui versi baru.')
        audit(self.request.user,'material.delete',obj);obj.file.delete(save=False);obj.delete()
    @action(detail=True,methods=['post'])
    def review(self,request,pk=None):
        require_admin(request.user);obj=self.get_object()
        if obj.status=='published': raise ValidationError('Materi sudah disahkan. Unggah versi baru untuk mengubah pemetaan.')
        codes=request.data.get('codes',[])
        if not isinstance(codes,list) or not codes: raise ValidationError('Pilih minimal satu kompetensi untuk disahkan.')
        competencies=list(Competency.objects.filter(code__in=codes))
        if len(competencies)!=len(set(codes)): raise ValidationError('Kode kompetensi tidak dikenal.')
        note=str(request.data.get('note','')).strip()
        if not note: raise ValidationError('Alasan pengesahan pemetaan wajib diisi.')
        with transaction.atomic():
            obj.mappings.update(approved=False)
            for c in competencies:
                mapping,_=MaterialMapping.objects.get_or_create(material=obj,competency=c)
                mapping.approved=True;mapping.evidence+='\nTelaah: '+note;mapping.save()
            obj.status='published';obj.reviewed_by=request.user;obj.save()
            audit(request.user,'material.publish',obj,{'codes':codes,'note':note})
        return Response(self.get_serializer(obj).data)
    @action(detail=True,methods=['post'])
    def reanalyze(self,request,pk=None):
        require_admin(request.user);obj=self.get_object()
        if obj.status=='published': raise ValidationError('Materi sudah terbit dan tidak dapat dianalisis ulang.')
        analyze_material.delay(obj.id);obj.refresh_from_db()
        audit(request.user,'material.reanalyze',obj)
        return Response(self.get_serializer(obj).data)
    @action(detail=True)
    def download(self,request,pk=None):
        obj=self.get_object()
        if not obj.file: raise ValidationError('Materi ini tidak memiliki berkas.')
        return FileResponse(obj.file.open('rb'),as_attachment=True,filename=Path(obj.file.name).name)

class CourseViewSet(viewsets.ModelViewSet):
    serializer_class=CourseSerializer
    def get_queryset(self):
        q=Course.objects.prefetch_related('competencies','materials').order_by('title')
        return q if is_admin(self.request.user) else q.filter(status='published')
    def perform_create(self,s): require_admin(self.request.user);audit(self.request.user,'course.create',s.save(created_by=self.request.user))
    def perform_update(self,s):
        require_admin(self.request.user)
        if s.instance.enrollment_set.exists() and any(k in s.validated_data for k in ['quiz','lessons','status']): raise ValidationError('Pelatihan sudah ditugaskan. Buat versi baru untuk mengubah isi atau kuis.')
        audit(self.request.user,'course.update',s.save())
    def perform_destroy(self,obj):
        require_admin(self.request.user)
        if obj.enrollment_set.exists(): raise ValidationError('Pelatihan dengan peserta tidak dapat dihapus.')
        audit(self.request.user,'course.delete',obj);obj.delete()

class EnrollmentViewSet(viewsets.ModelViewSet):
    serializer_class=EnrollmentSerializer
    http_method_names=['get','post','head','options']
    def get_queryset(self): return Enrollment.objects.filter(employee__in=employee_scope(self.request.user)).select_related('employee','course').order_by('due_date','id')
    def perform_create(self,s):
        employee=s.validated_data['employee']
        if employee.user_id!=self.request.user.id: require_supervisor(self.request.user,employee)
        obj=s.save();audit(self.request.user,'learning.assign',obj)
    def own(self,obj):
        if obj.employee.user_id!=self.request.user.id: raise PermissionDenied('Kemajuan belajar hanya dapat dicatat oleh peserta sendiri.')
        if obj.course.status!='published': raise ValidationError('Pelatihan belum tersedia.')
    @action(detail=True,methods=['post'])
    def lesson(self,request,pk=None):
        obj=self.get_object();self.own(obj)
        lid=str(request.data.get('lesson_id',''))
        if lid not in {str(l['id']) for l in obj.course.lessons}: raise ValidationError('Materi belajar tidak ditemukan.')
        with transaction.atomic():
            obj=Enrollment.objects.select_for_update().get(pk=obj.pk)
            obj.completed_lessons=sorted(set(map(str,obj.completed_lessons))|{lid})
            valid={str(l['id']) for l in obj.course.lessons}
            if valid.issubset(obj.completed_lessons) and (not obj.course.quiz or obj.quiz_score is not None and obj.quiz_score>=70): obj.completed_at=timezone.now()
            obj.save();audit(request.user,'learning.lesson',obj,{'lesson':lid})
        return Response(self.get_serializer(obj).data)
    @action(detail=True,methods=['post'])
    def quiz(self,request,pk=None):
        obj=self.get_object();self.own(obj)
        questions=obj.course.quiz
        if not questions: raise ValidationError('Pelatihan ini tidak memiliki kuis.')
        answers=request.data.get('answers',{})
        if not isinstance(answers,dict) or set(answers)!={str(q['id']) for q in questions} or any(type(v)is not int for v in answers.values()): raise ValidationError('Jawab seluruh pertanyaan dengan pilihan yang valid.')
        for q in questions:
            if not 0<=answers[str(q['id'])]<len(q['options']): raise ValidationError('Pilihan jawaban tidak valid.')
        score=round(sum(answers[str(q['id'])]==q['answer'] for q in questions)/len(questions)*100,1)
        with transaction.atomic():
            obj=Enrollment.objects.select_for_update().get(pk=obj.pk)
            QuizAttempt.objects.create(enrollment=obj,score=score,answers=answers)
            obj.quiz_score=max(score,obj.quiz_score or 0)
            valid={str(l['id']) for l in obj.course.lessons}
            if obj.quiz_score>=70 and valid.issubset(set(map(str,obj.completed_lessons))): obj.completed_at=timezone.now()
            obj.save();audit(request.user,'learning.quiz',obj,{'score':score})
        return Response({'score':score,'passed':score>=70,'enrollment':self.get_serializer(obj).data,'note':'Hasil kuis tidak mengubah kompetensi. Asesmen praktik dikelola terpisah.'})

class AssessmentViewSet(viewsets.ModelViewSet):
    serializer_class=AssessmentSerializer
    http_method_names=['get','post','head','options']
    def get_queryset(self):
        q=Assessment.objects.select_related('employee','competency','assessor__employee').order_by('-id')
        if is_admin(self.request.user): return q
        return q.filter(Q(employee__in=employee_scope(self.request.user))|Q(assessor=self.request.user))
    def perform_create(self,s):
        require_supervisor(self.request.user,s.validated_data['employee']);obj=s.save();audit(self.request.user,'assessment.schedule',obj)
    @action(detail=True,methods=['post'])
    def evidence(self,request,pk=None):
        obj=self.get_object()
        if obj.employee.user_id!=request.user.id: raise PermissionDenied('Bukti dikirim oleh peserta yang bersangkutan.')
        if obj.status=='approved': raise ValidationError('Asesmen sudah disahkan.')
        text=str(request.data.get('evidence','')).strip()
        if not text: raise ValidationError('Penjelasan dan referensi bukti wajib diisi.')
        if request.FILES.get('evidence_file'): obj.evidence_file=validate_upload(request.FILES['evidence_file'])
        obj.evidence=text;obj.status='submitted';obj.save();audit(request.user,'assessment.evidence',obj)
        return Response(self.get_serializer(obj).data)
    @action(detail=True,methods=['post'])
    def approve(self,request,pk=None):
        obj=self.get_object()
        if obj.employee.user_id==request.user.id: raise PermissionDenied('Pengesahan diri sendiri dilarang.')
        if obj.assessor_id!=request.user.id: raise PermissionDenied('Hanya asesor yang ditunjuk dapat mengesahkan.')
        if obj.status!='submitted' or not obj.evidence.strip(): raise ValidationError('Bukti peserta harus dikirim sebelum pengesahan.')
        rubric=request.data.get('rubric',{})
        required={'knowledge','practice','safety'}
        if not isinstance(rubric,dict) or set(rubric)!=required or any(type(v)is not int or v<1 or v>4 for v in rubric.values()): raise ValidationError('Rubrik knowledge, practice, safety wajib diisi dengan level 1–4.')
        note=str(request.data.get('notes','')).strip()
        if not note: raise ValidationError('Catatan pertimbangan asesor wajib diisi.')
        with transaction.atomic():
            obj=Assessment.objects.select_for_update().get(pk=obj.pk)
            if obj.status!='submitted': raise ValidationError('Asesmen sudah diproses.')
            obj.rubric=rubric;obj.level=min(rubric.values());obj.status='approved';obj.notes=note;obj.approved_at=timezone.now();obj.save()
            CompetencyRecord.objects.update_or_create(employee=obj.employee,competency=obj.competency,defaults={'assessment':obj,'level':obj.level,'valid_until':timezone.localdate()+datetime.timedelta(days=365)})
            audit(request.user,'assessment.approve',obj,{'level':obj.level,'rubric':rubric})
        return Response(self.get_serializer(obj).data)
    @action(detail=True)
    def download(self,request,pk=None):
        obj=self.get_object()
        if not obj.evidence_file: raise ValidationError('Tidak ada berkas bukti.')
        return FileResponse(obj.evidence_file.open('rb'),as_attachment=True,filename=Path(obj.evidence_file.name).name)

class RecordViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=RecordSerializer
    def get_queryset(self): return CompetencyRecord.objects.filter(employee__in=employee_scope(self.request.user)).select_related('employee','competency').order_by('competency__code')

class ScopedRecordViewSet(viewsets.ModelViewSet):
    http_method_names=['get','post','patch','head','options']
    def get_queryset(self): return self.model.objects.filter(employee__in=employee_scope(self.request.user)).select_related('employee').order_by('-id')
    def perform_create(self,s): require_supervisor(self.request.user,s.validated_data['employee']);audit(self.request.user,'create',s.save())
    def perform_update(self,s):
        require_supervisor(self.request.user,s.instance.employee)
        if 'employee' in s.validated_data: require_supervisor(self.request.user,s.validated_data['employee'])
        if s.instance.status in ['validated','approved']: raise ValidationError('Catatan sudah disahkan dan tidak dapat ditimpa.')
        audit(self.request.user,'update',s.save())

class PlanViewSet(ScopedRecordViewSet):
    model=DevelopmentPlan;serializer_class=PlanSerializer
    @action(detail=True,methods=['post'])
    def approve(self,request,pk=None):
        obj=self.get_object();require_supervisor(request.user,obj.employee)
        obj.status='approved';obj.save();audit(request.user,'plan.approve',obj)
        if obj.course and obj.course.status=='published': Enrollment.objects.get_or_create(employee=obj.employee,course=obj.course,defaults={'due_date':obj.due_date})
        return Response(self.get_serializer(obj).data)

class HSEViewSet(ScopedRecordViewSet):
    model=HSEObservation;serializer_class=HSESerializer
    @action(detail=True,methods=['post'])
    def validate_record(self,request,pk=None):
        obj=self.get_object();require_supervisor(request.user,obj.employee)
        if obj.employee.user_id==request.user.id: raise PermissionDenied('Tidak dapat memvalidasi penilaian sendiri.')
        if obj.critical_open: raise ValidationError('Temuan kritis terbuka menahan pengesahan skor HSE.')
        if not obj.eligible or not obj.evidence.strip(): raise ValidationError('Observasi yang berlaku dan bukti wajib tersedia. Data kosong tidak menjadi nol.')
        obj.status='validated';obj.validated_by=request.user;obj.save();audit(request.user,'hse.validate',obj)
        return Response(self.get_serializer(obj).data)

class KPIViewSet(ScopedRecordViewSet):
    model=KPIEntry;serializer_class=KPISerializer
    @action(detail=True,methods=['post'])
    def validate_record(self,request,pk=None):
        obj=self.get_object();require_supervisor(request.user,obj.employee)
        if obj.employee.user_id==request.user.id: raise PermissionDenied('Tidak dapat memvalidasi penilaian sendiri.')
        if not obj.denominator or obj.numerator is None or not obj.evidence.strip(): raise ValidationError('Numerator, denominator positif, dan bukti harus tersedia.')
        obj.status='validated';obj.save();audit(request.user,'kpi.validate',obj)
        return Response(self.get_serializer(obj).data)

class WorkOrderViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=WorkOrderSerializer
    def get_queryset(self):
        scope=employee_scope(self.request.user)
        return WorkOrder.objects.filter(Q(employee__in=scope)|Q(employees__in=scope)).select_related('employee').prefetch_related('employees').distinct().order_by('-updated_at')
    @action(detail=False,methods=['post'])
    def import_csv(self,request):
        require_admin(request.user)
        f=request.FILES.get('file')
        if not f or f.size>2*1024*1024: raise ValidationError('Unggah CSV maksimal 2 MB.')
        try:
            reader=csv.DictReader(io.StringIO(f.read().decode('utf-8-sig')))
            required={'source_system','external_id','nik','site','title','status'}
            if not required.issubset(reader.fieldnames or []): raise ValueError('Kolom wajib: '+', '.join(sorted(required)))
            rows=list(reader)
            if len(rows)>2000: raise ValueError('Maksimal 2.000 baris per impor.')
            created=updated=0
            with transaction.atomic():
                for n,r in enumerate(rows,2):
                    if any(not (r.get(k) or '').strip() for k in required): raise ValueError(f'Baris {n}: kolom wajib kosong.')
                    try: emp=Employee.objects.get(nik=r['nik'],active=True)
                    except Employee.DoesNotExist: raise ValueError(f'Baris {n}: NIK tidak ditemukan atau tidak aktif.')
                    if r['site']!=emp.site: raise ValueError(f'Baris {n}: lokasi tidak sesuai penugasan. Periksa riwayat mutasi sebelum impor.')
                    defaults={k:r.get(k,'') for k in ['site','title','status','asset']};defaults['employee']=emp
                    for key in ['due_date','accepted_date']: defaults[key]=datetime.date.fromisoformat(r[key]) if r.get(key) else None
                    wo,new=WorkOrder.objects.update_or_create(source_system=r['source_system'],external_id=r['external_id'],defaults=defaults)
                    wo.employees.add(emp)
                    created+=int(new);updated+=int(not new)
                AuditLog.objects.create(actor=request.user,action='cmms.import',object_type='WorkOrder',detail={'created':created,'updated':updated})
            return Response({'created':created,'updated':updated,'note':'Impor idempoten berdasarkan sistem sumber dan ID WO; tidak mengubah kompetensi.'})
        except (ValueError,UnicodeDecodeError,csv.Error) as e: raise ValidationError(str(e))
    @action(detail=False,methods=['post'])
    def sync_api(self,request):
        require_admin(request.user)
        cfg=get_cmms_setting()
        full_sync=bool(request.data.get('full_sync',False))
        try:
            result=sync_cmms_workorders(cfg,actor=request.user,full_sync=full_sync)
            return Response(result)
        except Exception as e:
            raise ValidationError(str(e))

class AuditViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=AuditSerializer
    def get_queryset(self): require_admin(self.request.user);return AuditLog.objects.select_related('actor').order_by('-id')[:300]

def mask_secret(value):
    s=value or ''
    return (s[:4]+'••••'+s[-4:]) if len(s)>8 else ('••••' if s else '')

def get_ai_setting():
    cfg=AISetting.objects.order_by('id').first()
    if not cfg: cfg=AISetting.objects.create(provider='sumopod',base_url='https://ai.sumopod.com/v1',model='gpt-6-luna',enabled=True)
    return cfg

def serialize_ai_setting(cfg):
    key=cfg.api_key or ''
    return {'provider':cfg.provider,'base_url':cfg.base_url,'model':cfg.model,'enabled':cfg.enabled,'has_api_key':bool(key),'api_key_masked':mask_secret(key),'updated_at':cfg.updated_at}

def get_cmms_setting():
    cfg=CMMSSetting.objects.order_by('id').first()
    if not cfg: cfg=CMMSSetting.objects.create(source_system='CMMS',auth_type='bearer',strict_site=True,enabled=True)
    return cfg

def serialize_cmms_setting(cfg):
    token=cfg.api_token or ''
    return {'source_system':cfg.source_system,'endpoint_url':cfg.endpoint_url,'employees_endpoint_url':cfg.employees_endpoint_url,'derived_employees_endpoint_url':derive_employees_url(cfg),'auth_type':cfg.auth_type,'strict_site':cfg.strict_site,'enabled':cfg.enabled,'has_token':bool(token),'token_masked':mask_secret(token),'last_sync_at':cfg.last_sync_at,'last_sync_status':cfg.last_sync_status,'updated_at':cfg.updated_at}

@api_view(['GET','POST','PATCH'])
def ai_settings_view(request):
    require_admin(request.user)
    cfg=get_ai_setting()
    if request.method=='GET': return Response(serialize_ai_setting(cfg))
    data=request.data
    provider=str(data.get('provider',cfg.provider)).strip() or 'sumopod'
    base_url=str(data.get('base_url',cfg.base_url)).strip().rstrip('/')
    if not base_url.startswith(('http://','https://')): raise ValidationError('Base URL API harus diawali http:// atau https://.')
    model=str(data.get('model',cfg.model)).strip()
    if not model: raise ValidationError('Nama model AI wajib diisi.')
    enabled=bool(data.get('enabled',cfg.enabled))
    clear_key=bool(data.get('clear_api_key',False))
    new_key=str(data.get('api_key','')).strip()
    key_updated=False
    if clear_key:
        cfg.api_key=''; key_updated=True
    elif new_key:
        cfg.api_key=new_key; key_updated=True
    cfg.provider=provider; cfg.base_url=base_url; cfg.model=model; cfg.enabled=enabled; cfg.updated_by=request.user; cfg.save()
    audit(request.user,'ai.settings.update',cfg,{'provider':provider,'model':model,'base_url':base_url,'enabled':enabled,'api_key_updated':key_updated})
    return Response(serialize_ai_setting(cfg))

@api_view(['POST'])
def ai_settings_test(request):
    require_admin(request.user)
    cfg=get_ai_setting()
    base_url=str(request.data.get('base_url') or cfg.base_url).strip().rstrip('/')
    model=str(request.data.get('model') or cfg.model).strip()
    api_key=str(request.data.get('api_key') or cfg.api_key).strip()
    if not api_key: raise ValidationError('Isi atau simpan API Key Sumopod terlebih dahulu sebelum menguji koneksi.')
    if not base_url.startswith(('http://','https://')): raise ValidationError('Base URL API tidak valid.')
    try:
        reply=call_sumopod(base_url,api_key,model,[{'role':'user','content':'Balas singkat: Koneksi TERA ke Sumopod berhasil.'}],timeout=20,max_tokens=40)
    except Exception as e:
        raise ValidationError(str(e))
    audit(request.user,'ai.settings.test',cfg,{'model':model,'ok':True})
    return Response({'ok':True,'model':model,'reply':reply})

@api_view(['GET','POST','PATCH'])
def cmms_settings_view(request):
    require_admin(request.user)
    cfg=get_cmms_setting()
    if request.method=='GET': return Response(serialize_cmms_setting(cfg))
    data=request.data
    endpoint_url=str(data.get('endpoint_url',cfg.endpoint_url)).strip()
    if endpoint_url and not endpoint_url.startswith(('http://','https://')):
        raise ValidationError('Endpoint URL CMMS harus diawali http:// atau https://.')
    employees_endpoint_url=str(data.get('employees_endpoint_url',cfg.employees_endpoint_url)).strip()
    if employees_endpoint_url and not employees_endpoint_url.startswith(('http://','https://')):
        raise ValidationError('Endpoint URL Karyawan CMMS harus diawali http:// atau https://.')
    source_system=str(data.get('source_system',cfg.source_system)).strip()[:80] or 'CMMS'
    auth_type=str(data.get('auth_type',cfg.auth_type)).strip()
    if auth_type not in ['bearer','x-api-key']:
        raise ValidationError('Metode autentikasi harus bearer atau x-api-key.')
    strict_site=bool(data.get('strict_site',cfg.strict_site))
    enabled=bool(data.get('enabled',cfg.enabled))
    clear_token=bool(data.get('clear_token',False))
    new_token=str(data.get('api_token','')).strip()
    token_updated=False
    if clear_token:
        cfg.api_token=''; token_updated=True
    elif new_token:
        cfg.api_token=new_token; token_updated=True
    cfg.source_system=source_system; cfg.endpoint_url=endpoint_url; cfg.employees_endpoint_url=employees_endpoint_url; cfg.auth_type=auth_type; cfg.strict_site=strict_site; cfg.enabled=enabled; cfg.updated_by=request.user; cfg.save()
    audit(request.user,'cmms.settings.update',cfg,{'source_system':source_system,'endpoint_url':endpoint_url,'employees_endpoint_url':employees_endpoint_url,'auth_type':auth_type,'strict_site':strict_site,'enabled':enabled,'token_updated':token_updated})
    return Response(serialize_cmms_setting(cfg))

@api_view(['POST'])
def cmms_settings_test(request):
    require_admin(request.user)
    cfg=get_cmms_setting()
    endpoint_url=str(request.data.get('endpoint_url') or cfg.endpoint_url).strip()
    auth_type=str(request.data.get('auth_type') or cfg.auth_type).strip()
    token=str(request.data.get('api_token') or cfg.api_token).strip()
    if not endpoint_url: raise ValidationError('Isi Endpoint URL CMMS terlebih dahulu.')
    if not token: raise ValidationError('Isi atau simpan token CMMS (TERA_SYNC_TOKEN) terlebih dahulu.')
    try:
        res=test_cmms_connection(endpoint_url,token,auth_type=auth_type)
    except Exception as e:
        raise ValidationError(str(e))
    audit(request.user,'cmms.settings.test',cfg,{'ok':True,'total':res.get('total',0)})
    return Response(res)

@api_view(['GET'])
def dashboard(request):
    user=request.user;p=profile(user);scope=employee_scope(user)
    enrollments=Enrollment.objects.filter(employee__in=scope).select_related('employee','course')
    assessments=Assessment.objects.filter(Q(employee__in=scope)|Q(assessor=user)).select_related('employee','competency','assessor__employee')
    records=CompetencyRecord.objects.filter(employee__in=scope).select_related('employee','competency')
    cfg=AISetting.objects.order_by('id').first()
    ai_active=bool(cfg and cfg.enabled and cfg.api_key.strip())
    cmms_cfg=CMMSSetting.objects.order_by('id').first()
    cmms_active=bool(cmms_cfg and cmms_cfg.enabled and cmms_cfg.endpoint_url.strip() and cmms_cfg.api_token.strip())
    return Response({'profile':EmployeeSerializer(p).data,'manager_view':p.role in ['admin','hr','manager'],
        'counts':{'employees':scope.filter(active=True).count(),'courses':Course.objects.filter(status='published').count(),'active_learning':enrollments.filter(completed_at__isnull=True).count(),'completed_learning':enrollments.filter(completed_at__isnull=False).count(),'pending_assessments':assessments.exclude(status='approved').count(),'pending_mapping':Material.objects.filter(status='review').count() if is_admin(user) else 0},
        'enrollments':EnrollmentSerializer(enrollments[:12],many=True).data,'assessments':AssessmentSerializer(assessments.order_by('scheduled_date')[:10],many=True).data,'records':RecordSerializer(records,many=True).data,'mapping_method':(f'AI Sumopod ({cfg.model}); hasil perlu pengesahan.' if ai_active else 'Kata kunci lokal; hasil perlu pengesahan.'),'cmms_status':(f'API CMMS terhubung ({cmms_cfg.source_system}); impor CSV tersedia.' if cmms_active else 'Impor CSV tersedia. Koneksi API belum dikonfigurasi.')})

@api_view(['GET'])
def report_csv(request):
    output=io.StringIO();writer=csv.writer(output)
    writer.writerow(['NIK','Nama','Pelatihan','Tenggat','Kemajuan materi (%)','Nilai kuis','Selesai belajar'])
    for e in Enrollment.objects.filter(employee__in=employee_scope(request.user)).select_related('employee','course'):
        values=[e.employee.nik,e.employee.name,e.course.title,str(e.due_date or ''),EnrollmentSerializer(e).data['progress'],e.quiz_score if e.quiz_score is not None else '',str(e.completed_at or '')]
        writer.writerow(["'"+str(v) if str(v).startswith(('=','+','-','@','\t','\r')) else v for v in values])
    response=HttpResponse('\ufeff'+output.getvalue(),content_type='text/csv; charset=utf-8');response['Content-Disposition']='attachment; filename="TERA_Laporan_Pembelajaran.csv"';return response
