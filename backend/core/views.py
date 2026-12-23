import csv,io,json,datetime,re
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
from .tasks import analyze_material,call_sumopod,ai_generate_course,extract_path
from .video_course import MAX_VIDEOS,ai_course_from_videos,youtube_id,youtube_search_details
from . import ai_features as ai

def run_ai(user,action,obj,fn,detail=None):
    """Call an AI helper, turning its errors into 400s and auditing successful use."""
    try: result=fn()
    except (ai.AIUnavailable,ValueError,RuntimeError) as e: raise ValidationError(str(e))
    audit(user,action,obj,detail or {})
    return Response(result)
from .cmms import derive_employees_url,sync_attendance_api,sync_cmms_employees,sync_cmms_workorders,test_attendance_connection,test_cmms_connection

@ensure_csrf_cookie
@require_GET
def csrf(request): return JsonResponse({'ok':True})

@require_POST
@csrf_protect
def login_view(request):
    try: data=json.loads(request.body)
    except (ValueError,UnicodeDecodeError): return JsonResponse({'detail':'Data tidak valid.'},status=400)
    if not isinstance(data,dict): return JsonResponse({'detail':'Data tidak valid.'},status=400)
    # Per username: behind the Next.js proxy REMOTE_ADDR is the same for every user.
    key='login:'+str(data.get('username','')).strip().lower()[:150]
    if cache.get(key,0)>=15: return JsonResponse({'detail':'Terlalu banyak percobaan. Tunggu 15 menit.'},status=429)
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

from django.db.models import ProtectedError

class EmployeeViewSet(viewsets.ModelViewSet):
    serializer_class=EmployeeSerializer
    http_method_names=['get','post','patch','delete','head','options']
    def get_queryset(self): return employee_scope(self.request.user).select_related('user','manager').order_by('name')
    def perform_create(self,s): require_admin(self.request.user);audit(self.request.user,'employee.create',s.save())
    def perform_update(self,s): require_admin(self.request.user);audit(self.request.user,'employee.update',s.save())
    def perform_destroy(self,obj):
        require_admin(self.request.user)
        if obj.user_id==self.request.user.id:
            raise ValidationError('Tidak dapat menghapus akun Anda sendiri yang sedang login.')
        detail={'nik':obj.nik,'name':obj.name,'username':obj.user.username}
        try:
            with transaction.atomic():
                audit(self.request.user,'employee.delete',obj,detail)
                obj.user.delete()
        except ProtectedError:
            raise ValidationError('Karyawan/user tidak dapat dihapus karena masih memiliki data terkait (materi, pelatihan, asesmen, atau log HSE). Nonaktifkan akun sebagai gantinya.')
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
        name=Path(obj.file.name).name
        # ?inline=1 lets the course player embed PDFs; other types always download.
        inline=request.query_params.get('inline')=='1' and name.lower().endswith('.pdf')
        response=FileResponse(obj.file.open('rb'),as_attachment=not inline,filename=name,content_type='application/pdf' if inline else None)
        if inline: response['X-Frame-Options']='SAMEORIGIN'
        return response

class CourseViewSet(viewsets.ModelViewSet):
    serializer_class=CourseSerializer
    def get_queryset(self):
        q=Course.objects.prefetch_related('competencies','materials').order_by('title')
        return q if is_admin(self.request.user) else q.filter(status='published')
    def perform_create(self,s): require_admin(self.request.user);audit(self.request.user,'course.create',s.save(created_by=self.request.user))
    def perform_update(self,s):
        require_admin(self.request.user)
        # Content may change after enrollment (lesson ids are kept, so progress survives);
        # only unpublishing is blocked because learners would lose access mid-course.
        if s.instance.enrollment_set.exists() and s.validated_data.get('status',s.instance.status)!='published' and s.instance.status=='published':
            raise ValidationError('Pelatihan sudah memiliki peserta dan tidak dapat dikembalikan ke draf.')
        audit(self.request.user,'course.update',s.save())
    def perform_destroy(self,obj):
        require_admin(self.request.user)
        if obj.enrollment_set.exists(): raise ValidationError('Pelatihan dengan peserta tidak dapat dihapus.')
        audit(self.request.user,'course.delete',obj);obj.delete()
    @action(detail=True,methods=['post'])
    def ask(self,request,pk=None):
        course=self.get_object()
        if not is_admin(request.user) and not Enrollment.objects.filter(course=course,employee__user=request.user).exists():
            raise PermissionDenied('Ikuti pelatihan ini untuk bertanya kepada AI.')
        lesson=next((l for l in course.lessons or [] if str(l.get('id'))==str(request.data.get('lesson_id'))),None)
        if not lesson: raise ValidationError('Modul tidak ditemukan.')
        question=str(request.data.get('question') or '').strip()
        if not question: raise ValidationError('Tulis pertanyaan terlebih dahulu.')
        key=f'ai-tutor:{request.user.id}'
        if cache.get(key,0)>=40: raise ValidationError('Batas 40 pertanyaan per jam tercapai. Coba lagi nanti.')
        cache.set(key,cache.get(key,0)+1,3600)
        history=request.data.get('history') if isinstance(request.data.get('history'),list) else []
        return run_ai(request.user,'ai.tutor',course,lambda:{'answer':ai.tutor_answer(course,lesson,question,history)},{'lesson':str(lesson.get('id'))})
    @action(detail=True,methods=['post'])
    def ai_quiz_review(self,request,pk=None):
        require_admin(request.user);course=self.get_object()
        return run_ai(request.user,'ai.quiz_review',course,lambda:ai.quiz_review(course))
    @action(detail=True)
    def pdf(self,request,pk=None):
        """PDF handout generated from course content: ?lesson=<id> for one module, otherwise all modules."""
        from .lesson_pdf import render_course_pdf
        course=self.get_object()
        lessons=course.lessons or []
        lid=request.query_params.get('lesson')
        if lid is not None:
            lessons=[l for l in lessons if str(l.get('id'))==str(lid)]
            if not lessons: raise ValidationError('Modul tidak ditemukan.')
        if not lessons: raise ValidationError('Pelatihan belum memiliki modul.')
        slug=re.sub(r'[^A-Za-z0-9]+','_',(lessons[0]['title'] if lid is not None else course.title)).strip('_')[:60] or 'materi'
        name=f'TERA_{"Modul_"+str(lid)+"_" if lid is not None else ""}{slug}.pdf'
        response=HttpResponse(render_course_pdf(course,lessons),content_type='application/pdf')
        response['Content-Disposition']=('attachment' if request.query_params.get('download')=='1' else 'inline')+f'; filename="{name}"'
        return response
    @action(detail=False)
    def video_search(self,request):
        require_admin(request.user)
        cfg=AISetting.objects.order_by('id').first()
        if not (cfg and cfg.youtube_api_key): raise ValidationError('API key YouTube belum diisi di Administrasi → Pengaturan AI.')
        q=str(request.query_params.get('q') or '').strip()[:120]
        if not q: raise ValidationError('Isi kata kunci pencarian video.')
        try: return Response(youtube_search_details(cfg.youtube_api_key,q))
        except RuntimeError as e: raise ValidationError(str(e))
    @action(detail=False,methods=['post'])
    def generate(self,request):
        require_admin(request.user)
        cfg=AISetting.objects.order_by('id').first()
        data=request.data
        if str(data.get('mode') or '')=='video': return self._generate_from_videos(request,cfg)
        if not (cfg and cfg.enabled and cfg.api_key.strip()): raise ValidationError('AI belum aktif. Isi API key di Administrasi → Pengaturan AI.')
        def as_list(key):
            v=data.getlist(key) if hasattr(data,'getlist') else data.get(key,[])
            if isinstance(v,str): v=[v]
            if len(v)==1 and isinstance(v[0],str) and v[0].startswith('['): v=json.loads(v[0])
            return v
        mode=str(data.get('mode') or 'all')
        if mode not in ('all','lessons','quiz'): raise ValidationError('Mode harus all, lessons, atau quiz.')
        try:
            n_lessons=max(1,min(15,int(data.get('lessons_count') or 5)))
            n_questions=max(1,min(20,int(data.get('questions_count') or 5)))
            material_ids=[int(x) for x in as_list('materials') if str(x).strip()]
        except (TypeError,ValueError,json.JSONDecodeError): raise ValidationError('Parameter jumlah atau materi tidak valid.')
        sources=[]
        for m in Material.objects.filter(pk__in=material_ids):
            text=(m.text or m.notes or '').strip()
            if not text: raise ValidationError(f'Materi "{m.title}" belum memiliki teks hasil ekstraksi.')
            sources.append((m.title,text,m.id if m.status=='published' else None))
        upload=request.FILES.get('file')
        if upload:
            validate_upload(upload)
            import tempfile,os
            suffix=Path(upload.name).suffix.lower()
            with tempfile.NamedTemporaryFile(suffix=suffix,delete=False) as tmp:
                for chunk in upload.chunks(): tmp.write(chunk)
            try: text,_=extract_path(tmp.name)
            except Exception as e: raise ValidationError(f'Berkas tidak dapat dibaca: {e}')
            finally: os.unlink(tmp.name)
            if not text.strip(): raise ValidationError('Berkas tidak berisi teks yang dapat dibaca (dokumen pindai perlu OCR).')
            sources.append((upload.name,text,None))
        pasted=str(data.get('text') or '').strip()
        if pasted: sources.append(('Teks/silabus yang ditempel',pasted[:60000],None))
        existing=data.get('existing_lessons')
        if isinstance(existing,str):
            try: existing=json.loads(existing)
            except json.JSONDecodeError: existing=None
        existing=[l for l in (existing or []) if isinstance(l,dict)] if mode=='quiz' else None
        if not sources and not existing: raise ValidationError('Pilih materi, unggah berkas, atau tempel teks silabus sebagai sumber.')
        try: result=ai_generate_course(cfg,sources,mode=mode,lessons_count=n_lessons,questions_count=n_questions,instructions=str(data.get('instructions') or '').strip()[:1000],existing_lessons=existing)
        except (ValueError,RuntimeError) as e: raise ValidationError(str(e))
        audit(request.user,'course.ai_generate',cfg,{'mode':mode,'sources':[s[0] for s in sources],'model':cfg.model})
        return Response(result)
    def _generate_from_videos(self,request,cfg):
        if not (cfg and cfg.gemini_api_key): raise ValidationError('API key Gemini belum diisi di Administrasi → Pengaturan AI.')
        data=request.data
        raw=data.getlist('videos') if hasattr(data,'getlist') else data.get('videos',[])
        if isinstance(raw,str): raw=[raw]
        urls=[];seen=set()
        for item in raw:
            for line in str(item).split():
                vid=youtube_id(line)
                if not vid: raise ValidationError(f'Bukan tautan YouTube yang valid: {line[:80]}')
                if vid not in seen: seen.add(vid);urls.append(vid)
        if not urls: raise ValidationError('Pilih atau tempel minimal satu video YouTube.')
        if len(urls)>MAX_VIDEOS: raise ValidationError(f'Maksimal {MAX_VIDEOS} video per sekali susun.')
        try: n_q=max(1,min(5,int(data.get('questions_per_video') or 3)))
        except (TypeError,ValueError): raise ValidationError('Jumlah soal per video tidak valid.')
        try: result=ai_course_from_videos(cfg,urls,n_q,str(data.get('instructions') or '').strip()[:1000],str(data.get('topic') or '').strip()[:200])
        except (ValueError,RuntimeError) as e: raise ValidationError(str(e))
        audit(request.user,'course.ai_generate',cfg,{'mode':'video','videos':urls,'model':cfg.gemini_model})
        return Response(result)
    @action(detail=True,methods=['post'])
    def assign(self,request,pk=None):
        course=self.get_object()
        if course.status!='published': raise ValidationError('Pelatihan belum diterbitkan.')
        ids=request.data.get('employees',[])
        if not isinstance(ids,list) or not ids or any(type(i) is not int for i in ids): raise ValidationError('Pilih minimal satu karyawan.')
        due=request.data.get('due_date') or None
        if due:
            try: due=datetime.date.fromisoformat(str(due))
            except ValueError: raise ValidationError('Format tenggat harus YYYY-MM-DD.')
        employees=list(Employee.objects.filter(pk__in=set(ids),active=True))
        if len(employees)!=len(set(ids)): raise ValidationError('Sebagian karyawan tidak ditemukan atau tidak aktif.')
        for e in employees:
            if e.user_id!=request.user.id: require_supervisor(request.user,e)
        created=skipped=0
        with transaction.atomic():
            for e in employees:
                obj,new=Enrollment.objects.get_or_create(employee=e,course=course,defaults={'due_date':due})
                if new: created+=1;audit(request.user,'learning.assign',obj)
                else: skipped+=1
        return Response({'created':created,'skipped':skipped})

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
            if not obj.completed_at and valid.issubset(obj.completed_lessons) and (not obj.course.quiz or obj.quiz_score is not None and obj.quiz_score>=obj.course.pass_score): obj.completed_at=timezone.now()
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
            if not obj.completed_at and obj.quiz_score>=obj.course.pass_score and valid.issubset(set(map(str,obj.completed_lessons))): obj.completed_at=timezone.now()
            obj.save();audit(request.user,'learning.quiz',obj,{'score':score})
        return Response({'score':score,'passed':score>=obj.course.pass_score,'pass_score':obj.course.pass_score,'enrollment':self.get_serializer(obj).data,'note':'Hasil kuis tidak mengubah kompetensi. Asesmen praktik dikelola terpisah.'})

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
    @action(detail=True,methods=['post'])
    def ai_suggest(self,request,pk=None):
        obj=self.get_object()
        if obj.assessor_id!=request.user.id: raise PermissionDenied('Saran AI hanya untuk asesor yang ditunjuk.')
        if obj.status!='submitted': raise ValidationError('Bukti peserta belum dikirim.')
        file_text=''
        if obj.evidence_file:
            try: file_text,_=extract_path(obj.evidence_file.path)
            except Exception: file_text=''
        return run_ai(request.user,'ai.assessment_suggest',obj,lambda:ai.assessment_suggestion(obj,file_text))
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

class AttendanceViewSet(viewsets.ModelViewSet):
    serializer_class=AttendanceSummarySerializer
    http_method_names=['get','post','patch','delete','head','options']
    def get_queryset(self):
        qs=AttendanceSummary.objects.filter(employee__in=employee_scope(self.request.user)).select_related('employee').order_by('-period','employee__name')
        period=str(self.request.query_params.get('period','')).strip()
        if period and period!='all': qs=qs.filter(period=period)
        return qs
    def create(self,request,*args,**kwargs):
        data=request.data.copy()
        emp_id=data.get('employee')
        period=str(data.get('period','')).strip()
        existing=AttendanceSummary.objects.filter(employee_id=emp_id,period=period).first() if emp_id and period else None
        if existing:
            require_supervisor(request.user,existing.employee)
            s=self.get_serializer(existing,data=data,partial=True)
            s.is_valid(raise_exception=True)
            obj=s.save(updated_by=request.user)
            audit(request.user,'attendance.update',obj,{'period':obj.period})
            return Response(self.get_serializer(obj).data,status=status.HTTP_200_OK)
        s=self.get_serializer(data=data)
        s.is_valid(raise_exception=True)
        require_supervisor(request.user,s.validated_data['employee'])
        obj=s.save(updated_by=request.user)
        audit(request.user,'attendance.create',obj,{'period':obj.period})
        return Response(self.get_serializer(obj).data,status=status.HTTP_201_CREATED)
    def perform_update(self,s):
        require_supervisor(self.request.user,s.instance.employee)
        if 'employee' in s.validated_data: require_supervisor(self.request.user,s.validated_data['employee'])
        obj=s.save(updated_by=self.request.user)
        audit(self.request.user,'attendance.update',obj,{'period':obj.period})
    def perform_destroy(self,obj):
        require_supervisor(self.request.user,obj.employee)
        audit(self.request.user,'attendance.delete',obj,{'period':obj.period})
        obj.delete()
    @action(detail=False,methods=['post'])
    def import_csv(self,request):
        require_admin(request.user)
        f=request.FILES.get('file')
        if not f or f.size>5*1024*1024: raise ValidationError('Unggah berkas CSV absensi maksimal 5 MB.')
        rows=list(csv.DictReader(io.StringIO(f.read().decode('utf-8-sig',errors='replace'))))
        if not rows or not {'nik','period','working_days','present_days'}.issubset(rows[0].keys()):
            raise ValidationError('Kolom wajib CSV absensi: nik, period, working_days, present_days (opsional: late_days, leave_days, sick_days, absent_days, notes).')
        created=updated=0
        with transaction.atomic():
            for idx,row in enumerate(rows,2):
                nik=str(row.get('nik') or '').strip()
                period=str(row.get('period') or '').strip()
                if not re.match(r'^\d{4}-(0[1-9]|1[0-2])$',period):
                    raise ValidationError(f'Baris {idx}: periode "{period}" harus berformat YYYY-MM.')
                emp=Employee.objects.filter(nik=nik).first()
                if not emp:
                    raise ValidationError(f'Baris {idx}: NIK/NRP "{nik}" tidak ditemukan.')
                try:
                    working=int(row.get('working_days') or 0)
                    present=int(row.get('present_days') or 0)
                    late=int(row.get('late_days') or 0)
                    leave=int(row.get('leave_days') or 0)
                    sick=int(row.get('sick_days') or 0)
                    absent=int(row.get('absent_days') or 0)
                except ValueError:
                    raise ValidationError(f'Baris {idx}: nilai hari absensi harus berupa bilangan bulat.')
                if working<=0 or present<0 or present>working or late<0 or late>present or min(leave,sick,absent)<0:
                    raise ValidationError(f'Baris {idx}: angka absensi tidak valid (hadir <= hari kerja, terlambat <= hadir).')
                _,is_new=AttendanceSummary.objects.update_or_create(
                    employee=emp,period=period,
                    defaults={
                        'working_days':working,'present_days':present,'late_days':late,
                        'leave_days':leave,'sick_days':sick,'absent_days':absent,
                        'source':'Impor CSV Absensi','notes':str(row.get('notes') or '').strip(),
                        'updated_by':request.user,
                    }
                )
                created+=int(is_new); updated+=int(not is_new)
        AuditLog.objects.create(actor=request.user,action='attendance.import_csv',object_type='AttendanceSummary',detail={'created':created,'updated':updated})
        return Response({'created':created,'updated':updated,'total':created+updated})
    @action(detail=False,methods=['post'])
    def sync_api(self,request):
        require_admin(request.user)
        cfg=get_attendance_setting()
        period=str(request.data.get('period') or '').strip()
        try:
            return Response(sync_attendance_api(cfg,period=period or None,actor=request.user))
        except Exception as e:
            raise ValidationError(str(e))

WO_DONE_STATUSES={'completed','complete','selesai','done','closed','accepted','finished','finish','solved','resolved'}

def _wo_is_completed(status_val):
    # Exact match: substring matching counted "Incomplete"/"Not Done" as done.
    return ' '.join(str(status_val or '').lower().replace('_',' ').replace('-',' ').split()) in WO_DONE_STATUSES

@api_view(['GET'])
def performance_summary(request):
    return Response(compute_performance(request.user,str(request.query_params.get('period','all')).strip() or 'all'))

def compute_performance(user,period='all'):
    emps=list(employee_scope(user).select_related('user','manager').order_by('name'))
    emp_ids=[e.id for e in emps]
    att_qs=AttendanceSummary.objects.filter(employee_id__in=emp_ids).order_by('-period')
    periods=sorted({a.period for a in att_qs},reverse=True)
    att_by_emp={}
    for a in att_qs:
        if period!='all' and a.period!=period: continue
        if a.employee_id not in att_by_emp: att_by_emp[a.employee_id]=a
    wo_qs=WorkOrder.objects.filter(Q(employee_id__in=emp_ids)|Q(employees__in=emp_ids)).distinct().prefetch_related('employees')
    wo_by_emp={eid:[] for eid in emp_ids}
    for w in wo_qs:
        if period!='all':
            ref_date=(w.due_date or w.accepted_date or w.updated_at.date()).strftime('%Y-%m')
            if ref_date!=period: continue
        assigned_ids={e.id for e in w.employees.all()}
        if not assigned_ids and w.employee_id: assigned_ids={w.employee_id}
        for eid in assigned_ids:
            if eid in wo_by_emp: wo_by_emp[eid].append(w)
    enr_qs=Enrollment.objects.filter(employee_id__in=emp_ids).select_related('course')
    enr_by_emp={eid:[] for eid in emp_ids}
    for en in enr_qs:
        enr_by_emp[en.employee_id].append(en)
    kpi_qs=KPIEntry.objects.filter(employee_id__in=emp_ids)
    if period!='all': kpi_qs=kpi_qs.filter(period=period)
    kpi_by_emp={eid:[] for eid in emp_ids}
    for k in kpi_qs:
        kpi_by_emp[k.employee_id].append(k)
    items=[]
    for e in emps:
        att=att_by_emp.get(e.id)
        if att and att.working_days>0:
            att_rate=round(min(att.present_days,att.working_days)/att.working_days*100,1)
            on_time_rate=round(max(att.present_days-att.late_days,0)/att.present_days*100,1) if att.present_days else 0.0
            att_score=round(min(100.0,max(0.0,(att.present_days-0.5*att.late_days)/att.working_days*100)),1)
            att_data={
                'id':att.id,'period':att.period,'working_days':att.working_days,
                'present_days':att.present_days,'late_days':att.late_days,
                'leave_days':att.leave_days,'sick_days':att.sick_days,
                'absent_days':att.absent_days,'attendance_rate':att_rate,
                'on_time_rate':on_time_rate,'score':att_score,'notes':att.notes,
            }
        else:
            att_score=None
            att_data=None
        wos=wo_by_emp[e.id]
        wo_total=len(wos)
        wo_completed=sum(1 for w in wos if _wo_is_completed(w.status))
        wo_rate=round(wo_completed/wo_total*100,1) if wo_total else None
        enrs=enr_by_emp[e.id]
        courses_enrolled=len(enrs)
        courses_completed=sum(1 for en in enrs if en.completed_at)
        progresses=[]
        quiz_scores=[]
        for en in enrs:
            valid={str(l['id']) for l in (en.course.lessons or [])}
            prog=round(len(valid.intersection(map(str,en.completed_lessons)))/len(valid)*100) if valid else 0
            progresses.append(prog)
            if en.quiz_score is not None: quiz_scores.append(en.quiz_score)
        avg_progress=round(sum(progresses)/len(progresses),1) if progresses else None
        avg_quiz=round(sum(quiz_scores)/len(quiz_scores),1) if quiz_scores else None
        kpis=kpi_by_emp[e.id]
        val_kpis=[round(k.numerator/k.denominator*100,1) for k in kpis if k.status=='validated' and k.numerator is not None and k.denominator]
        kpi_avg=round(sum(val_kpis)/len(val_kpis),1) if val_kpis else None
        weighted=[]
        if att_score is not None: weighted.append((att_score,0.40))
        if wo_rate is not None: weighted.append((wo_rate,0.35))
        if avg_progress is not None: weighted.append((avg_progress,0.25))
        combined=round(sum(s*w for s,w in weighted)/sum(w for _,w in weighted),1) if weighted else None
        grade='Belum Lengkap' if combined is None else ('Sangat Baik' if combined>=85 else ('Baik' if combined>=70 else 'Perlu Perhatian'))
        items.append({
            'employee_id':e.id,'nik':e.nik,'name':e.name,'position':e.position,'field':e.field,'site':e.site,'active':e.active,
            'attendance':att_data,
            'wo':{'total':wo_total,'completed':wo_completed,'in_progress':wo_total-wo_completed,'completion_rate':wo_rate},
            'learning':{'enrolled':courses_enrolled,'completed':courses_completed,'avg_progress':avg_progress,'avg_quiz_score':avg_quiz},
            'kpi':{'total':len(kpis),'validated':len(val_kpis),'avg':kpi_avg},
            'combined_score':combined,'pillars_available':len(weighted),'grade':grade,
        })
    att_rates=[x['attendance']['attendance_rate'] for x in items if x['attendance']]
    combined_scores=[x['combined_score'] for x in items if x['combined_score'] is not None]
    totals={
        'employees':len(items),
        'with_attendance':len(att_rates),
        'avg_attendance_rate':round(sum(att_rates)/len(att_rates),1) if att_rates else None,
        'total_late_days':sum(x['attendance']['late_days'] for x in items if x['attendance']),
        'total_wo':sum(x['wo']['total'] for x in items),
        'total_wo_completed':sum(x['wo']['completed'] for x in items),
        'total_courses_enrolled':sum(x['learning']['enrolled'] for x in items),
        'total_courses_completed':sum(x['learning']['completed'] for x in items),
        'avg_combined_score':round(sum(combined_scores)/len(combined_scores),1) if combined_scores else None,
    }
    return {'period':period,'available_periods':periods,'totals':totals,'items':items}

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

def stored_secret_for(request,field,new_url,saved_url,saved_secret,url_label):
    """Return the secret to use for a connection test; never send a saved secret to a changed URL."""
    given=str(request.data.get(field) or '').strip()
    if given: return given
    if (new_url or '').rstrip('/')!=(saved_url or '').rstrip('/') and saved_secret:
        raise ValidationError(f'{url_label} diubah. Masukkan ulang API key/token untuk menguji URL baru.')
    return (saved_secret or '').strip()

def get_ai_setting():
    cfg=AISetting.objects.order_by('id').first()
    if not cfg: cfg=AISetting.objects.create(provider='sumopod',base_url='https://ai.sumopod.com/v1',model='gpt-6-luna',enabled=True)
    return cfg

def serialize_ai_setting(cfg):
    key=cfg.api_key or ''
    return {'provider':cfg.provider,'base_url':cfg.base_url,'model':cfg.model,'enabled':cfg.enabled,'has_api_key':bool(key),'api_key_masked':mask_secret(key),'has_youtube_key':bool(cfg.youtube_api_key),'youtube_key_masked':mask_secret(cfg.youtube_api_key),'has_gemini_key':bool(cfg.gemini_api_key),'gemini_key_masked':mask_secret(cfg.gemini_api_key),'gemini_model':cfg.gemini_model,'updated_at':cfg.updated_at}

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
    yt_updated=False
    if data.get('clear_youtube_api_key'):
        cfg.youtube_api_key=''; yt_updated=True
    elif str(data.get('youtube_api_key') or '').strip():
        cfg.youtube_api_key=str(data['youtube_api_key']).strip(); yt_updated=True
    gm_updated=False
    if data.get('clear_gemini_api_key'):
        cfg.gemini_api_key=''; gm_updated=True
    elif str(data.get('gemini_api_key') or '').strip():
        cfg.gemini_api_key=str(data['gemini_api_key']).strip(); gm_updated=True
    if 'gemini_model' in data:
        gmodel=str(data.get('gemini_model') or '').strip().removeprefix('models/')
        if not re.fullmatch(r'[A-Za-z0-9._-]{1,100}',gmodel): raise ValidationError('Nama model Gemini tidak valid.')
        cfg.gemini_model=gmodel
    cfg.provider=provider; cfg.base_url=base_url; cfg.model=model; cfg.enabled=enabled; cfg.updated_by=request.user; cfg.save()
    audit(request.user,'ai.settings.update',cfg,{'provider':provider,'model':model,'base_url':base_url,'enabled':enabled,'api_key_updated':key_updated,'youtube_key_updated':yt_updated,'gemini_key_updated':gm_updated,'gemini_model':cfg.gemini_model})
    return Response(serialize_ai_setting(cfg))

@api_view(['POST'])
def ai_settings_test(request):
    require_admin(request.user)
    cfg=get_ai_setting()
    base_url=str(request.data.get('base_url') or cfg.base_url).strip().rstrip('/')
    model=str(request.data.get('model') or cfg.model).strip()
    api_key=stored_secret_for(request,'api_key',base_url,cfg.base_url,cfg.api_key,'Base URL API')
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
    token=stored_secret_for(request,'api_token',endpoint_url,cfg.endpoint_url,cfg.api_token,'Endpoint URL CMMS')
    if not endpoint_url: raise ValidationError('Isi Endpoint URL CMMS terlebih dahulu.')
    if not token: raise ValidationError('Isi atau simpan token CMMS (TERA_SYNC_TOKEN) terlebih dahulu.')
    try:
        res=test_cmms_connection(endpoint_url,token,auth_type=auth_type)
    except Exception as e:
        raise ValidationError(str(e))
    audit(request.user,'cmms.settings.test',cfg,{'ok':True,'total':res.get('total',0)})
    return Response(res)

def get_attendance_setting():
    cfg=AttendanceAPISetting.objects.order_by('id').first()
    if not cfg: cfg=AttendanceAPISetting.objects.create()
    return cfg

def serialize_attendance_setting(cfg):
    token=cfg.api_token or ''
    return {
        'source_system':cfg.source_system,'endpoint_url':cfg.endpoint_url,
        'auth_type':cfg.auth_type,'enabled':cfg.enabled,
        'has_token':bool(token),'token_masked':mask_secret(token),
        'last_sync_at':cfg.last_sync_at,'last_sync_status':cfg.last_sync_status,
        'updated_at':cfg.updated_at,
    }

@api_view(['GET','POST','PATCH'])
def attendance_settings_view(request):
    require_admin(request.user)
    cfg=get_attendance_setting()
    if request.method=='GET': return Response(serialize_attendance_setting(cfg))
    data=request.data
    endpoint_url=str(data.get('endpoint_url',cfg.endpoint_url)).strip()
    if endpoint_url and not endpoint_url.startswith(('http://','https://')):
        raise ValidationError('Endpoint URL API Absensi harus diawali http:// atau https://.')
    source_system=str(data.get('source_system',cfg.source_system)).strip()[:80] or 'CMMS Absensi'
    auth_type=str(data.get('auth_type',cfg.auth_type)).strip()
    if auth_type not in ['bearer','x-api-key']:
        raise ValidationError('Metode autentikasi harus bearer atau x-api-key.')
    enabled=bool(data.get('enabled',cfg.enabled))
    clear_token=bool(data.get('clear_token',False))
    new_token=str(data.get('api_token','')).strip()
    token_updated=False
    if clear_token:
        cfg.api_token=''; token_updated=True
    elif new_token:
        cfg.api_token=new_token; token_updated=True
    cfg.source_system=source_system; cfg.endpoint_url=endpoint_url; cfg.auth_type=auth_type; cfg.enabled=enabled; cfg.updated_by=request.user; cfg.save()
    audit(request.user,'attendance.settings.update',cfg,{'source_system':source_system,'endpoint_url':endpoint_url,'auth_type':auth_type,'enabled':enabled,'token_updated':token_updated})
    return Response(serialize_attendance_setting(cfg))

@api_view(['POST'])
def attendance_settings_test(request):
    require_admin(request.user)
    cfg=get_attendance_setting()
    endpoint_url=str(request.data.get('endpoint_url') or cfg.endpoint_url).strip()
    auth_type=str(request.data.get('auth_type') or cfg.auth_type).strip()
    token=stored_secret_for(request,'api_token',endpoint_url,cfg.endpoint_url,cfg.api_token,'Endpoint URL API Absensi')
    period=str(request.data.get('period') or '').strip() or None
    if not endpoint_url: raise ValidationError('Isi Endpoint URL API Absensi terlebih dahulu.')
    if not token: raise ValidationError('Isi atau simpan token API Absensi terlebih dahulu.')
    try:
        res=test_attendance_connection(endpoint_url,token,auth_type=auth_type,period=period)
    except Exception as e:
        raise ValidationError(str(e))
    audit(request.user,'attendance.settings.test',cfg,{'ok':True,'total':res.get('total',0)})
    return Response(res)

@api_view(['POST'])
def ai_development(request):
    scope=employee_scope(request.user)
    emp=scope.filter(pk=_int_or_none(request.data.get('employee'))).first()
    if not emp: raise ValidationError('Karyawan tidak ditemukan dalam lingkup Anda.')
    return run_ai(request.user,'ai.development',emp,lambda:ai.development_advice(emp,scope))

@api_view(['POST'])
def ai_team_summary(request):
    if profile(request.user).role not in ['admin','hr','manager']: raise PermissionDenied('Ringkasan tim untuk atasan, HR, atau admin.')
    period=str(request.data.get('period') or 'all').strip() or 'all'
    return run_ai(request.user,'ai.team_summary',profile(request.user),lambda:ai.team_summary(compute_performance(request.user,period)),{'period':period})

@api_view(['POST'])
def ai_wo_ideas(request):
    require_admin(request.user)
    site=str(request.data.get('site') or '').strip()
    return run_ai(request.user,'ai.wo_ideas',profile(request.user),lambda:ai.wo_course_ideas(employee_scope(request.user),site),{'site':site})

@api_view(['POST'])
def ai_course_review(request):
    require_admin(request.user)
    data=request.data if isinstance(request.data,dict) else {}
    return run_ai(request.user,'ai.course_review',profile(request.user),lambda:ai.course_review(data),{'title':str(data.get('title',''))[:120]})

@api_view(['POST'])
def ai_lesson_tool(request):
    require_admin(request.user)
    action_name=str(request.data.get('action') or '')
    return run_ai(request.user,'ai.lesson_tool',profile(request.user),lambda:ai.lesson_tool(action_name,str(request.data.get('title') or ''),str(request.data.get('body') or '')),{'action':action_name})

def _int_or_none(v):
    try: return int(v)
    except (TypeError,ValueError): return None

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
    return Response({'profile':EmployeeSerializer(p).data,'manager_view':p.role in ['admin','hr','manager'],'ai_enabled':ai_active,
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
