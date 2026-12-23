import re, zipfile
from pathlib import Path
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from .models import *
from .permissions import is_admin

def validate_upload(file):
    if not file: return file
    ext=Path(file.name).suffix.lower()
    if ext not in ['.pdf','.docx','.pptx','.txt','.md']: raise serializers.ValidationError('Format didukung: PDF, DOCX, PPTX, TXT, MD.')
    if file.size>20*1024*1024 or file.size==0: raise serializers.ValidationError('Berkas harus berisi data dan maksimal 20 MB.')
    head=file.read(8); file.seek(0)
    if ext=='.pdf' and not head.startswith(b'%PDF-'): raise serializers.ValidationError('Isi berkas bukan PDF yang valid.')
    if ext in ['.docx','.pptx']:
        try:
            with zipfile.ZipFile(file) as archive:
                if sum(i.file_size for i in archive.infolist())>100*1024*1024: raise serializers.ValidationError('Ukuran hasil ekstraksi terlalu besar.')
                required='word/document.xml' if ext=='.docx' else 'ppt/presentation.xml'
                if required not in archive.namelist(): raise serializers.ValidationError('Struktur dokumen tidak sesuai format.')
        except zipfile.BadZipFile: raise serializers.ValidationError('Berkas Office tidak valid.')
        finally: file.seek(0)
    return file

class EmployeeSerializer(serializers.ModelSerializer):
    username=serializers.CharField(source='user.username',read_only=True)
    login_name=serializers.CharField(write_only=True,required=False)
    password=serializers.CharField(write_only=True,required=False)
    manager_name=serializers.CharField(source='manager.name',read_only=True,default='')
    class Meta:
        model=Employee
        fields=['id','user_id','nik','name','position','field','site','role','manager','manager_name','active','username','login_name','password']
        read_only_fields=['user_id']
    def validate(self,data):
        if not self.instance and (not data.get('login_name') or not data.get('password')): raise serializers.ValidationError('Username dan kata sandi wajib diisi untuk akun baru.')
        if 'password' in data:
            try: validate_password(data['password'])
            except Exception as e: raise serializers.ValidationError({'password':list(e.messages)})
        if data.get('login_name') and User.objects.filter(username=data['login_name']).exclude(pk=self.instance.user_id if self.instance else None).exists(): raise serializers.ValidationError('Username sudah digunakan.')
        manager=data.get('manager')
        if manager and manager.role not in ['manager','admin','hr']: raise serializers.ValidationError('Atasan harus memiliki peran pengelola.')
        seen=set()
        while manager:
            if manager.pk in seen or (self.instance and manager.pk==self.instance.pk): raise serializers.ValidationError('Hubungan atasan tidak boleh membentuk siklus.')
            seen.add(manager.pk); manager=manager.manager
        return data
    @transaction.atomic
    def create(self,data):
        username=data.pop('login_name'); password=data.pop('password')
        user=User.objects.create_user(username=username,password=password,is_active=data.get('active',True))
        return Employee.objects.create(user=user,**data)
    @transaction.atomic
    def update(self,obj,data):
        data.pop('login_name',None); password=data.pop('password',None)
        old={k:getattr(obj,k) for k in ['position','site','field','manager_id']}
        result=super().update(obj,data)
        if password: result.user.set_password(password)
        result.user.is_active=result.active; result.user.save()
        if any(old[k]!=getattr(result,k) for k in old):
            AssignmentHistory.objects.create(employee=result,data={'before':old,'after':{k:getattr(result,k) for k in old}},changed_by=self.context['request'].user)
        return result

class CompetencySerializer(serializers.ModelSerializer):
    standards=serializers.SerializerMethodField()
    def get_standards(self,obj): return {s.position:s.level for s in obj.standard_set.all()}
    class Meta: model=Competency; fields=['id','code','name','domain','description','keywords','standards']

class StandardSerializer(serializers.ModelSerializer):
    class Meta: model=Standard; fields='__all__'

class MappingSerializer(serializers.ModelSerializer):
    code=serializers.CharField(source='competency.code',read_only=True)
    name=serializers.CharField(source='competency.name',read_only=True)
    class Meta: model=MaterialMapping; fields=['id','competency','code','name','score','evidence','approved']

class MaterialSerializer(serializers.ModelSerializer):
    mappings=MappingSerializer(many=True,read_only=True)
    file=serializers.FileField(write_only=True,required=False,validators=[validate_upload])
    file_name=serializers.SerializerMethodField()
    def get_file_name(self,obj): return Path(obj.file.name).name if obj.file else ''
    class Meta:
        model=Material
        fields=['id','title','file','file_name','source_url','notes','status','extraction_status','extraction_note','created_at','mappings','reviewed_by']
        read_only_fields=['status','extraction_status','extraction_note','created_at','reviewed_by']
    def validate(self,data):
        if not self.instance and not data.get('file') and not data.get('source_url') and not data.get('notes'): raise serializers.ValidationError('Unggah berkas, tambahkan URL, atau isi materi teks.')
        if self.instance and self.instance.status=='published': raise serializers.ValidationError('Materi terbit tidak dapat ditimpa. Unggah versi baru.')
        return data

class CourseSerializer(serializers.ModelSerializer):
    competency_codes=serializers.SerializerMethodField()
    quiz_questions=serializers.SerializerMethodField()
    quiz=serializers.JSONField(write_only=True,required=False)
    def get_competency_codes(self,obj): return list(obj.competencies.values_list('code',flat=True))
    def get_quiz_questions(self,obj): return [{'id':q['id'],'question':q['question'],'options':q['options']} for q in obj.quiz]
    class Meta: model=Course; fields=['id','title','category','description','status','duration_minutes','pass_score','materials','competencies','competency_codes','lessons','quiz','quiz_questions']
    def to_representation(self,obj):
        data=super().to_representation(obj)
        request=self.context.get('request')
        # Admin/HR need the answer keys to edit a quiz; learners never receive them.
        if request and is_admin(request.user): data['quiz']=obj.quiz
        return data
    def validate(self,data):
        for m in data.get('materials',[]):
            if m.status!='published': raise serializers.ValidationError('Materi harus disahkan dan diterbitkan terlebih dahulu.')
        lessons=data.get('lessons',self.instance.lessons if self.instance else [])
        if not isinstance(lessons,list): raise serializers.ValidationError('Daftar materi harus berupa daftar.')
        ids=[]
        for item in lessons:
            if not isinstance(item,dict) or not all(k in item for k in ['id','title']) or not str(item.get('title') or '').strip(): raise serializers.ValidationError('Setiap modul memerlukan id dan judul.')
            item.setdefault('body','')
            if not str(item['body']).strip() and not item.get('url') and not item.get('material'): raise serializers.ValidationError(f'Modul "{item["title"]}" memerlukan isi bacaan, tautan video/sumber, atau berkas materi.')
            ids.append(str(item['id']))
            if item.get('url') and not re.match(r'^https?://',item['url']): raise serializers.ValidationError('URL materi harus HTTP/HTTPS.')
            if item.get('material') not in (None,''):
                if type(item['material']) is not int or not Material.objects.filter(pk=item['material'],status='published').exists(): raise serializers.ValidationError(f'Berkas pada modul "{item["title"]}" harus materi yang sudah terbit.')
        if len(ids)!=len(set(ids)): raise serializers.ValidationError('ID materi harus unik.')
        quiz=data.get('quiz',self.instance.quiz if self.instance else [])
        if not isinstance(quiz,list): raise serializers.ValidationError('Kuis harus berupa daftar.')
        qids=[]
        for q in quiz:
            if not isinstance(q,dict) or not all(k in q for k in ['id','question','options','answer']) or not isinstance(q['options'],list) or len(q['options'])<2 or any(not isinstance(v,str) or not v.strip() for v in q['options']) or type(q['answer']) is not int or not 0<=q['answer']<len(q['options']): raise serializers.ValidationError('Struktur pertanyaan kuis tidak valid.')
            qids.append(str(q['id']))
        if len(qids)!=len(set(qids)): raise serializers.ValidationError('ID pertanyaan harus unik.')
        if data.get('status',self.instance.status if self.instance else '')=='published' and not lessons: raise serializers.ValidationError('Pelatihan terbit harus memiliki materi belajar.')
        return data

class EnrollmentSerializer(serializers.ModelSerializer):
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    course_title=serializers.CharField(source='course.title',read_only=True)
    progress=serializers.SerializerMethodField()
    def get_progress(self,obj):
        valid={str(l['id']) for l in obj.course.lessons}
        return round(len(valid.intersection(map(str,obj.completed_lessons)))/len(valid)*100) if valid else 0
    class Meta:
        model=Enrollment
        fields=['id','employee','employee_name','course','course_title','due_date','completed_lessons','quiz_score','completed_at','progress']
        read_only_fields=['completed_lessons','quiz_score','completed_at']
    def validate_course(self,c):
        if c.status!='published': raise serializers.ValidationError('Pelatihan belum diterbitkan.')
        return c

class AssessmentSerializer(serializers.ModelSerializer):
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    competency_name=serializers.CharField(source='competency.name',read_only=True)
    competency_code=serializers.CharField(source='competency.code',read_only=True)
    assessor_name=serializers.CharField(source='assessor.employee.name',read_only=True,default='')
    evidence_file=serializers.FileField(write_only=True,required=False,validators=[validate_upload])
    has_evidence_file=serializers.SerializerMethodField()
    def get_has_evidence_file(self,obj): return bool(obj.evidence_file)
    class Meta:
        model=Assessment
        fields=['id','employee','employee_name','competency','competency_name','competency_code','assessor','assessor_name','scheduled_date','evidence','evidence_file','has_evidence_file','rubric','level','status','notes','approved_at']
        read_only_fields=['status','rubric','level','approved_at']
    def validate(self,data):
        employee=data.get('employee',self.instance.employee if self.instance else None)
        assessor=data.get('assessor',self.instance.assessor if self.instance else None)
        if employee and assessor and employee.user_id==assessor.id: raise serializers.ValidationError('Asesor tidak boleh menilai dirinya sendiri.')
        if assessor and (not hasattr(assessor,'employee') or assessor.employee.role not in ['assessor','manager','admin','hr']): raise serializers.ValidationError('Akun yang dipilih tidak memiliki kewenangan asesor.')
        return data

class RecordSerializer(serializers.ModelSerializer):
    code=serializers.CharField(source='competency.code',read_only=True)
    competency_name=serializers.CharField(source='competency.name',read_only=True)
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    valid=serializers.SerializerMethodField()
    def get_valid(self,obj): return obj.valid_until>=timezone.localdate()
    class Meta: model=CompetencyRecord; fields='__all__'

class PlanSerializer(serializers.ModelSerializer):
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    competency_code=serializers.CharField(source='competency.code',read_only=True)
    class Meta: model=DevelopmentPlan; fields='__all__'; read_only_fields=['status']

class HSESerializer(serializers.ModelSerializer):
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    score=serializers.SerializerMethodField()
    def get_score(self,o): return round(o.compliant/o.eligible*100,1) if o.eligible and o.status=='validated' and not o.critical_open else None
    class Meta: model=HSEObservation; fields='__all__'; read_only_fields=['status','validated_by']
    def validate(self,d):
        if d.get('compliant',self.instance.compliant if self.instance else 0)>d.get('eligible',self.instance.eligible if self.instance else 0): raise serializers.ValidationError('Jumlah patuh tidak boleh melebihi observasi yang berlaku.')
        if not re.match(r'^\d{4}-(0[1-9]|1[0-2])$',d.get('period',self.instance.period if self.instance else '')): raise serializers.ValidationError('Periode harus YYYY-MM.')
        return d

class KPISerializer(serializers.ModelSerializer):
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    actual=serializers.SerializerMethodField()
    def get_actual(self,o): return round(o.numerator/o.denominator*100,1) if o.status=='validated' and o.numerator is not None and o.denominator else None
    class Meta: model=KPIEntry; fields='__all__'; read_only_fields=['status']
    def validate(self,d):
        if not re.match(r'^\d{4}-(0[1-9]|1[0-2])$',d.get('period',self.instance.period if self.instance else '')): raise serializers.ValidationError('Periode harus YYYY-MM.')
        for key in ['numerator','denominator','target']:
            v=d.get(key)
            if v is not None and (v<0 or v!=v or v==float('inf')): raise serializers.ValidationError('Nilai harus berupa angka terhingga dan tidak negatif.')
        return d

class AttendanceSummarySerializer(serializers.ModelSerializer):
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    employee_nik=serializers.CharField(source='employee.nik',read_only=True)
    site=serializers.CharField(source='employee.site',read_only=True)
    attendance_rate=serializers.SerializerMethodField()
    on_time_rate=serializers.SerializerMethodField()
    def get_attendance_rate(self,o):
        return round(min(o.present_days,o.working_days)/o.working_days*100,1) if o.working_days else None
    def get_on_time_rate(self,o):
        return round(max(o.present_days-o.late_days,0)/o.present_days*100,1) if o.present_days else None
    class Meta:
        model=AttendanceSummary
        fields=['id','employee','employee_name','employee_nik','site','period','working_days','present_days','late_days','leave_days','sick_days','absent_days','source','notes','attendance_rate','on_time_rate','updated_at']
        read_only_fields=['updated_at']
    def validate(self,d):
        period=d.get('period',self.instance.period if self.instance else '')
        if not re.match(r'^\d{4}-(0[1-9]|1[0-2])$',period):
            raise serializers.ValidationError('Periode absensi harus berformat YYYY-MM.')
        working=d.get('working_days',self.instance.working_days if self.instance else 0)
        present=d.get('present_days',self.instance.present_days if self.instance else 0)
        late=d.get('late_days',self.instance.late_days if self.instance else 0)
        if working<=0:
            raise serializers.ValidationError('Jumlah hari kerja harus lebih dari 0.')
        if present>working:
            raise serializers.ValidationError('Jumlah hari hadir tidak boleh melebihi jumlah hari kerja.')
        if late>present:
            raise serializers.ValidationError('Jumlah hari terlambat tidak boleh melebihi jumlah hari hadir.')
        return d

class WorkOrderSerializer(serializers.ModelSerializer):
    employee_name=serializers.CharField(source='employee.name',read_only=True)
    employee_ids=serializers.SerializerMethodField()
    employee_names=serializers.SerializerMethodField()
    def get_employee_ids(self,obj):
        ids=[e.id for e in obj.employees.all()]
        return ids or ([obj.employee_id] if obj.employee_id else [])
    def get_employee_names(self,obj):
        names=[e.name for e in obj.employees.all()]
        return names or ([obj.employee.name] if obj.employee_id else [])
    class Meta: model=WorkOrder; fields='__all__'

class AuditSerializer(serializers.ModelSerializer):
    actor_name=serializers.CharField(source='actor.username',read_only=True,default='')
    class Meta: model=AuditLog; fields='__all__'
